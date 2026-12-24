#!/usr/bin/env python3
"""Players who do not wear their team's kit, from the video: goalkeepers and people beside the pitch (019 US2).

    python tools/keeper_role.py web/data/SCENE CAMERA.json CLIP.mp4 DET.json [--every 2] [--dry-run]

Per player the median Lab colours of shirt (torso between the shoulder and hip keypoints), shorts (upper thighs) and socks (lower shanks)
inside the video masks over the frames of the comparison regions (the person masks of tools/body_girth.py, cached in the scene's
fidelity/ folder). A team's colour is the median shirt of its players; a player whose shirt is more than KEEPER_DE (ΔE00) away from every
team's colour wears a kit of their own (at least MIN_FRAMES frames). Writes for each of them `entities[].kit = { shirt, shorts, socks }`
(sRGB hex, measured; the viewer dresses them in these plain colours instead of the team's kit sheet: looks.js kitFor, kitOf) and, when
they stand on the pitch most of the time, `entities[].role = "goalkeeper"` (a goalkeeper role of someone who stands beside the pitch is
removed: the scene's build gives it to every long track without team colour). A goalkeeper belongs to the team that defends the goal
they stand in front of: per goal the team whose outfield player stands nearest to it in most frames (offside: the last outfield player in
front of a goal is nearly always a defender); their `team` is set to it, the id stays (it is the identity, not the team). Shirt colours
and positions only, from the video: no names, numbers or metadata. Tests: tests/test_keeper_role.py, tests/test_keeper_team.py.
"""
from __future__ import annotations

import argparse
from collections import Counter
from itertools import count
from pathlib import Path
import sys

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import body_girth  # noqa: E402
import fidelity_measure as fm  # noqa: E402
import fidelity_video as fv  # noqa: E402
import provenance  # noqa: E402
import scene_reference  # noqa: E402
import veo_camera  # noqa: E402
import video_io  # noqa: E402

KEEPER_DE = 20.0     # ΔE00 of a shirt from every team's colour: a kit of one's own
MIN_FRAMES = 15
MIN_PIXELS = 8       # pixels a part needs in a frame
ON_PITCH = 0.5       # share of the frames inside the pitch lines for a goalkeeper
CONF = 0.5
TORSO = (5, 6, 12, 11)   # COCO: left shoulder, right shoulder, right hip, left hip
LEGS = ((11, 13, 15), (12, 14, 16))   # hip, knee, ankle
PARTS = ("shirt", "shorts", "socks")


def _median_in(image_lab, mask, polygon):
    inside = np.zeros(mask.shape, np.uint8)
    cv2.fillPoly(inside, [np.round(polygon).astype(np.int32)], 1)
    sel = (inside > 0) & mask
    return np.median(image_lab[sel], axis=0) if sel.sum() >= MIN_PIXELS else None


def _band(a, b, t0, t1, half_width):
    """Quad along the segment a → b from share t0 to t1, half_width px to each side."""
    d = b - a
    n = np.array([-d[1], d[0]]) / max(float(np.hypot(*d)), 1e-9) * half_width
    p, q = a + t0 * d, a + t1 * d
    return np.array([p - n, q - n, q + n, p + n])


def part_colours(image_lab, mask, kp) -> dict:
    """{part: median Lab} of one person mask: shirt inside the shoulder-hip quad (shrunk by 20 %), shorts on the upper 40 % of the thighs,
    socks on the lower 60 % of the shanks; a part without confident keypoints or enough pixels is left out."""
    kp = np.asarray(kp, float)
    out = {}
    if all(kp[i, 2] >= CONF for i in TORSO):
        quad = kp[list(TORSO), :2]
        c = _median_in(image_lab, mask, quad.mean(axis=0) + 0.8 * (quad - quad.mean(axis=0)))
        if c is not None:
            out["shirt"] = c
    for name, (i, j, t0, t1) in (("shorts", (0, 1, 0.05, 0.4)), ("socks", (1, 2, 0.4, 1.0))):
        values = []
        for leg in LEGS:
            a, b = leg[i], leg[j]
            if kp[a, 2] >= CONF and kp[b, 2] >= CONF:
                length = float(np.hypot(*(kp[b, :2] - kp[a, :2])))
                c = _median_in(image_lab, mask, _band(kp[a, :2], kp[b, :2], t0, t1, max(1.5, 0.12 * length)))
                if c is not None:
                    values.append(c)
        if values:
            out[name] = np.mean(values, axis=0)
    return out


def own_kits(colours: dict, teams: dict) -> dict:
    """{player: {deltaE, frames, ownKit}} from {player: {part: [Lab per frame]}} and {player: team}: deltaE of the shirt to the nearest
    team colour (median shirt of the team's players)."""
    shirts = {p: np.median(np.asarray(c["shirt"]), axis=0) for p, c in colours.items() if len(c.get("shirt", [])) >= MIN_FRAMES}
    refs = {}
    for team in sorted({teams[p] for p in shirts}):
        members = [shirts[p] for p in shirts if teams[p] == team]
        if len(members) >= 3:
            refs[team] = np.median(members, axis=0)
    out = {}
    for p, s in shirts.items():
        if not refs:
            continue
        de = min(float(fm.ciede2000(s, r)) for r in refs.values())
        out[p] = {"deltaE": round(de, 1), "frames": len(colours[p]["shirt"]), "ownKit": de > KEEPER_DE}
    return out


def lab_to_hex(lab) -> str:
    rgb = cv2.cvtColor(np.asarray(lab, np.float32).reshape(1, 1, 3), cv2.COLOR_Lab2RGB)[0, 0]
    r, g, b = (int(round(float(np.clip(v, 0, 1)) * 255)) for v in rgb)
    return f"#{r:02x}{g:02x}{b:02x}"


