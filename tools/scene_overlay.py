#!/usr/bin/env python3
"""Overlays skeleton and ball of a finished scene on the video, for checking without the viewer.

For each chosen time shows a crop around the ball (or around a player): keypoints of the figures in camera view (bones), the ball
with its height (circle on the ground, line to the ball). If skeleton and video do not match, it shows here immediately; this is the
visual check for pose (arms, legs, feet at the ball) and ball path.

Usage:
    .venv/bin/python tools/scene_overlay.py SCENE_DIR CAMERA.json VIDEO OUTPUT.jpg TIME_S [TIME_S ...] [--player ID] [--crop 560]
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import frame_camera  # noqa: E402
import track_file  # noqa: E402
import veo_camera  # noqa: E402
from synth_poses import BONES, JOINTS, NAMES  # noqa: E402
import video_io  # noqa: E402


def load_scene(scene_dir):
    scene_dir = Path(scene_dir)
    meta = json.loads((scene_dir / "meta.json").read_text())
    return meta, track_file.read_tracks(scene_dir, meta)


def pose_at(scene_dir, meta, frame, slot, n_slots):
    """Joints (20, 3) relative to the player position in metres or None."""
    p = meta["poses"]
    chunk, i = divmod(frame, p["chunkFrames"])
    data = np.fromfile(Path(scene_dir) / p["path"].format(chunk=f"{chunk:03d}"), "<i2")
    J = len(p["skeleton"]["joints"])
    block = data.reshape(-1, n_slots, J, 3)[i, slot].astype(float)
    if (block == p["missing"]).any():
        return None
    return block * p["scale"]


def lens_for(cam, point):
    width, height = cam["lensSize"]
    for li, name in enumerate(frame_camera.lens_names(cam)):
        uv = veo_camera.project(cam, name, [point])[0]
        if not np.isnan(uv).any() and 0 <= uv[0] < width and 0 <= uv[1] < height:
            return li, uv
    return None, None


def draw(scene_dir, meta, tracks, cam, video, t, focus, size):
    ratio = video_io.frame_rate(video) / video_io.SCENE_FPS
    f_out = min(int(round(t * video_io.SCENE_FPS)), meta["frames"] - 1)
    cap = video_io.open_video(video)
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(round(f_out * ratio)))
    ok, image = cap.read()
    cap.release()
    if not ok:
        return None
    views = frame_camera.lens_images(image, len(frame_camera.lens_names(cam)))
    cam = frame_camera.at(cam, int(round(f_out * ratio)))   # a broadcast camera moves: the camera of this video frame
    half = views[0].shape[0]
    ents = meta["entities"]
    slots = [i for i, e in enumerate(ents) if e["kind"] == "player"]
    ball = next(i for i, e in enumerate(ents) if e["kind"] == "ball")
    centre = tracks[f_out, focus if focus is not None else ball]
    li, uv = lens_for(cam, [centre[0], centre[1], 0.5])
    if li is None:
        return None
    lens = views[li].copy()
    scale = 3
    x0, y0 = int(np.clip(uv[0] - size / 2, 0, cam["lensSize"][0] - size)), int(np.clip(uv[1] - size / 2, 0, half - size))
    crop = cv2.resize(lens[y0:y0 + size, x0:x0 + size], None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

    def px(points):
        q = veo_camera.project(cam, frame_camera.lens_names(cam)[li], points)
        return (q - [x0, y0]) * scale

    for slot, ent in enumerate(slots):
        pos = tracks[f_out, ent]
        if np.isnan(pos[0]) or np.hypot(*(pos[:2] - centre[:2])) > 14:
            continue
        pose = pose_at(scene_dir, meta, f_out, slot, len(slots))
        if pose is None:
            continue
        world = pose + [pos[0], pos[1], 0.0]
        q = px(world)
        for a, b, _, part in BONES:
            pa, pb = q[NAMES.index(a)], q[NAMES.index(b)]
            if not (np.isnan(pa).any() or np.isnan(pb).any()):
                cv2.line(crop, tuple(pa.astype(int)), tuple(pb.astype(int)), (0, 255, 255), 2, cv2.LINE_AA)
        for k in range(len(JOINTS)):
            if not np.isnan(q[k]).any():
                cv2.circle(crop, tuple(q[k].astype(int)), 3, (0, 0, 255), -1, cv2.LINE_AA)
    bp = tracks[f_out, ball]
    if not np.isnan(bp[0]):
        foot, top = px([[bp[0], bp[1], 0.0], [bp[0], bp[1], bp[2] + 0.11]])
        cv2.circle(crop, tuple(foot.astype(int)), 10, (255, 255, 0), 1, cv2.LINE_AA)
        cv2.line(crop, tuple(foot.astype(int)), tuple(top.astype(int)), (255, 255, 0), 1, cv2.LINE_AA)
        cv2.circle(crop, tuple(top.astype(int)), 6, (0, 255, 0), 2, cv2.LINE_AA)
        cv2.putText(crop, f"Ball z={bp[2]:.2f} m", (8, 44), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
    cv2.putText(crop, f"{t:.2f} s", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
    return crop


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scene")
    ap.add_argument("camera")
    ap.add_argument("video")
    ap.add_argument("output")
    ap.add_argument("times", type=float, nargs="+")
    ap.add_argument("--player", default=None)
    ap.add_argument("--crop", type=int, default=560)
    a = ap.parse_args()
    meta, tracks = load_scene(a.scene)
    cam = veo_camera.load(a.camera)
    focus = next((i for i, e in enumerate(meta["entities"]) if e["id"] == a.player), None) if a.player else None
    tiles = [t for t in (draw(a.scene, meta, tracks, cam, a.video, t, focus, a.crop) for t in a.times) if t is not None]
    if not tiles:
        sys.exit("No crop: the ball (or the player) or the video frame is missing at the given times.")
    cols = min(2, len(tiles))
    rows = [np.hstack(tiles[i:i + cols] + [np.zeros_like(tiles[0])] * (cols - len(tiles[i:i + cols]))) for i in range(0, len(tiles), cols)]
    cv2.imwrite(a.output, np.vstack(rows))
    print(f"-> {a.output}")


if __name__ == "__main__":
    main()
