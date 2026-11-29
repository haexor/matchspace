"""Colour sampling and texture maths of the video texture (used by tools/veo_looks.py, tools/looks_observe.py, tools/looks_from_photo.py, tools/looks_eval.py).

`sample` reads bilinear colours from an image; `grass` tells which pixels look like the empty pitch; `gradient`, `solve_shift` and `align`
shift a body part per frame onto the mean so far; `view_texture` builds the texture from contiguous frames per view instead of the mean.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from looks_surface import SEGMENTS, TILE, tile_geometry  # noqa: E402

BG_MIN = 14.0            # colour distance to the empty pitch (best of 3 × 3 neighbours) below which a pixel counts as grass
SHADOW_TONE = 0.05       # distance in hue (shares of blue, green, red) below which a darker point counts as grass in shadow
OUTLIER = 45.0           # colour distance to the mean from pass 1 from which a value does not count in the second pass
ENOUGH = 0.5             # weight from which a spot counts as seen
MAX_ALIGN = 2.5          # pixels: how far a body part may be shifted in the process
MIN_ALIGN_TEXELS = 24    # fewer visible spots: no shifting
RIDGE = 0.02             # damping against large shifts (fraction of the trace of the normal equation)


VIEW_OUTLIER = {"torso": 400.0, "head": 110.0}   # colour distance to the ordinary mean from which a value does not count in the view texture. Torso practically off: a white print on a
                                                 # red shirt lies 150 to 300 from the blurred mean, a tighter filter (45, 110) left only the middle of the number (narrow
                                                 # and tall). Head tight: without a filter foreign colours from the duel stain it (team colour in the face).
VIEW_PARTS = ("torso", "head")   # body parts with a view texture; thin parts (arms, legs, feet) stay with the mean: a single frame is often a few pixels off there
VIEW_DEPTH = 3         # this many frames per body part and view may fill gaps of the best frame


def grass(colour, background, uv):
    """Which pixels look like the empty pitch: almost identical (best of 3 × 3 neighbours) or same
    hue, only darker (shadow of a player on the grass). Plus the colour distance to the empty pitch."""
    chroma = colour / (colour.sum(axis=1, keepdims=True) + 1)
    near, tone, light = np.full(len(colour), np.inf), np.full(len(colour), np.inf), np.zeros(len(colour))
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            bg = sample(background, uv + (dx, dy))
            near = np.minimum(near, np.linalg.norm(colour - bg, axis=1))
            d = np.linalg.norm(chroma - bg / (bg.sum(axis=1, keepdims=True) + 1), axis=1)
            better = d < tone
            tone[better], light[better] = d[better], (colour.sum(axis=1) / (bg.sum(axis=1) + 1))[better]
    return (near < BG_MIN) | ((tone < SHADOW_TONE) & (light > 0.25) & (light < 1.15)), near


def sample(image, uv):
    """Bilinear colour (N, 3) at pixels uv (N, 2) of an image (H, W, 3)."""
    h, w = image.shape[:2]
    x, y = np.clip(uv[:, 0] - 0.5, 0, w - 1.001), np.clip(uv[:, 1] - 0.5, 0, h - 1.001)
    x0, y0 = x.astype(int), y.astype(int)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    at = lambda yy, xx: image[yy, xx].astype(np.float32)  # noqa: E731
    return at(y0, x0) * (1 - fx) * (1 - fy) + at(y0, x0 + 1) * fx * (1 - fy) + at(y0 + 1, x0) * (1 - fx) * fy + at(y0 + 1, x0 + 1) * fx * fy


def view_texture(texel, colour, weight, quality, obs, nobs, sectors=4, depth=VIEW_DEPTH, outlier=None):
    """Texture of a player from contiguous frames per view instead of the mean of all frames.
    The averaged image is blurrier than any single one, because the same texel in different frames hits slightly different real spots
    (torso rotation, fabric, pose error); a single frame, by contrast, warps smoothly and stays sharp (digits and lettering can be read).
    Per body part and view (`sectors` equally sized angle ranges around the axis, softly blended) the frame with the best quality
    (near, frontal, many spots) supplies all its texels; if one is missing there, it comes from the next best (up to `depth` frames).
    Input per observation: texel in the tile (N,), colour (N, 3), weight (N,), quality (N,), frame index (N,) from 0 to nobs - 1.
    Returns: colours (TILE², 3) and weight of the seen spots (TILE²; spots without a value have weight 0 and colour 0)."""
    size = TILE * TILE
    wsum = np.bincount(texel, weight, minlength=size)
    ref = np.stack([np.bincount(texel, weight * colour[:, ch], minlength=size) for ch in range(3)], axis=1) / np.maximum(wsum, 1e-9)[:, None]
    part, frac = tile_geometry()
    in_view = np.isin(part, [i for i, sg in enumerate(SEGMENTS) if sg.name in VIEW_PARTS])   # (texel,): view texture instead of mean
    # mean of the remaining parts: without outliers (as before, OUTLIER), the views with a loose filter instead
    limits = VIEW_OUTLIER if outlier is None else {name: outlier for name in VIEW_PARTS}
    limit = np.full(size, OUTLIER)
    for k, sg in enumerate(SEGMENTS):
        if sg.name in VIEW_PARTS:
            limit[part == k] = limits[sg.name]
    keep = np.linalg.norm(colour - ref[texel], axis=1) < limit[texel]
    mean_w = weight * keep
    mean_sum = np.stack([np.bincount(texel, mean_w * colour[:, ch], minlength=size) for ch in range(3)], axis=1)
    seen = np.bincount(texel, mean_w, minlength=size)
    mean = mean_sum / np.maximum(seen, 1e-9)[:, None]
    weight = mean_w
    centre = 0.5 + np.arange(sectors) / sectors
    dist = np.abs((frac[None, :] - centre[:, None] + 0.5) % 1.0 - 0.5)
    blend = np.where(dist < 1.0 / sectors, np.cos(np.pi * dist * sectors / 2) ** 2, 0.0)   # (view, texel); sum over the views = 1
    groups = len(SEGMENTS) * sectors
    score = np.zeros(groups * nobs)
    for k in range(sectors):
        score += np.bincount((part[texel] * sectors + k) * nobs + obs, blend[k, texel] * weight * quality, minlength=groups * nobs)
    score = score.reshape(groups, nobs)
    order = np.argsort(-score, axis=1)[:, :depth]
    field, have = np.zeros((sectors, size, 3)), np.zeros((sectors, size), bool)
    for r in range(order.shape[1]):
        for k in range(sectors):
            g = part[texel] * sectors + k
            take = (obs == order[g, r]) & (score[g, order[g, r]] > 0) & (blend[k, texel] > 0) & (weight > 0) & ~have[k, texel]
            field[k, texel[take]] = colour[take]
            have[k, texel[take]] = True
    mix = blend * have
    total = mix.sum(axis=0)
    out = np.einsum("kt,ktc->tc", mix, field) / np.maximum(total, 1e-9)[:, None]
    return np.where((in_view & (total > 0))[:, None], out, mean), seen


def gradient(image, uv):
    """Colour (N, 3) and its derivative in x and y (N, 3) at the pixels uv."""
    c = sample(image, uv)
    gx = sample(image, uv + (0.5, 0)) - sample(image, uv - (0.5, 0))
    gy = sample(image, uv + (0, 0.5)) - sample(image, uv - (0, 0.5))
    return c, gx, gy


def solve_shift(res, gx, gy, w, ridge):
    """Shift d (2,) in pixels that makes sum w * |res + d_x gx + d_y gy|² small (res = colour - reference); the damping pulls towards 0."""
    a = np.array([[np.sum(w[:, None] * gx * gx), np.sum(w[:, None] * gx * gy)], [np.sum(w[:, None] * gx * gy), np.sum(w[:, None] * gy * gy)]])
    b = -np.array([np.sum(w[:, None] * gx * res), np.sum(w[:, None] * gy * res)])
    lam = ridge * np.trace(a) + 1e-6
    return np.clip(np.linalg.solve(a + lam * np.eye(2), b), -MAX_ALIGN, MAX_ALIGN)


def align(image, uv, seg, weight, ref, ok, passes=2):
    """Shift (N, 2) of the visible spots of a player in a frame so that its image matches the mean so far `ref` (N, 3 per spot):
    first the whole body, then each body part on its own (damped more strongly). `ok`: spots whose reference is reliable; `seg`: body part per spot.
    The keypoints (shifts) are accurate only to about 1 to 2 pixels; the remaining blur in the mean comes from that."""
    shift = np.zeros((len(uv), 2))
    wt = weight * ok
    if ok.sum() < MIN_ALIGN_TEXELS:
        return shift
    body, part = np.zeros(2), np.zeros((len(SEGMENTS), 2))
    for _ in range(passes):
        c, gx, gy = gradient(image, uv + body)
        good = ok & (np.linalg.norm(c - ref, axis=1) < OUTLIER)
        if good.sum() >= MIN_ALIGN_TEXELS:
            body = np.clip(body + solve_shift(c[good] - ref[good], gx[good], gy[good], wt[good], RIDGE), -MAX_ALIGN, MAX_ALIGN)
        c, gx, gy = gradient(image, uv + body + part[seg])
        good = ok & (np.linalg.norm(c - ref, axis=1) < OUTLIER)
        for k in range(len(part)):
            m = good & (seg == k)
            if m.sum() >= MIN_ALIGN_TEXELS:
                part[k] = np.clip(part[k] + solve_shift(c[m] - ref[m], gx[m], gy[m], wt[m], RIDGE * 5), -MAX_ALIGN, MAX_ALIGN)
    return body + part[seg]
