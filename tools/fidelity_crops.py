#!/usr/bin/env python3
"""Images of the fidelity report for the owner (helper module of tools/fidelity_report.py; they show minors and stay in the scene folder):

  crops/<frame>/<player>.png   video crop | render crop | difference (ΔE00 heat map 0..HEAT_MAX, render outline cyan, video mask magenta)
  crops/<frame>/region.jpg     video region and render side by side (region-<lens>.jpg for the region of a second lens)
"""
from pathlib import Path
import sys

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import fidelity_measure as fm  # noqa: E402

STRIP_HEIGHT = 160
PAD = 10
HEAT_MAX = 20.0      # ΔE00 shown as the hottest colour
CYAN, MAGENTA = (255, 255, 0), (255, 0, 255)


def _encode(path, image, ext):
    ok, data = cv2.imencode(ext, image, [cv2.IMWRITE_JPEG_QUALITY, 90] if ext == ".jpg" else [])
    if not ok:
        raise ValueError(f"cannot encode {path}")
    atomic_write.write_bytes(path, data.tobytes())


def _outline(image, mask, colour):
    contours, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    cv2.drawContours(image, contours, -1, colour, 1)


def strip(video, beauty, video_lab, render_lab, visible, mask):
    """Video | render | difference of one player, each STRIP_HEIGHT pixels high."""
    both = visible | mask
    v, u = np.nonzero(both)
    y0, y1 = max(v.min() - PAD, 0), min(v.max() + PAD + 1, both.shape[0])
    x0, x1 = max(u.min() - PAD, 0), min(u.max() + PAD + 1, both.shape[1])
    sl = (slice(y0, y1), slice(x0, x1))
    de = fm.ciede2000(render_lab[sl], video_lab[sl])
    heat = cv2.applyColorMap(np.clip(de / HEAT_MAX * 255, 0, 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
    _outline(heat, visible[sl], CYAN)
    _outline(heat, mask[sl], MAGENTA)
    scale = STRIP_HEIGHT / (y1 - y0)
    size = (max(1, int(round((x1 - x0) * scale))), STRIP_HEIGHT)
    parts = [cv2.resize(p, size, interpolation=cv2.INTER_NEAREST) for p in (video[sl], beauty[sl], heat)]
    return np.hstack(parts)


def write(folder: Path, result: dict) -> None:
    images = result["_images"]
    for im in images if isinstance(images, list) else [images]:
        out = Path(folder) / "crops" / f"{im['frame']:04d}"
        out.mkdir(parents=True, exist_ok=True)
        _encode(out / f"{im.get('name', 'region')}.jpg", np.hstack([im["video"], im["beauty"]]), ".jpg")
        for pid, visible, mask in im["crops"]:
            _encode(out / f"{pid}.png", strip(im["video"], im["beauty"], im["videoLab"], im["renderLab"], visible, mask), ".png")
