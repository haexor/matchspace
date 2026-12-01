#!/usr/bin/env python3
"""Measures of the fidelity report: how close the rendered scene is to the video at one moment (helper module, pure).

All images here are crops of the comparison region in lens pixels (the render already resampled into the lens geometry,
tools/fidelity_camera.py), BGR uint8; masks are bool images of the same shape. Region coordinates + (x0, y0) of the region box are lens
pixels. Research R2-R4 of specs/019-photoreal-recreation:

  ids         decode_ids, silhouettes: entity and body region per render pixel from the viewer's `ids` pass
  video       assign_masks: which YOLO person mask belongs to which player (by the scene's own keypoints, never by the render)
  position    base_point, position_error: the silhouettes' base points on the ground, split across / along the viewing ray
  outline     iou
  colour      ciede2000, region_colours: ΔE00 of the median Lab colours per body region on smoothed images
  pitch       pitch_stats: colour, contrast and the mowing stripes of the free pitch
  ball        ball_error
  status      measurable: why a player cannot be measured at a moment
Tests: tests/test_fidelity_measure.py, tests/test_fidelity_measure_status.py.
"""
from pathlib import Path
import sys

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import veo_camera  # noqa: E402

REGIONS = ("other", "skin", "hair", "shirt", "shorts", "socks", "boots")   # = web/app/lib/scene/id-pass.ts REGIONS
COLOUR_REGIONS = ("shirt", "shorts", "socks", "skin", "hair")
BALL_CODE = 255
BASE_SHARE = 0.06       # the base point is the column mean of the lowest 6 % of a silhouette's rows
SMOOTH_SIGMA = 1.0      # px: both images are smoothed before colours are measured (compression blocks, colour noise)
MIN_REGION_PX = 12      # a region with fewer pixels after erosion is not measurable ("small")
KP_CONFIDENCE = 0.5     # keypoints of the scene's detections used to assign a video mask
MIN_KP_SHARE = 0.3      # a mask needs this share of a player's confident keypoints
VISIBLE_SHARE = 0.8     # below this share of its solo silhouette a player counts as occluded in the render
COVERED_SHARE = 0.25    # another person's video mask covering this much of the player's keypoint box: occluded
REASONS = ("cutOff", "occluded", "noMask", "noPose", "camera")


# ---------------------------------------------------------------- ids pass

def decode_ids(ids_bgr):
    """(entity code (H, W) int: 0 background, k = entity index + 1, 255 ball; region code (H, W) int) of an `ids` image (BGR)."""
    ids_bgr = np.asarray(ids_bgr)
    return ids_bgr[..., 2].astype(int), ids_bgr[..., 1].astype(int)


def silhouettes(code, entities):
    """{entity id: bool mask} of every entity drawn in the code image ('ball' for the ball)."""
    out = {}
    for k in np.unique(code):
        if k == 0:
            continue
        name = "ball" if k == BALL_CODE else (entities[k - 1] if 0 < k <= len(entities) else None)
        if name:
            out[name] = code == k
    return out


# ---------------------------------------------------------------- video masks

def _hull_mask(points, shape):
    m = np.zeros(shape, np.uint8)
    if len(points) >= 3:
        cv2.fillConvexPoly(m, cv2.convexHull(np.round(points).astype(np.int32)), 1)
    return m > 0


def assign_masks(masks, keypoints):
    """{player: index into masks or None}. keypoints: {player: (17, 3) u, v, confidence in region coordinates}. A mask belongs to the
    player whose confident keypoints it contains most (at least MIN_KP_SHARE of them); ties by overlap with the keypoint hull; one mask
    per player and one player per mask (greedy, best first)."""
    pairs = []
    for player, kp in keypoints.items():
        kp = np.asarray(kp, float)
        ok = kp[:, 2] >= KP_CONFIDENCE
        if ok.sum() < 3 or not masks:
            continue
        pts = kp[ok, :2]
        shape = masks[0].shape
        u, v = np.round(pts[:, 0]).astype(int), np.round(pts[:, 1]).astype(int)    # round first: 1282.6 is pixel 1283
        inside = (u >= 0) & (u < shape[1]) & (v >= 0) & (v < shape[0])
        if not inside.any():
            continue
        ui, vi = u[inside], v[inside]
        hull = _hull_mask(pts[inside], shape)
        for mi, m in enumerate(masks):
            share = float(m[vi, ui].sum()) / len(pts)
            if share >= MIN_KP_SHARE:
                pairs.append((share, float((m & hull).sum()), player, mi))
    out = {p: None for p in keypoints}
    used = set()
    for share, hull_overlap, player, mi in sorted(pairs, key=lambda t: (-t[0], -t[1], t[2], t[3])):
        if out[player] is None and mi not in used:
            out[player] = mi
            used.add(mi)
    return out


# ---------------------------------------------------------------- position and outline

