#!/usr/bin/env python3
"""Builds a backdrop from the Veo panorama: the real surroundings of the pitch as photos on vertical surfaces.

Behind the far touchline and behind the goals the video shows fence, trees and buildings. The viewer
only knows the ground; everything upright is missing. This tool projects the background image (median
over time, i.e. without players) via the camera model (tools/veo_camera.py) onto three vertical
surfaces at the edge of the aerial view: far touchline, left and right pitch end. From the camera
position the image is exact. From other positions it is a flat backdrop: whatever stands in front of the surface
(goals, floodlight masts) is painted onto it and does not move along. The camera side
is not seen by the camera, so there is no backdrop there.

Usage:
    .venv/bin/python tools/veo_backdrop.py CAMERA.json VIDEO_OR_BACKGROUND_IMAGE MATCH_DIR [MATCH_DIR ...]

The match folder already needs the aerial view (tools/veo_ground.py): the surfaces stand at its edge.
Writes MATCH_DIR/backdrop_far.webp, backdrop_left.webp, backdrop_right.webp (with transparency:
sky is see-through) and enters them in meta.json under pitch.backdrop:
    {"sky": "#rrggbb", "walls": [{"file", "from": [x, y], "to": [x, y], "base": z, "height": h, "open": "from"|"to"}, ...]}
from/to in pitch coordinates (metres), seen from the pitch from left to right; the image runs
horizontally from from to to, vertically from base to base + height. open names an end at which
the backdrop ends freely (towards the camera side); the viewer fades it out there.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import veo_camera  # noqa: E402

HEIGHT = 24.0     # metres, the backdrop reaches at most this high
PX_PER_M = 16
FADE = {"left": 0.4, "right": 0.4, "far": 0.4, "near": 0.9}  # transition from the aerial view into the surroundings (metres)


def sky_colour(image):
    """Mean colour of the sky: bright, weakly saturated pixels in the top third of the image."""
    top = image[:image.shape[0] // 3]
    hsv = cv2.cvtColor(top, cv2.COLOR_BGR2HSV)
    sky = top[(hsv[..., 2] > 170) & (hsv[..., 1] < 70)]
    if len(sky) < 500:
        return None
    return np.median(sky, axis=0)


def goal_patch(cam, start, end, w, h, side):
    """Mask of the spot where the goal of this pitch side is painted onto the surface (side: -1 left, 1 right).

    The viewer renders the goal itself in 3D; the painted one would otherwise stand behind it as a second goal."""
    L = cam["pitch"]["length"]
    eye = cam["position"]
    x_wall = start[0]
    corners = np.array([[side * (L / 2 + dx), y, z] for dx in (0.0, 2.2) for y in (-4.1, 4.1) for z in (0.0, 2.9)])
    t = (x_wall - eye[0]) / (corners[:, 0] - eye[0])            # extend the ray camera -> corner to the surface
    hit = eye[None] + (corners - eye[None]) * t[:, None]
    u = (hit[:, 1] - start[1]) / (end[1] - start[1]) * w
    v = (1 - hit[:, 2] / HEIGHT) * h
    mask = np.zeros((h, w), np.uint8)
    cv2.fillConvexPoly(mask, cv2.convexHull(np.column_stack([u, v]).astype(np.int32)), 255)
    return mask


def from_lenses(cam, background, points):
    """Colours (n, 3) the panorama shows at world points (n, 3), blended where both lenses see them, and the weight (n,): 0 where neither does."""
    size = cam["lensSize"]
    toward = points - cam["position"][None]
    toward /= np.linalg.norm(toward, axis=1, keepdims=True)
    out, total = np.zeros((len(points), 3), np.float32), np.zeros(len(points), np.float32)
    for li, lens in enumerate(veo_camera.LENSES):
        uv = np.nan_to_num(veo_camera.project(cam, lens, points), nan=-1e4)
        inside = (uv[:, 0] >= 0) & (uv[:, 0] <= size[0] - 1) & (uv[:, 1] >= 0) & (uv[:, 1] <= size[1] - 1)
        # Cross-check: at the edge of the image field the camera model yields pixels that actually look elsewhere.
        back = veo_camera.rays(cam, lens, uv[inside])
        back /= np.linalg.norm(back, axis=1, keepdims=True)
        inside[inside] = (back * toward[inside]).sum(axis=1) > np.cos(np.radians(1.0))
        at = np.flatnonzero(inside)
        dist = np.minimum.reduce([uv[at, 0], size[0] - 1 - uv[at, 0], uv[at, 1], size[1] - 1 - uv[at, 1]])
        weight = np.clip(dist, 0, 120).astype(np.float32)
        lens_image = background[li * size[1]:(li + 1) * size[1]]
        for part in (np.array_split(np.arange(len(at)), len(at) // 30000 + 1) if len(at) else []):          # OpenCV maps at most 32767 rows
            u, v = uv[at[part]].astype(np.float32).T
            colour = cv2.remap(lens_image, u[:, None], v[:, None], cv2.INTER_LINEAR)[:, 0].astype(np.float32)
            out[at[part]] += colour * weight[part, None]
        total[at] += weight
    return out / np.maximum(total, 1e-6)[:, None], total


def wall_image(cam, background, start, end, sky, goal=0):
    """Image of a vertical surface from start to end. Returns: image and its height in metres."""
    start, end = np.asarray(start, float), np.asarray(end, float)
    w = int(round(np.linalg.norm(end - start) * PX_PER_M))
    h = int(round(HEIGHT * PX_PER_M))
    along = (np.arange(w) + 0.5) / w
    up = HEIGHT * (1 - (np.arange(h) + 0.5) / h)
    xy = start[None] + (end - start)[None] * along[:, None]
    grid = np.column_stack([np.tile(xy, (h, 1)), np.repeat(up, w)])
    out, total = from_lenses(cam, background, grid)
    out, total = out.reshape(h, w, 3), total.reshape(h, w)
    covered = total > 0
    out = out.astype(np.uint8)
    if goal:
        out = cv2.inpaint(out, goal_patch(cam, start, end, w, h, goal) & (covered * 255).astype(np.uint8), 5, cv2.INPAINT_TELEA)
    # Above what the camera sees nothing is known: the surface ends just above it. In that
    # strip the topmost seen row fades out smeared (the viewer blends it into the sky).
    rows = np.flatnonzero(covered.mean(axis=1) >= 0.5)
    top = rows[0] if len(rows) else 0
    first = np.argmax(covered, axis=0)                       # per column the topmost seen row
    first[~covered.any(axis=0)] = h - 1
    fill = out[np.minimum(first + 2, h - 1), np.arange(w)]
    smear = cv2.blur(np.repeat(fill[None], h, axis=0), (41, 1))
    soft = cv2.GaussianBlur(covered.astype(np.float32), (0, 0), 2.5)[..., None]
    out = (out * soft + smear * (1 - soft)).astype(np.uint8)
    # Sky see-through: bright, low-colour areas connected to the top image edge. This way only the
    # silhouette of trees and houses stands in front of the viewer's sky.
    hsv = cv2.cvtColor(out, cv2.COLOR_BGR2HSV)
    bright = (((hsv[..., 2] > 150) & (hsv[..., 1] < 75)) | ((hsv[..., 0] > 90) & (hsv[..., 0] < 130) & (hsv[..., 2] > 150))).astype(np.uint8)  # white or sky blue
    bright[~covered] = 1
    count, label = cv2.connectedComponents(bright, connectivity=4)
    above = np.unique(label[0][bright[0] > 0])
    sky_mask = np.isin(label, above) & (bright > 0)
    alpha = cv2.GaussianBlur((~sky_mask).astype(np.float32), (0, 0), 0.8)
    extra = int((h - top) * 0.28)
    crop = max(0, top - extra)
    return np.dstack([out, (alpha * 255).astype(np.uint8)])[crop:], HEIGHT * (h - crop) / h


def main(camera_path, source, *match_dirs):
    cam = veo_camera.load(camera_path)
    L, W = cam["pitch"]["length"], cam["pitch"]["width"]
    background = cv2.imread(source) if Path(source).suffix.lower() in (".png", ".jpg", ".jpeg") else veo_camera.background(source)
    size = cam["lensSize"]
    sky = sky_colour(background[:size[1]])
    if sky is None:
        sky = sky_colour(background[size[1]:])
    if sky is None:
        sky = np.array([235.0, 225.0, 215.0])
    for match_dir in match_dirs:
        match_dir = Path(match_dir)
        meta = json.loads((match_dir / "meta.json").read_text())
        texture = meta["pitch"].get("texture")
        if not texture:
            sys.exit(f"{match_dir}: compute the aerial view first (tools/veo_ground.py)")
        m = texture["margin"]
        m = m if isinstance(m, dict) else {k: m for k in ("left", "right", "near", "far")}
        x0, x1, y0, y1 = -L / 2 - m["left"], L / 2 + m["right"], -W / 2 - m["near"], W / 2 + m["far"]
        walls = []
        for name, start, end, goal, opening in (("left", (x0, y0), (x0, y1), -1, "from"), ("far", (x0, y1), (x1, y1), 0, None), ("right", (x1, y1), (x1, y0), 1, "to")):
            image, height = wall_image(cam, background, start, end, sky, goal)
            file = f"backdrop_{name}.webp"
            cv2.imwrite(str(match_dir / file), image, [cv2.IMWRITE_WEBP_QUALITY, 88])
            (match_dir / f"backdrop_{name}.jpg").unlink(missing_ok=True)  # state from before the switch to WebP
            walls.append({"file": file, "from": [round(v, 3) for v in start], "to": [round(v, 3) for v in end], "base": 0.0, "height": round(height, 2)})
            if opening:
                walls[-1]["open"] = opening
            print(f"{match_dir / file}: {image.shape[1]}×{image.shape[0]}, {height:.1f} m high")
        meta["pitch"]["backdrop"] = {
            "sky": "#%02x%02x%02x" % tuple(int(round(c)) for c in sky[::-1]),
            "walls": walls,
            "note": "Surroundings from the Veo panorama on vertical surfaces at the edge of the aerial image (tools/veo_backdrop.py); "
                    "accurate only from the camera position, otherwise a flat backdrop",
        }
        meta["pitch"]["texture"]["fade"] = FADE
        atomic_write.write_json(match_dir / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
