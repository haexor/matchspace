#!/usr/bin/env python3
"""Render camera for the fidelity report: a pinhole camera at the video lens that covers the scene's comparison region (helper module).

The viewer can only render a pinhole picture; the Veo lens has a rational distortion and a kink row (tools/veo_camera.py), which no
projection matrix reproduces. So the viewer renders an undistorted picture from the lens centre, looking along the ray of the region's
centre (no roll against the lens' up), with an off-axis frustum fitted to the rays of the region's border plus MARGIN, at SCALE times
the lens pixel density; `remap_tables` then gives, per region pixel, where its viewing ray lands in that picture, so that
`cv2.remap` resamples the render into the lens geometry exactly (up to the bilinear resampling).

Coordinates: pitch (x along the length, y across, z up; tools/veo_camera.py) and Three (x, y up, z = -pitch y; web/app/lib/scene/track.ts).
Pixel coordinates have the pixel centre at integers (as `veo_camera.project`). Research R1 of specs/019-photoreal-recreation.
Tests: tests/test_fidelity_camera.py.
"""
from dataclasses import dataclass
import math
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import veo_camera  # noqa: E402

MARGIN = 0.02      # the frustum covers the region's border rays plus this share of its span on each side
SCALE = 1.25       # render pixels per lens pixel (the resampling then does not soften the render)
NEAR, FAR = 0.5, 400.0
BORDER_STEP = 16   # pixels between the sampled border points of the region
TO_THREE = np.array([[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]])   # pitch -> Three (a proper rotation)


@dataclass
class RenderView:
    lens: str
    box: tuple          # x0, y0, width, height in lens pixels
    eye: np.ndarray     # lens centre (pitch coordinates)
    axes: np.ndarray    # rows: right, down, forward of the render camera (pitch coordinates)
    bounds: tuple       # a_min, a_max, b_min, b_max: normalised image coordinates (x / z, y / z) of the render's outer edges
    width: int
    height: int

    @property
    def ppu(self) -> float:
        """Render pixels per normalised unit (the same across and down: square pixels)."""
        return self.width / (self.bounds[1] - self.bounds[0])

    def to_hook(self) -> dict:
        """The view as the viewer's fidelity hook takes it (contracts/viewer.md): Three position, quaternion, frustum at `near`, size."""
        r, d, f = self.axes
        basis = np.column_stack([TO_THREE @ r, TO_THREE @ -d, TO_THREE @ -f])   # camera x right, y up, z backwards
        a0, a1, b0, b1 = self.bounds
        return {"position": [float(v) for v in TO_THREE @ self.eye], "quaternion": quaternion(basis),
                "frustum": {"left": a0 * NEAR, "right": a1 * NEAR, "top": -b0 * NEAR, "bottom": -b1 * NEAR, "near": NEAR, "far": FAR},
                "width": self.width, "height": self.height}


def quaternion(m) -> list:
    """Rotation matrix (3, 3) -> quaternion [x, y, z, w]."""
    m = np.asarray(m, float)
    tr = np.trace(m)
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        q = [(m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, 0.25 * s]
    else:
        i = int(np.argmax(np.diag(m)))
        j, k = (i + 1) % 3, (i + 2) % 3
        s = math.sqrt(1.0 + m[i, i] - m[j, j] - m[k, k]) * 2
        q = [0.0, 0.0, 0.0, (m[k, j] - m[j, k]) / s]
        q[i] = 0.25 * s
        q[j] = (m[j, i] + m[i, j]) / s
        q[k] = (m[k, i] + m[i, k]) / s
    return [float(v) for v in q]


def to_three(points) -> np.ndarray:
    """Pitch points (n, 3) -> Three coordinates (n, 3)."""
    return np.asarray(points, float).reshape(-1, 3) @ TO_THREE.T


def _border(box, step=BORDER_STEP):
    x0, y0, w, h = box
    xs = np.append(np.arange(x0, x0 + w - 1, step), x0 + w - 1)
    ys = np.append(np.arange(y0, y0 + h - 1, step), y0 + h - 1)
    return np.concatenate([np.column_stack([xs, np.full(len(xs), y0)]), np.column_stack([xs, np.full(len(xs), y0 + h - 1)]),
                           np.column_stack([np.full(len(ys), x0), ys]), np.column_stack([np.full(len(ys), x0 + w - 1), ys])]).astype(float)


def normalised(axes, d) -> np.ndarray:
    """Directions (n, 3) -> normalised image coordinates (n, 2) of a camera with rows right, down, forward."""
    p = np.asarray(d, float) @ np.asarray(axes).T
    return p[:, :2] / p[:, 2:3]


def region_view(cam, lens, box, scale=SCALE) -> RenderView:
    """Render camera for the region box (x0, y0, width, height) in lens pixels of `lens`."""
    x0, y0, w, h = box
    lp = cam["lenses"][lens]
    centre = np.array([[x0 + (w - 1) / 2, y0 + (h - 1) / 2]])
    f = veo_camera.rays(cam, lens, centre)[0]
    right = lp["W"][0]                                   # the lens' x axis in the world
    r = right - (right @ f) * f
    r /= np.linalg.norm(r)
    d = np.cross(f, r)                                   # x right, y down, z forward: y = z × x
    axes = np.stack([r, d, f])
    ab = normalised(axes, veo_camera.rays(cam, lens, _border(box)))
    lo, hi = ab.min(axis=0), ab.max(axis=0)
    mid = normalised(axes, veo_camera.rays(cam, lens, np.array([[x0, centre[0, 1]], [x0 + w - 1, centre[0, 1]]])))
    ppu = scale * (w - 1) / abs(mid[1, 0] - mid[0, 0])   # lens pixel density across the middle row, times scale
    span = hi - lo
    lo, hi = lo - MARGIN * span, hi + MARGIN * span
    width, height = int(math.ceil((hi[0] - lo[0]) * ppu)), int(math.ceil((hi[1] - lo[1]) * ppu))
    bounds = (float(lo[0]), float(lo[0] + width / ppu), float(lo[1]), float(lo[1] + height / ppu))
    return RenderView(lens=lens, box=tuple(int(v) for v in box), eye=np.asarray(lp["centre"], float), axes=axes, bounds=bounds,
                      width=width, height=height)


def render_pixels(view: RenderView, directions) -> np.ndarray:
    """World directions (n, 3) -> render pixel coordinates (n, 2), pixel centres at integers."""
    ab = normalised(view.axes, directions)
    return np.column_stack([(ab[:, 0] - view.bounds[0]) * view.ppu - 0.5, (ab[:, 1] - view.bounds[2]) * view.ppu - 0.5])


def remap_tables(cam, lens, box, view: RenderView):
    """(map_x, map_y) float32 of the region's shape for cv2.remap: per region pixel the render pixel its viewing ray lands on."""
    x0, y0, w, h = box
    u, v = np.meshgrid(np.arange(x0, x0 + w, dtype=float), np.arange(y0, y0 + h, dtype=float))
    px = render_pixels(view, veo_camera.rays(cam, lens, np.column_stack([u.ravel(), v.ravel()])))
    return px[:, 0].reshape(h, w).astype(np.float32), px[:, 1].reshape(h, w).astype(np.float32)
