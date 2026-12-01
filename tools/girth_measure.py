"""Body girth from person masks (research R9): the pure measuring part of tools/body_girth.py.

In frames where the torso faces the camera (|cos yaw| > FRONT, yaw of the torso's facing direction against the viewing ray) the mask is
measured across the hip-to-shoulder axis at chest and waist and across each thigh at mid-thigh; in side frames (|sin yaw| > SIDE) the
width at the chest is the chest depth. Widths are turned into metres (metres per pixel at the player) and divided by the player's
shoulder-to-hip length from the joints, so every value is a share of the torso. Per player the median of each measure, relative to the
median of all players, averaged over the measures, is the girth factor (1 = average); three classes, as one camera at ~100-140 px player
height does not support finer steps. A split-half check (every other sample) keeps a player whose halves disagree at `average`.
"""
from __future__ import annotations

import numpy as np

FRONT = 0.8          # |cos yaw| above this: a front (or back) frame
SIDE = 0.8           # |sin yaw| above this: a side frame
CONF = 0.5           # keypoint confidence needed
CHEST, WAIST = 0.7, 0.25   # share of the hip-to-shoulder axis, from the hips
STEP = 0.5           # px per step when walking along a scan line
MIN_AXIS_PX = 4.0    # shorter hip-to-shoulder axes are not measured
MIN_FRAMES = 15      # usable frames a player needs for a measured girth
CLASS_STEP = 0.06    # girth factor below 1 - step: slim, above 1 + step: broad
CLASSES = ("slim", "average", "broad")
MEASURES = ("chest", "waist", "thigh", "depth")
SHOULDERS, HIPS, KNEES = (5, 6), (11, 12), (13, 14)   # COCO keypoints
AI_ROWS = {"chest": 0.28, "waist": 0.42, "thigh": 0.58}   # image-AI views: share of the figure's height from the top


def yaw_cos(shoulders, eye) -> float:
    """|cos yaw|: 1 when chest or back face the camera, 0 side-on. shoulders: (2, 3) left and right shoulder in world metres (or relative
    to the player, the viewing ray is taken from `eye` to their middle); eye: camera position. NaN for degenerate input."""
    shoulders, eye = np.asarray(shoulders, float), np.asarray(eye, float)
    s = shoulders[1, :2] - shoulders[0, :2]
    ray = shoulders.mean(axis=0)[:2] - eye[:2]
    ns, nr = float(np.hypot(*s)), float(np.hypot(*ray))
    if ns < 1e-6 or nr < 1e-6 or not np.isfinite(ns * nr):
        return float("nan")
    # the facing direction is perpendicular to the shoulder line: |cos(facing, ray)| = |sin(shoulder line, ray)|
    return abs(float(s[0] * ray[1] - s[1] * ray[0])) / (ns * nr)


def run_width(mask, point, direction) -> float:
    """Width in px of the mask's run through `point` along `direction` (both ways); 0 when the point lies outside the mask."""
    h, w = mask.shape
    d = np.asarray(direction, float)
    n = float(np.hypot(*d))
    if n < 1e-9:
        return 0.0
    d, p = d / n, np.asarray(point, float)

    def inside(q):
        u, v = int(round(q[0])), int(round(q[1]))
        return 0 <= u < w and 0 <= v < h and bool(mask[v, u])

    if not inside(p):
        return 0.0
    total = 1.0
    for sign in (1.0, -1.0):
        t = 0.0
        while inside(p + sign * (t + STEP) * d) and t < w + h:
            t += STEP
        total += t
    return total


def _ok(kp, idx):
    return all(kp[i, 2] >= CONF for i in idx)


def mask_widths(mask, kp, side=False) -> dict:
    """Widths in px of one person mask: chest, waist and thigh (front frame) or depth (side frame). kp: (17, 3) u, v, confidence in the
    mask's coordinates. Empty when the torso keypoints are missing or the axis is too short."""
    kp = np.asarray(kp, float)
    if not _ok(kp, SHOULDERS + HIPS):
        return {}
    hip = kp[list(HIPS), :2].mean(axis=0)
    axis = kp[list(SHOULDERS), :2].mean(axis=0) - hip
    if np.hypot(*axis) < MIN_AXIS_PX:
        return {}
    across = np.array([-axis[1], axis[0]])
    if side:
        out = {"depth": run_width(mask, hip + CHEST * axis, across)}
    else:
        out = {"chest": run_width(mask, hip + CHEST * axis, across), "waist": run_width(mask, hip + WAIST * axis, across)}
        thighs = []
        for h_i, k_i in zip(HIPS, KNEES):
            if kp[k_i, 2] < CONF:
                continue
            a, b = kp[h_i, :2], kp[k_i, :2]
            d = b - a
            if np.hypot(*d) >= MIN_AXIS_PX / 2:
                w = run_width(mask, (a + b) / 2, [-d[1], d[0]])
                if w > 0:
                    thighs.append(w)
        if thighs:
            out["thigh"] = float(np.mean(thighs))
    return {k: float(v) for k, v in out.items() if v > 0}


