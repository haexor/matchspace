#!/usr/bin/env python3
"""Cuts a comparison crop from the original video for a finished scene (for display below the scene in the viewer).

The crop is fixed for the whole scene (no wobble when comparing), covers all players and the ball of the scene and has the
aspect ratio 16:9. The frames follow the pace of the scene (25 Hz), so that frame n of the video belongs to frame n of the scene. The video
stays local next to the scene data (web/data/ is not in the repository); meta.json holds `reference` with file name and time reference.

Usage:
    .venv/bin/python tools/scene_reference.py SCENE_DIR CAMERA.json VIDEO [--width 1280] [--margin 90]
VIDEO is the scene clip (start = scene start). A broadcast scene (feature 032) shows the whole frame: its camera already follows the play.
"""
import argparse
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import frame_camera  # noqa: E402
import veo_camera  # noqa: E402
from scene_overlay import load_scene  # noqa: E402
import video_io  # noqa: E402

ASPECT = 16 / 9
MIN_WIDTH = 720        # pixels: the crop does not get smaller than this (otherwise only one player, huge)
HEAD = 2.0             # m: height up to which the players fit into the crop
MIN_LENS_POINTS = 10   # sampled points (every 5th frame, feet and head) a second lens needs to get a region of its own
LENS_W, LENS_H = veo_camera.LENS_SIZE


def regions(meta, tracks, cam, margin, least=MIN_LENS_POINTS):
    """[(lens, x0, y0, width, height)] in lens pixels, one per lens that shows the scene (at least `least` sampled points of players and
    ball), the lens with the most points first: fixed crops that contain every player and the ball seen in that lens. A broadcast
    camera follows the play, so its region is the whole frame."""
    if frame_camera.is_broadcast(cam):
        return [(0, 0, 0, *cam["lensSize"])]
    pts = {0: [], 1: []}
    for e in range(tracks.shape[1]):
        for f in range(0, len(tracks), 5):
            p = tracks[f, e]
            if np.isnan(p[0]):
                continue
            for z in (0.0, HEAD):
                for li, name in enumerate(veo_camera.LENSES):
                    uv = veo_camera.project(cam, name, [[p[0], p[1], z]])[0]
                    if not np.isnan(uv).any() and 0 <= uv[0] < LENS_W and 0 <= uv[1] < LENS_H:
                        pts[li].append(uv)
                        break
    order = sorted((li for li in pts if len(pts[li]) >= least or li == max(pts, key=lambda k: len(pts[k]))),
                   key=lambda li: (-len(pts[li]), li))
    return [(li, *_crop(np.array(pts[li]), margin)) for li in order if pts[li]]


def _crop(uv, margin):
    lo, hi = uv.min(axis=0) - margin, uv.max(axis=0) + margin
    cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
    w = max(hi[0] - lo[0], (hi[1] - lo[1]) * ASPECT, MIN_WIDTH)
    w = min(w, LENS_W, LENS_H * ASPECT)
    h = w / ASPECT
    x0, y0 = float(np.clip(cx - w / 2, 0, LENS_W - w)), float(np.clip(cy - h / 2, 0, LENS_H - h))
    return int(x0), int(y0), int(w), int(h)


def region(meta, tracks, cam, margin):
    """(lens, x0, y0, width, height) in lens pixels: fixed crop of the lens that shows most of the scene (all its players and the ball)."""
    return regions(meta, tracks, cam, margin)[0]


def render(video, out, lens, box, frames, width, lenses=2):
    x0, y0, w, h = box
    height = int(round(width / ASPECT / 2)) * 2
    cap = video_io.open_video(video)
    images = []
    while True:
        ok, image = cap.read()
        if not ok:
            break
        images.append(frame_camera.lens_images(image, lenses)[lens][y0:y0 + h, x0:x0 + w].copy())   # a view would keep every whole frame in memory
    if not images:
        raise SystemExit(f"no frames in {video}")
    ratio = video_io.frame_rate(video) / video_io.SCENE_FPS
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{width}x{height}", "-r", str(video_io.SCENE_FPS),
                           "-i", "-", "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-pix_fmt", "yuv420p", "-an",
                           "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    for f in range(frames):
        src = images[min(len(images) - 1, int(round(f * ratio)))]
        ff.stdin.write(cv2.resize(src, (width, height), interpolation=cv2.INTER_CUBIC).tobytes())
    ff.stdin.close()
    if ff.wait() != 0:
        raise SystemExit("ffmpeg failed")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scene")
    ap.add_argument("camera")
    ap.add_argument("video")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--margin", type=int, default=90)
    a = ap.parse_args()
    scene = Path(a.scene)
    meta, tracks = load_scene(scene)
    cam = veo_camera.load(a.camera)
    lens, x0, y0, w, h = region(meta, tracks, cam, a.margin)
    out = scene / "original.mp4"
    render(a.video, out, lens, (x0, y0, w, h), meta["frames"], a.width, len(frame_camera.lens_names(cam)))
    meta["reference"] = {"file": out.name, "startFrame": 0, "fps": meta["fps"],
                         "note": "Original crop, local only; frame n belongs to scene frame n"}
    atomic_write.write_json(scene / "meta.json", meta, ensure_ascii=False, indent=1)
    print(f"-> {out} (lens {frame_camera.lens_names(cam)[lens]}, crop {w}x{h} at {x0},{y0})")


if __name__ == "__main__":
    main()