def base_point(mask):
    """(u, v) region coordinates of the silhouette's base: column mean of its lowest BASE_SHARE rows, at its lowest row; None if empty."""
    rows = np.flatnonzero(mask.any(axis=1))
    if not len(rows):
        return None
    top, bottom = rows[0], rows[-1]
    low = max(top, int(np.floor(bottom - BASE_SHARE * (bottom - top + 1))) + 1)
    v, u = np.nonzero(mask[low:bottom + 1])
    return float(u.mean()), float(bottom)


def centroid(mask):
    v, u = np.nonzero(mask)
    return (float(u.mean()), float(v.mean())) if len(u) else None


def position_error(cam, lens, box, rendered, video):
    """Ground distance (m) of two base points (region coordinates) and its split (across, along) the viewing ray from the camera; the
    sign of `along` is positive when the render stands farther from the camera. None when a point does not reach the ground."""
    x0, y0 = box[0], box[1]
    g, _ = veo_camera.to_ground(cam, lens, np.array([[rendered[0] + x0, rendered[1] + y0], [video[0] + x0, video[1] + y0]]))
    if np.isnan(g).any():
        return None
    eye = np.asarray(cam["lenses"][lens]["centre"], float)[:2]
    ray = g[1] - eye
    ray /= np.linalg.norm(ray)
    e = g[0] - g[1]
    return {"positionM": float(np.linalg.norm(e)), "acrossM": float(e @ np.array([-ray[1], ray[0]])), "alongM": float(e @ ray)}


def iou(a, b):
    union = np.logical_or(a, b).sum()
    return float(np.logical_and(a, b).sum() / union) if union else 0.0


# ---------------------------------------------------------------- colour

