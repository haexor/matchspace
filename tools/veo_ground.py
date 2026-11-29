#!/usr/bin/env python3
"""Computes an aerial view of the pitch from the Veo panorama (grass, lines, surroundings at ground level).

Every point of the ground is looked up in the video via the camera model (tools/veo_camera.py).
The median is taken per point over many frames, so players and ball disappear.
Everything that is not on the ground (goals, boards, spectators) appears folded over
and distorted; therefore only a narrow margin around the pitch is included: up to about the
fence, where the backdrop from tools/veo_backdrop.py stands. On the far side the image is
blurry, because the camera delivers only a few pixels per metre there.

Usage:
    .venv/bin/python tools/veo_ground.py CAMERA.json VIDEO MATCH_DIR [MATCH_DIR ...]

Writes MATCH_DIR/ground.jpg and enters the image in meta.json under pitch.texture
(margin: margin per side in metres; left/right are the pitch ends, far the far touchline, near the camera side).
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import veo_camera  # noqa: E402
import video_io  # noqa: E402

MARGIN = {"left": 3.5, "right": 3.5, "far": 2.0, "near": 1.6}  # metres of margin around the pitch, per side
PX_PER_M = 28
SAMPLES = 31      # frames the median runs over


def sharpen_lines(ground, inside):
    """Makes the white lines of the aerial view narrower and brighter without moving them.

    On the far side the lines are smeared half a metre wide and correspondingly pale. Here the white
    share is determined per pixel (bright in all colour channels, relative to the surrounding grass) and its
    cross-section is sharpened: share relative to the local maximum of the surroundings, raised to gamma, and the maximum
    itself raised. The line stays where the video shows it; deliberately no redrawing from standard dimensions, because
    the players stand relative to the lines of the video. Yellow small-pitch lines are left untouched.
    inside: mask of the area in which lines are processed."""
    gamma, peak = 4.0, 0.9
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(1.6 * PX_PER_M) | 1,) * 2)
    grass = cv2.morphologyEx(ground, cv2.MORPH_OPEN, kernel).astype(np.float32)   # image without narrow bright bands
    span = np.maximum(235.0 - grass, 1.0)
    share = np.clip(((ground - grass) / span).min(axis=2), 0, 1)                   # white share per pixel
    share[~inside] = 0
    share = cv2.GaussianBlur(share, (0, 0), 0.11 * PX_PER_M)   # smooths the beading along the line
    top = cv2.dilate(share, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(0.7 * PX_PER_M) | 1,) * 2))
    top = cv2.GaussianBlur(top, (0, 0), 0.15 * PX_PER_M)
    is_line = np.clip((top - 0.08) / 0.08, 0, 1)                                    # weak noise stays as it is
    with np.errstate(divide="ignore", invalid="ignore"):
        thin = np.where(top > 1e-3, np.clip(share / top, 0, 1) ** gamma, 0) * np.maximum(top, peak)
    new = share + (thin - share) * is_line
    return np.clip(ground + (new - share)[..., None] * span, 0, 255).astype(np.uint8)


def main(camera_path, video, *match_dirs):
    cam = veo_camera.load(camera_path)
    size, L, W = cam["lensSize"], cam["pitch"]["length"], cam["pitch"]["width"]
    xs = np.arange(-L / 2 - MARGIN["left"], L / 2 + MARGIN["right"], 1 / PX_PER_M) + 0.5 / PX_PER_M
    ys = np.arange(W / 2 + MARGIN["far"], -W / 2 - MARGIN["near"], -1 / PX_PER_M) - 0.5 / PX_PER_M  # row 0 = far side
    gx, gy = np.meshgrid(xs, ys)
    grid = np.column_stack([gx.ravel(), gy.ravel(), np.zeros(gx.size)])
    maps, edge = [], []
    for li, lens in enumerate(("left", "right")):
        uv = np.nan_to_num(veo_camera.project(cam, lens, grid), nan=-1e4).reshape(len(ys), len(xs), 2)
        inside = (uv[..., 0] >= 0) & (uv[..., 0] <= size[0] - 1) & (uv[..., 1] >= 0) & (uv[..., 1] <= size[1] - 1)
        # distance to the lens image edge: decides which lens wins in the overlap
        dist = np.minimum.reduce([uv[..., 0], size[0] - 1 - uv[..., 0], uv[..., 1], size[1] - 1 - uv[..., 1]])
        edge.append(np.where(inside, dist, -1))
        maps.append((uv[..., 0].astype(np.float32), (uv[..., 1] + li * size[1]).astype(np.float32)))
    weight = np.clip(np.stack(edge), 0, 120).astype(np.float32)
    covered = weight.sum(axis=0) > 0
    weight /= np.maximum(weight.sum(axis=0), 1e-6)

    cap = video_io.open_video(video)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    stack = []
    for k in range(SAMPLES):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int((k + 0.5) * total / SAMPLES))
        ok, image = cap.read()
        if not ok:
            continue
        warped = sum(cv2.remap(image, mx, my, cv2.INTER_LINEAR).astype(np.float32) * weight[i][..., None]
                     for i, (mx, my) in enumerate(maps))
        stack.append(warped.astype(np.uint8))
        print(f"{k + 1}/{SAMPLES}", end="\r", flush=True)
    ground = np.median(np.stack(stack), axis=0).astype(np.uint8)
    # Uncovered spots: mean grass colour
    ground[~covered] = np.median(ground[covered].reshape(-1, 3), axis=0)
    print(f"\n{covered.mean():.0%} of the area covered by the video, image {ground.shape[1]}×{ground.shape[0]}")
    inside = (np.abs(gx) < L / 2 + 0.3) & (np.abs(gy) < W / 2 + 0.3)
    ground = sharpen_lines(ground, inside)
    for match_dir in match_dirs:
        match_dir = Path(match_dir)
        cv2.imwrite(str(match_dir / "ground.jpg"), ground, [cv2.IMWRITE_JPEG_QUALITY, 88])
        meta = json.loads((match_dir / "meta.json").read_text())
        fade = (meta["pitch"].get("texture") or {}).get("fade")  # set by tools/veo_backdrop.py
        meta["pitch"]["texture"] = {"file": "ground.jpg", "margin": MARGIN,
                                    "note": "Aerial image from the Veo panorama, median over time (tools/veo_ground.py)"}
        if fade:
            meta["pitch"]["texture"]["fade"] = fade
        atomic_write.write_json(match_dir / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)
        print(f"-> {match_dir / 'ground.jpg'}")


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