def kit_of(parts: dict) -> dict:
    """{shirt, shorts, socks} as sRGB hex from the per-frame Lab colours; a part never seen takes the shirt's colour."""
    med = {k: np.median(np.asarray(v), axis=0) for k, v in parts.items() if len(v)}
    return {k: lab_to_hex(med.get(k, med["shirt"])) for k in PARTS}


def set_role(entity, share, taken=()) -> bool:
    """Goalkeeper on the pitch; a goalkeeper role beside the pitch is removed (the scene's build gives it to every long track without team
    colour, own_scene.py), with it the track name GK, which becomes the first free T… (taken: the labels in use). Returns True when a role was removed."""
    if share >= ON_PITCH:
        entity["role"] = "goalkeeper"
    elif entity.get("role") == "goalkeeper":
        del entity["role"]
        if entity.get("label") == "GK":
            entity["label"] = next(f"T{n}" for n in count(1) if f"T{n}" not in taken)
        return True
    return False


def on_pitch_share(xy, pitch) -> float:
    xy = xy[~np.isnan(xy[:, 0])]
    if not len(xy):
        return 0.0
    inside = (np.abs(xy[:, 0]) <= pitch["length"] / 2) & (np.abs(xy[:, 1]) <= pitch["width"] / 2)
    return float(inside.mean())


def defending_teams(teams: dict, xy: dict, length: float) -> dict:
    """{-1: team, +1: team} from the outfield players' paths: per goal (x = ∓length/2) the team whose player stands nearest to it in the
    most frames. teams: {player: team}; xy: {player: (frames, 2) array, NaN when unseen}. A goal without any frame is left out."""
    players = list(teams)
    if not players:
        return {}
    x = np.stack([xy[p][:, 0] for p in players], axis=1)
    out = {}
    for side in (-1, 1):
        d = np.abs(side * length / 2 - x)
        seen = ~np.isnan(d).all(axis=1)
        if not seen.any():
            continue
        nearest = np.nanargmin(d[seen], axis=1)
        votes = Counter(teams[players[i]] for i in nearest)
        out[side] = votes.most_common(1)[0][0]
    return out


def collect(folder, cam, clip, detections, every=2, model_loader=None) -> dict:
    """{player: {part: [Lab per frame]}} over the comparison regions of the scene."""
    meta, tracks = scene_reference.load_scene(folder)
    ids = [e["id"] for e in meta["entities"] if e["kind"] == "player"]
    frames = list(range(0, meta["frames"], every))
    cap = video_io.open_video(clip)
    colours = {p: {k: [] for k in PARTS} for p in ids}
    clip_layout = fv.layout(cam)
    for k, (lens_index, *box) in enumerate(scene_reference.regions(meta, tracks, cam, body_girth.REGION_MARGIN)):
        cache = folder / "fidelity" / ("girth.npz" if k == 0 else f"girth-{veo_camera.LENSES[lens_index]}.npz")
        video = body_girth.video_masks(clip, detections, lens_index, box, frames, ids, cache, model_loader, clip_layout)
        for f in frames:
            masks, assign, kp = video[f]
            if all(v is None for v in assign.values()):
                continue
            lab = fm.to_lab(fv.read_region(cap, fv.used_frame(f, clip_layout), lens_index, box, clip_layout.lenses))
            for p, mi in assign.items():
                if mi is not None:
                    for part, c in part_colours(lab, masks[mi], kp[p]).items():
                        colours[p][part].append(c)
    return colours


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("scene")
    ap.add_argument("camera")
    ap.add_argument("clip")
    ap.add_argument("detections")
    ap.add_argument("--every", type=int, default=2)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    folder = Path(a.scene)
    colours = collect(folder, veo_camera.load(a.camera), a.clip, a.detections, a.every)
    meta, tracks = scene_reference.load_scene(folder)
    ids = [e["id"] for e in meta["entities"]]
    teams = {e["id"]: e.get("team") for e in meta["entities"] if e["kind"] == "player"}
    found = own_kits(colours, teams)
    outfield = {p: t for p, t in teams.items() if t in ("own", "opponent") and not found.get(p, {}).get("ownKit")}
    defending = defending_teams(outfield, {p: tracks[:, ids.index(p), :2] for p in outfield}, meta["pitch"]["length"])
    for e in meta["entities"]:
        f = found.get(e["id"])
        if not f:
            continue
        line = f"{e['id']:16s} {teams[e['id']]:9s} ΔE {f['deltaE']:5.1f}  frames {f['frames']:3d}"
        if f["ownKit"]:
            xy = tracks[:, ids.index(e["id"]), :2]
            share = on_pitch_share(xy, meta["pitch"])
            e["kit"] = kit_of(colours[e["id"]])
            for part in PARTS:
                provenance.record(meta, e["id"], part, "measured", "video-mask")
            if set_role(e, share, {other.get("label") for other in meta["entities"]}):
                line += "  goalkeeper role removed"
            side = 1 if np.nanmean(xy[:, 0]) > 0 else -1
            if e.get("role") == "goalkeeper" and defending.get(side) and defending[side] != e.get("team"):
                line += f"  team {e.get('team')} -> {defending[side]} (defends that goal)"
                e["team"] = defending[side]
            line += f"  own kit {e['kit']}  on the pitch {share:.0%}" + ("  goalkeeper" if share >= ON_PITCH else "  (beside the pitch)")
            line += f"  mean x {np.nanmean(xy[:, 0]):+.1f} m"
        print(line)
    if not a.dry_run:
        atomic_write.write_json(folder / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