def ciede2000(lab1, lab2):
    """CIEDE2000 colour difference of Lab colours (..., 3) (Sharma, Wu, Dalal 2005)."""
    L1, a1, b1 = np.moveaxis(np.asarray(lab1, float), -1, 0)
    L2, a2, b2 = np.moveaxis(np.asarray(lab2, float), -1, 0)
    C1, C2 = np.hypot(a1, b1), np.hypot(a2, b2)
    Cm7 = ((C1 + C2) / 2) ** 7
    G = 0.5 * (1 - np.sqrt(Cm7 / (Cm7 + 25.0 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1p = np.degrees(np.arctan2(b1, a1p)) % 360
    h2p = np.degrees(np.arctan2(b2, a2p)) % 360
    dLp, dCp = L2 - L1, C2p - C1p
    dh = h2p - h1p
    dh = np.where(dh > 180, dh - 360, np.where(dh < -180, dh + 360, dh))
    dh = np.where(C1p * C2p == 0, 0.0, dh)
    dHp = 2 * np.sqrt(C1p * C2p) * np.sin(np.radians(dh / 2))
    Lm, Cm = (L1 + L2) / 2, (C1p + C2p) / 2
    hs = h1p + h2p
    hm = np.where(C1p * C2p == 0, hs, np.where(np.abs(h1p - h2p) <= 180, hs / 2, np.where(hs < 360, (hs + 360) / 2, (hs - 360) / 2)))
    T = (1 - 0.17 * np.cos(np.radians(hm - 30)) + 0.24 * np.cos(np.radians(2 * hm)) + 0.32 * np.cos(np.radians(3 * hm + 6))
         - 0.20 * np.cos(np.radians(4 * hm - 63)))
    d_theta = 30 * np.exp(-(((hm - 275) / 25) ** 2))
    Rc = 2 * np.sqrt(Cm ** 7 / (Cm ** 7 + 25.0 ** 7))
    Sl = 1 + 0.015 * (Lm - 50) ** 2 / np.sqrt(20 + (Lm - 50) ** 2)
    Sc, Sh = 1 + 0.045 * Cm, 1 + 0.015 * Cm * T
    Rt = -np.sin(np.radians(2 * d_theta)) * Rc
    return np.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2 + Rt * (dCp / Sc) * (dHp / Sh))


def to_lab(bgr):
    """Smoothed BGR uint8 image -> Lab float (L 0..100)."""
    f = cv2.GaussianBlur(np.asarray(bgr, np.float32) / 255.0, (0, 0), SMOOTH_SIGMA)
    return cv2.cvtColor(f, cv2.COLOR_BGR2Lab)


def region_colours(render_lab, video_lab, region, video_mask, video_lab_shifted=None):
    """{region: ΔE00 or None} of a player. region: (H, W) region code of the player's render silhouette (-1 elsewhere); video_mask: the
    player's video mask. Per region the render pixels (eroded by 1 px) inside the video mask select both pixel sets; ΔE00 of their
    median Lab colours. `video_lab_shifted` replaces the render side (twin frame: the noise of the video against itself)."""
    kernel = np.ones((3, 3), np.uint8)
    other = render_lab if video_lab_shifted is None else video_lab_shifted
    out = {}
    for name in COLOUR_REGIONS:
        m = cv2.erode((region == REGIONS.index(name)).astype(np.uint8), kernel) > 0
        m &= video_mask
        if m.sum() < MIN_REGION_PX:
            out[name] = None
            continue
        out[name] = float(ciede2000(np.median(other[m], axis=0), np.median(video_lab[m], axis=0)))
    return out


# ---------------------------------------------------------------- pitch and ball

def pitch_stats(render_lab, video_lab, free, ground_x, bin_m=1.0):
    """Pitch colour ΔE00, contrast ratio (lightness spread render / video) and the correlation of the lightness profile along the pitch
    length (mowing stripes) over the free pitch pixels `free`; ground_x: (H, W) pitch length coordinate of each pixel."""
    if free.sum() < 100:
        return None
    r, v = render_lab[free], video_lab[free]
    de = float(ciede2000(np.median(r, axis=0), np.median(v, axis=0)))
    contrast = float(r[:, 0].std() / max(v[:, 0].std(), 1e-6))
    x = ground_x[free]
    bins = np.floor(x / bin_m).astype(int)
    keys, inverse, counts = np.unique(bins, return_inverse=True, return_counts=True)
    ok = counts >= 20
    if ok.sum() < 5:
        return {"deltaE": de, "contrastRatio": contrast, "stripeCorrelation": None}
    pr = np.array([np.median(r[inverse == i, 0]) for i in np.flatnonzero(ok)])
    pv = np.array([np.median(v[inverse == i, 0]) for i in np.flatnonzero(ok)])
    pr, pv = pr - pr.mean(), pv - pv.mean()
    den = np.sqrt((pr ** 2).sum() * (pv ** 2).sum())
    return {"deltaE": de, "contrastRatio": contrast, "stripeCorrelation": float((pr * pv).sum() / den) if den > 0 else None}


def ball_error(cam, lens_index, ball_world, detected, metres_per_pixel):
    """{status, reason, errorPx, errorM}: the scene's ball (pitch x, y, z) projected into the lens against the detected pixel
    (lens, u, v); not measurable when the detector has no ball in this frame or in another lens."""
    if detected is None or np.isnan(detected).any() or int(detected[0]) != lens_index or ball_world is None or np.isnan(ball_world).any():
        return {"status": "notMeasurable", "reason": "notDetected"}
    uv = veo_camera.project(cam, veo_camera.LENSES[lens_index], [ball_world])[0]
    if np.isnan(uv).any():
        return {"status": "notMeasurable", "reason": "camera"}
    px = float(np.hypot(*(uv - np.asarray(detected[1:3], float))))
    return {"status": "measured", "reason": None, "errorPx": px, "errorM": px * float(metres_per_pixel)}


# ---------------------------------------------------------------- status

def kp_box(kp):
    kp = np.asarray(kp, float)
    ok = kp[:, 2] >= KP_CONFIDENCE
    if ok.sum() < 3:
        return None
    lo, hi = kp[ok, :2].min(axis=0), kp[ok, :2].max(axis=0)
    return np.array([lo[0], lo[1], hi[0], hi[1]])


def covered(box, other_masks):
    """Largest share of the box covered by another person's mask (pixels of the mask inside the box / box area)."""
    if box is None:
        return 0.0
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    area = max((x1 - x0) * (y1 - y0), 1)
    best = 0.0
    for m in other_masks:
        sub = m[max(y0, 0):max(y1, 0), max(x0, 0):max(x1, 0)]
        best = max(best, float(sub.sum()) / area)
    return best


def measurable(drawn, solo, visible, video_mask, cover_share, base_ok):
    """None when the player can be measured, else the reason (in this order): noPose (no figure drawn), cutOff (the render silhouette
    touches the region border), occluded (visible share of the solo silhouette below VISIBLE_SHARE or another mask covers more than
    COVERED_SHARE of the keypoint box), noMask (no video mask assigned), camera (a base point does not reach the ground)."""
    if not drawn or solo is None or not solo.any():
        return "noPose"
    if solo[0].any() or solo[-1].any() or solo[:, 0].any() or solo[:, -1].any():
        return "cutOff"
    if visible.sum() < VISIBLE_SHARE * solo.sum() or cover_share > COVERED_SHARE:
        return "occluded"
    if video_mask is None:
        return "noMask"
    if not base_ok:
        return "camera"
    return None


# ---------------------------------------------------------------- camera self-check

def line_offset(bright_render, bright_video, curves, reach=6):
    """Median distance (px) of the pitch lines traced in the video to the same lines traced in the render (both region crops);
    curves: [(uv, inside, boundary)] of the standard lines projected into region coordinates. None without a traceable line."""
    from scipy.spatial import cKDTree
    dists = []
    for uv, inside, boundary in curves:
        a = veo_camera.trace(bright_video, uv, inside, reach, boundary)
        b = veo_camera.trace(bright_render, uv, inside, reach, boundary)
        if len(a) >= 8 and len(b) >= 8:
            dists.append(cKDTree(b).query(a)[0])
    return float(np.median(np.concatenate(dists))) if dists else None