def ai_widths(mask, side=False) -> dict:
    """Widths of an image-AI view (one person, upright, whole body): the run through the figure's middle at fixed shares of its height,
    each divided by the figure's height (so values compare between AI views only, never with the video's)."""
    rows = np.flatnonzero(mask.any(axis=1))
    if len(rows) < 10:
        return {}
    top, height = rows[0], rows[-1] - rows[0] + 1
    middle = float(np.flatnonzero(mask.any(axis=0)).mean())
    names = ("chest",) if side else tuple(AI_ROWS)
    out = {}
    for name in names:
        v = top + AI_ROWS[name] * height
        cols = np.flatnonzero(mask[int(round(v))])
        if not len(cols):
            continue
        centre = cols[np.argmin(np.abs(cols - middle))]
        w = run_width(mask, (centre, v), (1.0, 0.0))
        if w > 0:
            out["depth" if side else name] = w / height
    return out


def _medians(samples) -> dict:
    vals: dict[str, list] = {}
    for _, values in samples:
        for k, v in values.items():
            vals.setdefault(k, []).append(v)
    return {k: float(np.median(v)) for k, v in vals.items()}


def relative(medians: dict) -> dict:
    """{player: girth factor}: per measure the player's median over the median of all players, averaged over the player's measures."""
    ref = {}
    for m in MEASURES:
        have = [v[m] for v in medians.values() if m in v]
        if have:
            ref[m] = float(np.median(have))
    out = {}
    for p, meds in medians.items():
        ratios = [v / ref[m] for m, v in meds.items() if ref.get(m, 0) > 0]
        out[p] = float(np.mean(ratios)) if ratios else float("nan")
    return out


def girth_class(factor) -> str:
    if not np.isfinite(factor):
        return "average"
    return "slim" if factor < 1 - CLASS_STEP else "broad" if factor > 1 + CLASS_STEP else "average"


def decide(samples: dict, kinds: dict | None = None) -> dict:
    """{player: {girth, girthClass, frames: {front, side}, origin, reason}} from {player: [(frame, {measure: share of the torso})]}.
    kinds: {player: [(frame, 'front' | 'side')]} for the frame counts (default: counted from the measures). Players with fewer than
    MIN_FRAMES samples are left out of the reference and stay `average` (reason fewFrames); halves that disagree keep `average`
    (reason halvesDisagree)."""
    enough = {p: s for p, s in samples.items() if len(s) >= MIN_FRAMES}
    full = relative({p: _medians(s) for p, s in enough.items()})
    ordered = {p: sorted(s, key=lambda x: x[0]) for p, s in enough.items()}     # halves: every other sample (frames may all be even)
    even = relative({p: _medians(s[0::2]) for p, s in ordered.items()})
    odd = relative({p: _medians(s[1::2]) for p, s in ordered.items()})
    out = {}
    for p, s in samples.items():
        front = sum(1 for _, v in s if "depth" not in v)
        frames = {"front": front, "side": len(s) - front}
        if kinds and p in kinds:
            frames = {k: sum(1 for _, kind in kinds[p] if kind == k) for k in ("front", "side")}
        if p not in enough:
            out[p] = {"girth": None, "girthClass": "average", "frames": frames, "origin": "default", "reason": "fewFrames"}
            continue
        factor = full[p]
        if girth_class(even.get(p, np.nan)) != girth_class(odd.get(p, np.nan)):
            out[p] = {"girth": round(factor, 3), "girthClass": "average", "frames": frames, "origin": "default", "reason": "halvesDisagree"}
            continue
        out[p] = {"girth": round(factor, 3), "girthClass": girth_class(factor), "frames": frames, "origin": "measured", "reason": None}
    return out


def decide_ai(widths: dict) -> dict:
    """{player: {girth, girthClass, origin: image-ai}} from {player: {measure: share of the figure's height}} of the image-AI views."""
    factors = relative(widths)
    return {p: {"girth": round(f, 3) if np.isfinite(f) else None, "girthClass": girth_class(f), "origin": "image-ai", "reason": None}
            for p, f in factors.items()}
