"""Graphics on a broadcast picture (score bug, broadcaster logo): pixels that keep their colour while the camera moves and that are not
pitch grass (feature 032). The mask is used to leave these pixels out of the pitch lines and the detections.
"""
from pathlib import Path

import cv2
import numpy as np

import pitch_lines
import video_io

STILL = 6.0           # grey levels: a pixel whose standard deviation over the shot stays below this does not move with the picture
GROW = 4              # pixels added around every graphics region
SAMPLES = 40          # frames read evenly over a clip for its mask


def overlay_mask(frames):
    """Graphics mask (bool, height × width) from frames sampled over one shot (BGR images of equal size; at least 5)."""
    if len(frames) < 5:
        raise ValueError("at least 5 frames are needed to tell graphics from the moving picture")
    grey = np.stack([cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32) for f in frames])
    still = grey.std(axis=0) < STILL
    grass_share = np.mean([pitch_lines.grass(f) for f in frames], axis=0)
    mask = still & (grass_share < 0.5)
    mask = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    return cv2.dilate(mask, np.ones((2 * GROW + 1, 2 * GROW + 1), np.uint8)).astype(bool)


def from_video(path, samples=SAMPLES):
    """Graphics mask of a clip of one shot, from frames read evenly over it."""
    cap = video_io.open_video(path)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    wanted, frames = set(np.linspace(0, max(n - 1, 0), min(samples, n)).round().astype(int).tolist()), []
    for i in range(n):
        ok, image = cap.read()
        if not ok:
            break
        if i in wanted:
            frames.append(image)
    cap.release()
    return overlay_mask(frames)


def inside(mask, points):
    """Per point (n, 2) in pixels: does it lie on the graphics? Points outside the picture do not."""
    p = np.round(np.asarray(points, float).reshape(-1, 2)).astype(int)
    ok = (p[:, 0] >= 0) & (p[:, 0] < mask.shape[1]) & (p[:, 1] >= 0) & (p[:, 1] < mask.shape[0])
    out = np.zeros(len(p), bool)
    out[ok] = mask[p[ok, 1], p[ok, 0]]
    return out


def png(mask):
    """The mask as PNG bytes (255 = graphics), to be written with atomic_write.write_bytes: the ball search reads it back."""
    return cv2.imencode(".png", mask.astype(np.uint8) * 255)[1].tobytes()


def load(path):
    """The mask saved next to a detection file, or None."""
    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE) if path and Path(path).exists() else None
    return None if image is None else image > 127
