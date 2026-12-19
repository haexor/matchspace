"""The camera model of a broadcast shot and its fit to the pitch lines (feature 032; command line: tools/broadcast_camera.py).

A broadcast main camera stands at one place on the stand and pans, tilts and zooms. Per frame the view is q = (pan, tilt, roll, log f):
pan turns towards +x (0 looks along +y, across the pitch), tilt looks down, roll turns about the viewing axis, f is the focal length in
pixels (principal point at the image centre, square pixels, no distortion). The position C is one for the whole shot. The camera stands
on the near side (negative y), so +x is to the right in the image.

World coordinates as in tools/pitch_model.py: metres, origin at the centre spot, x along the pitch, y across, z up.
"""
import numpy as np
from scipy.optimize import least_squares

import pitch_lines

GRID_POSITIONS = ((0.0, -34.0 - 25.0, 15.0), (0.0, -34.0 - 25.0, 25.0),   # m: camera positions to start from (the fit then frees
                  (0.0, -34.0 - 45.0, 15.0), (0.0, -34.0 - 45.0, 25.0))   #    the position; a zoomed view needs dense view targets more)
GRID_FOCAL = tuple(700.0 * 1.2 ** k for k in range(11))     # px at the full image width: 700 .. 4300
GRID_TARGET_X = np.arange(-52.0, 52.5, 3.0)                 # m: where the view centre meets the ground
GRID_TARGET_Y = np.arange(-34.0, 34.5, 4.0)
GRID_KEEP = 12                               # best grid candidates that are refined
LOSS, F_SCALE = "soft_l1", 3.0               # robust loss of the line terms (pixels at the working size)


def rotation(q):
    """World -> camera rotation (rows: right, down, forward) of view q."""
    pan, tilt, roll = q[0], q[1], q[2]
    forward = np.array([np.sin(pan) * np.cos(tilt), np.cos(pan) * np.cos(tilt), -np.sin(tilt)])
    right = np.cross(forward, [0.0, 0.0, 1.0])
    right /= np.linalg.norm(right)
    down = np.cross(forward, right)
    c, s = np.cos(roll), np.sin(roll)
    return np.stack([c * right + s * down, -s * right + c * down, forward])


def matrix(q, size):
    """Camera matrix (3 × 3) of view q for an image of size (width, height)."""
    f = np.exp(q[3])
    return np.array([[f, 0.0, size[0] / 2], [0.0, f, size[1] / 2], [0.0, 0.0, 1.0]])


def project(points, position, q, size):
    """Pixels (n, 2) and depths (n,) of world points in view q at position, for an image of size (width, height)."""
    pc = (np.asarray(points, float) - position) @ rotation(q).T
    depth = pc[:, 2]
    with np.errstate(divide="ignore", invalid="ignore"):
        pix = pc[:, :2] / depth[:, None]
    f = np.exp(q[3])
    return np.column_stack([f * pix[:, 0] + size[0] / 2, f * pix[:, 1] + size[1] / 2]), depth


def look(position, target, focal):
    """View q of a camera at position looking at target (no roll)."""
    d = np.asarray(target, float) - np.asarray(position, float)
    return np.array([np.arctan2(d[0], d[1]), np.arctan2(-d[2], np.hypot(d[0], d[1])), 0.0, np.log(focal)])


def _scaled(q, evidence, full_width):
    """View q (focal length at full_width pixels across) for the working size of evidence."""
    out = np.array(q, float)
    out[3] += np.log(evidence.size[0] / full_width)
    return out


def score(evidence, points, position, q, full_width):
    """Mean chamfer distance (pixels at the working size) of view q against one frame's line evidence."""
    return pitch_lines.chamfer_score(*project(points, position, _scaled(q, evidence, full_width), evidence.size), evidence)


def residuals(evidence, points, position, q, full_width):
    return pitch_lines.chamfer_residuals(*project(points, position, _scaled(q, evidence, full_width), evidence.size), evidence)


def grid_start(evidence, points, full_width, keep=GRID_KEEP):
    """The best (score, position, q) of a grid of camera positions, view targets and focal lengths, best first."""
    found = []
    for c in GRID_POSITIONS:
        c = np.array(c)
        for tx in GRID_TARGET_X:
            for ty in GRID_TARGET_Y:
                for f in GRID_FOCAL:
                    q = look(c, (tx, ty, 0.0), f)
                    s = score(evidence, points, c, q, full_width)
                    if np.isfinite(s):
                        found.append((s, c, q))
    found.sort(key=lambda t: t[0])
    return found[:keep]


def refine_one(evidences, points, position, q, full_width, free_position=False, prior=None, prior_weight=0.0):
    """Moves view q (and the position, when free) until the projected lines lie on the lines of one frame, coarse to fine. prior (a view)
    adds a pull towards it with prior_weight pixels per radian (log f counts like radians): it keeps a frame with few lines in line with
    its neighbours and takes the shake out of the path."""
    x = np.concatenate([q, position]) if free_position else np.array(q, float)
    for ev in evidences:
        def fun(p):
            out = residuals(ev, points, p[4:7] if free_position else position, p[:4], full_width)
            if prior is not None and prior_weight > 0:
                out = np.concatenate([out, prior_weight * (p[:4] - prior)])
            return out
        scale = [0.01, 0.01, 0.01, 0.05] + ([1.0] * 3 if free_position else [])
        x = least_squares(fun, x, diff_step=1e-4, x_scale=scale, loss=LOSS, f_scale=F_SCALE, max_nfev=150).x
    return (x[:4], x[4:7]) if free_position else (x, np.asarray(position, float))


def shot_position(evidences, points, position, views, full_width):
    """One camera position for a shot: the median of the positions that single frames give when their position is free. A joint fit of
    all frames and the position got stuck where the start views had made up for a wrong position (measured on rendered frames)."""
    found = [refine_one([ev], points, position, q, full_width, free_position=True)[1] for ev, q in zip(evidences, views)]
    return np.median(found, axis=0), np.array(found)


def neighbour_prior(views, i):
    """The view frame i would have halfway between its neighbours (the ends keep their own)."""
    if 0 < i < len(views) - 1:
        return (np.asarray(views[i - 1]) + np.asarray(views[i + 1])) / 2
    return np.asarray(views[i])
