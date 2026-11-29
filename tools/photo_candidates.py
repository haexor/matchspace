#!/usr/bin/env python3
"""Pick and crop the best video frames per player for a back, front and side view (input for the image AI, tools/photo_ai.py).

The choice is made from the scene data (pose, camera), without decoding the frames; only the winners are fetched from the video:
  - View: how frontally does the torso point towards the camera in the desired direction (back, chest, left, right)? (At least `MIN_FACING`.)
  - Size: height of the player in the frame in pixels (more pixels, more information).
  - Clear of others: the player's outline must hardly overlap with that of other figures (otherwise a foreign colour ends up in the crop).
  - Complete: head and feet are inside the frame.
Among the best candidates the sharpest frame wins (variance of the Laplacian filter in the torso area).

Usage:
    .venv/bin/python tools/photo_candidates.py VIDEO DETECTIONS.json CAMERA.json BACKGROUND.png SCENE_DIR OUTPUT_DIR [--players own-6 ...]
Writes OUTPUT_DIR/PLAYER/VIEW.png, OUTPUT_DIR/index.json and an overview OUTPUT_DIR/overview.png.
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import veo_camera  # noqa: E402
import video_io  # noqa: E402
from looks_observe import load_scene  # noqa: E402
from looks_surface import unit  # noqa: E402

VIEWS = ("back", "front", "left", "right")
MIN_FACING = 0.8          # cos of the angle between the viewing direction to the player and the desired side of the torso (≈ 37°)
MIN_HEIGHT = 60           # pixels: smaller players yield too little
MAX_OVERLAP = 0.04        # share of the player's box that other figures may cover
PAD = 0.18                # margin around the player (share of the height)
SHARP_TOP = 6             # this many best frames per view are compared for sharpness


def box(cam, lens_name, world, n, W, H):
    """Box (x0, y0, x1, y1) of a figure in the frame and its height; None if head or feet lie outside. world: (20, 3)."""
    names = ["head", "nose", "lAnkle", "rAnkle", "lShoulder", "rShoulder", "lHip", "rHip", "lWrist", "rWrist", "lKnee", "rKnee"]
    pts = np.array([world[n[k]] for k in names if k in n])
    uv = veo_camera.project(cam, lens_name, pts)
    if np.isnan(uv).any():
        return None
    x0, y0 = uv.min(axis=0)
    x1, y1 = uv.max(axis=0)
    top = veo_camera.project(cam, lens_name, (world[n["head"]] + np.array([0, 0, 0.12]))[None])[0]
    y0 = min(y0, top[1])
    return np.array([x0, y0, x1, y1]), y1 - y0


def candidates(sc, player):
    """Per view a list sorted by quality (quality, frame, lens, box) for one player."""
    n, cam, W, H = sc["n"], sc["cam"], sc["W"], sc["H"]
    out = {v: [] for v in VIEWS}
    others = sc["players"] + sc["others"]
    for f in np.flatnonzero(player["usable"]):
        li = int(player["lens"][f])
        if li < 0:
            continue
        lens_name = veo_camera.LENSES[li]
        world = player["world"][f]
        got = box(cam, lens_name, world, n, W, H)
        if got is None:
            continue
        rect, height = got
        if height < MIN_HEIGHT or rect[0] < 4 or rect[2] > W - 4 or rect[1] < 4 or rect[3] > H - 4:
            continue
        hip, sh = (world[n["lHip"]] + world[n["rHip"]]) / 2, (world[n["lShoulder"]] + world[n["rShoulder"]]) / 2
        up = unit(sh - hip)
        left = unit(world[n["lShoulder"]] - world[n["rShoulder"]])
        front = unit(np.cross(left, up))
        centre = cam["lenses"][lens_name]["centre"]
        view = unit(centre - (hip + sh) / 2)
        facing = {"front": float(front @ view), "back": float(-front @ view), "left": float(left @ view), "right": float(-left @ view)}
        # overlap with other figures in the same frame
        overlap = 0.0
        area = (rect[2] - rect[0]) * (rect[3] - rect[1])
        for o in others:
            if o is player or not (o["world"][f, 0, 0] == o["world"][f, 0, 0]):
                continue
            b = box(cam, lens_name, o["world"][f], n, W, H)
            if b is None:
                continue
            ix = max(0.0, min(rect[2], b[0][2]) - max(rect[0], b[0][0]))
            iy = max(0.0, min(rect[3], b[0][3]) - max(rect[1], b[0][1]))
            overlap = max(overlap, ix * iy / max(area, 1.0))
        if overlap > MAX_OVERLAP:
            continue
        for v in VIEWS:
            if facing[v] >= MIN_FACING:
                out[v].append((facing[v] ** 2 * height * (1 - overlap), int(f), li, rect.copy(), facing[v], float(height)))
    for v in VIEWS:
        out[v].sort(key=lambda c: -c[0])
    return out


def main(video, det_path, camera_path, background_path, scene_dir, out_dir, only, min_height=None, min_facing=None):
    global MIN_HEIGHT, MIN_FACING
    MIN_HEIGHT = MIN_HEIGHT if min_height is None else min_height       # smaller thresholds: distant players also get a crop (the AI turns it into a sharp view)
    MIN_FACING = MIN_FACING if min_facing is None else min_facing
    sc = load_scene(video, det_path, camera_path, background_path, scene_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cap = video_io.open_video(sc["video"])
    H = sc["H"]

    def crop_of(f, li, rect):
        want = min(int(round(f * sc["ratio"])), len(sc["det"]["frames"]) - 1)
        cap.set(cv2.CAP_PROP_POS_FRAMES, want)
        ok, image = cap.read()
        if not ok:
            sys.exit(f"Video frame {want} not readable: {sc['video']}")
        lens = image[li * H:(li + 1) * H]
        h = rect[3] - rect[1]
        x0, y0 = int(max(rect[0] - PAD * h, 0)), int(max(rect[1] - PAD * h, 0))
        x1, y1 = int(min(rect[2] + PAD * h, sc["W"])), int(min(rect[3] + PAD * h, H))
        return lens[y0:y1, x0:x1].copy(), (x0, y0, x1, y1)

    index_path = out_dir / "index.json"
    # a run for some players (--players) keeps the others: the AI step reads only this index
    index = json.loads(index_path.read_text()) if only and index_path.exists() else {}
    sheet_rows = []
    for player in sc["players"]:
        if only and player["id"] not in only:
            continue
        cands = candidates(sc, player)
        entry = {"team": player["team"], "views": {}}
        tiles = []
        for v in VIEWS:
            top = cands[v][:SHARP_TOP]
            best = None
            for c in top:
                img, box_ = crop_of(c[1], c[2], c[3])
                body = img[int(img.shape[0] * 0.2):int(img.shape[0] * 0.65)]
                sharp = float(cv2.Laplacian(cv2.cvtColor(body, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var())
                if best is None or sharp * c[0] > best[0]:
                    best = (sharp * c[0], c, img, box_, sharp)
            if best is None:
                tiles.append(np.zeros((200, 120, 3), np.uint8))
                continue
            _, c, img, box_, sharp = best
            folder = out_dir / player["id"]
            folder.mkdir(exist_ok=True)
            cv2.imwrite(str(folder / f"{v}.png"), img)
            entry["views"][v] = {"frame": c[1], "lens": c[2], "facing": round(c[4], 2), "height_px": round(c[5]), "sharpness": round(sharp, 1), "box": [int(x) for x in box_]}
            tile = cv2.resize(img, (int(img.shape[1] * 200 / img.shape[0]), 200), interpolation=cv2.INTER_CUBIC)
            cv2.putText(tile, f"{player['id']} {v} F{c[1]}", (3, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1, cv2.LINE_AA)
            tiles.append(tile)
        index[player["id"]] = entry
        have = ", ".join(f"{v} F{e['frame']} ({e['height_px']} px)" for v, e in entry["views"].items()) or "no usable view"
        print(f"{player['id']}: {have}", flush=True)
        sheet_rows.append(np.hstack(tiles))
    cap.release()
    atomic_write.write_json(index_path, index, indent=1, ensure_ascii=False)
    if sheet_rows:
        width = max(r.shape[1] for r in sheet_rows)
        sheet = np.vstack([np.pad(r, ((0, 0), (0, width - r.shape[1]), (0, 0))) for r in sheet_rows])
        cv2.imwrite(str(out_dir / "overview.png"), sheet)
    print(f"-> {out_dir}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("video", "detections", "camera", "background", "scene", "output"):
        ap.add_argument(name)
    ap.add_argument("--players", nargs="*")
    ap.add_argument("--min-height", type=int, dest="min_height", help=f"smallest player height in the frame in pixels (default {MIN_HEIGHT})")
    ap.add_argument("--min-frontal", type=float, dest="min_frontal", help=f"smallest frontality (cos, default {MIN_FACING})")
    a = ap.parse_args()
    main(a.video, a.detections, a.camera, a.background, a.scene, a.output, set(a.players or []), a.min_height, a.min_frontal)
