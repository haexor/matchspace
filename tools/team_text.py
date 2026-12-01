#!/usr/bin/env python3
"""Obtain a team's back lettering from the video: all players of a club wear the same print above the number.

A single frame gives only an illegible smudge of it (lettering 3 px thick). Here the back region (shoulder line to about mid-back) is rectified from many
frames of many players of a team (shoulders and hips from the pose), aligned to one another (ECC, translation only) and averaged.
Result per team: FOLDER/TEAM_back.png (mean), TEAM_single.png (contributing images) and TEAM.json (number of frames, quality).
With --number the same backs, rectified down to below the hips, give the team's number print (tools/number_print.py): written as
`looks.kit.teams.<team>.number = { colour, centre, height, frames, source: "video" }` into every SCENE_DIR's meta.json, with the origin
`numberPrint` (measured, team-stack) of the team's players; a team without a print that stands out keeps the viewer's defaults.

Usage:
    .venv/bin/python tools/team_text.py OUTPUT_DIR --scene VIDEO DETECTIONS.json CAMERA.json BACKGROUND.png SCENE_DIR [--scene ...] [--frames 60] [--number]
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import number_print  # noqa: E402
import photo_candidates as pc  # noqa: E402
import provenance  # noqa: E402
import veo_camera  # noqa: E402
import video_io  # noqa: E402
from looks_observe import load_scene  # noqa: E402

CANVAS = (320, 240)          # width, height of the rectified back region
S_RANGE = (-0.85, 0.85)      # in half shoulder widths around the back centre
T_RANGE = (-0.12, 0.62)      # downwards from the shoulder line, in torso lengths (shoulder–hip)
MIN_FACING = 0.88
MIN_GAP = 12                 # frames of distance between two contributions of the same player


def patch(frame_lens, cam, lens_name, world, n, t_range=T_RANGE):
    """Rectified back region (CANVAS, rows over t_range) for a figure in a frame; None if points are missing."""
    pts = np.array([world[n[k]] for k in ("lShoulder", "rShoulder", "lHip", "rHip")])
    uv = veo_camera.project(cam, lens_name, pts)
    if np.isnan(uv).any():
        return None
    ls, rs, lh, rh = uv
    sm, hm = (ls + rs) / 2, (lh + rh) / 2
    side, down = (rs - ls) / 2, hm - sm     # image direction to the right: seen from behind, the player's left lies on the left of the image
    # target point (x, y) of the canvas -> image point: sm + s·side + t·down
    W, H = CANVAS
    s0, s1 = S_RANGE
    t0, t1 = t_range
    src = np.float32([sm + s0 * side + t0 * down, sm + s1 * side + t0 * down, sm + s0 * side + t1 * down])
    dst = np.float32([[0, 0], [W, 0], [0, H]])
    m = cv2.getAffineTransform(src, dst)
    return cv2.warpAffine(frame_lens, m, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def feature(img):
    """For the alignment: brightness without the base colour of the shirt (print against fabric)."""
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    return g - cv2.GaussianBlur(g, (0, 0), 12)


def align_stack(patches, rounds=3):
    """Align all contributions to a common mean (translation only), discard unsuitable ones. -> (mean image, contributions, weights)."""
    feats = [feature(p) for p in patches]
    ref = np.median(feats, axis=0)
    aligned, weights = list(patches), np.ones(len(patches))
    for _ in range(rounds):
        out, wts = [], []
        for p, f in zip(patches, feats):
            warp = np.eye(2, 3, dtype=np.float32)
            try:
                cc, warp = cv2.findTransformECC(ref.astype(np.float32), f, warp, cv2.MOTION_TRANSLATION,
                                                (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 60, 1e-4), None, 5)
            except cv2.error:
                cc = 0.0
            out.append(cv2.warpAffine(p, warp, CANVAS, flags=cv2.INTER_CUBIC + cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE))
            wts.append(max(float(cc), 0.0))
        aligned, weights = out, np.array(wts)
        keep = weights >= np.percentile(weights, 25)
        ref = np.average([feature(a) for a, k in zip(aligned, keep) if k], axis=0, weights=weights[keep])
    keep = weights >= np.percentile(weights, 25)
    mean = np.average([a.astype(np.float32) for a, k in zip(aligned, keep) if k], axis=0, weights=weights[keep])
    return np.clip(mean, 0, 255).astype(np.uint8), aligned, weights


def collect(video, det_path, camera_path, background_path, scene_dir, count, number=False):
    """Rectified back regions from one scene: {team: [(contribution, player, frame, height, number patch or None)]}, the best `count` per
    team, not too many from one player."""
    sc = load_scene(video, det_path, camera_path, background_path, scene_dir)
    cap = video_io.open_video(sc["video"])
    H, n = sc["H"], sc["n"]
    teams = {}
    for player in sc["players"]:
        cands = pc.candidates(sc, player)["back"]
        teams.setdefault(player["team"], []).extend((c[0], player, c) for c in cands if c[4] >= MIN_FACING)
    out = {}
    for team, items in teams.items():
        items.sort(key=lambda it: -it[0])
        got, used, per_player = [], [], {}
        for score, player, c in items:
            if len(got) >= count:
                break
            if per_player.get(player["id"], 0) >= max(3, count // 6):   # not one player alone
                continue
            if any(pid == player["id"] and abs(fr - c[1]) < MIN_GAP for pid, fr in used):   # neighbouring frames add nothing new
                continue
            f, li = c[1], c[2]
            cap.set(cv2.CAP_PROP_POS_FRAMES, min(int(round(f * sc["ratio"])), len(sc["det"]["frames"]) - 1))
            ok, image = cap.read()
            if not ok:
                continue
            p = patch(image[li * H:(li + 1) * H], sc["cam"], veo_camera.LENSES[li], player["world"][f], n)
            if p is None:
                continue
            lens = image[li * H:(li + 1) * H]
            pn = patch(lens, sc["cam"], veo_camera.LENSES[li], player["world"][f], n, number_print.T_RANGE) if number else None
            got.append((p, f"{Path(str(scene_dir)).name}:{player['id']}", int(f), float(c[5]), pn))
            used.append((player["id"], int(f)))
            per_player[player["id"]] = per_player.get(player["id"], 0) + 1
        out[team] = got
    return out


def write_number(scene_dir, team, value) -> int:
    """Writes the team's number print into the scene's meta.json and records `numberPrint` for its outfield players; returns their count."""
    path = Path(scene_dir) / "meta.json"
    meta = json.loads(path.read_text())
    meta.setdefault("looks", {}).setdefault("kit", {}).setdefault("teams", {}).setdefault(team, {})["number"] = value
    players = [e["id"] for e in meta["entities"] if e.get("kind") == "player" and e.get("team") == team
               and e.get("role") != "goalkeeper" and not e.get("kit")]        # a kit of their own carries no team print (keeper_role.py)
    for pid in players:
        provenance.record(meta, pid, "numberPrint", "measured", "team-stack")
    atomic_write.write_json(path, meta, trailing_newline=True, indent=2, ensure_ascii=False)
    return len(players)


def main(scenes, out_dir, count, number=False):
    """scenes: list (video, det, camera, background, scene folder). Contributions of all scenes are aligned and averaged together per team."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pooled = {}
    for spec in scenes:
        got = collect(*spec, count, number)
        for team, items in got.items():
            print(f"  {Path(str(spec[4])).name}: {team}: {len(items)} contributions (height in the frame {', '.join(str(round(i[3])) for i in items[:3])} ... px)", flush=True)
            pooled.setdefault(team, []).extend(items)
    for team, items in pooled.items():
        if len(items) < 5:
            print(f"{team}: only {len(items)} usable frames, skipped")
            continue
        patches = [i[0] for i in items]
        mean, aligned, weights = align_stack(patches)
        cv2.imwrite(str(out_dir / f"{team}_back.png"), cv2.resize(mean, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC))
        order = np.argsort(-weights)[:4]
        cv2.imwrite(str(out_dir / f"{team}_single.png"), np.hstack([patches[i] for i in order] + [mean]))
        players = sorted({i[1] for i in items})
        atomic_write.write_json(out_dir / f"{team}.json", {"images": len(patches), "sources": players, "weights": [round(float(w), 3) for w in weights]}, indent=1)
        print(f"{team}: {len(patches)} frames from {len(players)} sources -> {out_dir / (team + '_back.png')}")
        if number:
            backs = [i[4] for i in items if i[4] is not None]
            value = None
            if len(backs) >= number_print.MIN_BACKS:
                _, aligned, w = align_stack(backs)
                value = number_print.measure([a for a, k in zip(aligned, w >= np.percentile(w, 25)) if k])
            if value is None:
                print(f"{team}: no number print stands out in {len(backs)} backs: viewer defaults stay")
                continue
            print(f"{team}: number print {value}")
            for spec in scenes:
                print(f"  {Path(str(spec[4])).name}: numberPrint for {write_number(spec[4], team, value)} players")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("output")
    ap.add_argument("--scene", nargs=5, action="append", metavar=("VIDEO", "DETECTIONS", "CAMERA", "BACKGROUND", "SCENE_DIR"), required=True, help="repeatable: all scenes together")
    ap.add_argument("--frames", type=int, default=60, help="contributions per team and scene")
    ap.add_argument("--number", action="store_true", help="also measure the number print and write it into the scenes")
    a = ap.parse_args()
    main(a.scene, a.output, a.frames, a.number)
