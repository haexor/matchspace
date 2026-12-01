"""Number print of a team from its rectified, aligned backs (tools/team_text.py --number; 019 US2, research R10).

Every player of a team wears the number at the same place, so over many backs the pixels that differ from the fabric pile up in one
band: its vertical centre and height, and the colour of those pixels, are the team's print. Different digits blur in the mean, so each
back is compared with its own fabric colour and the masks are averaged, not the images. Centre and height are written as shares of the
kit sheet's back box (the units `looks.js kitFor` uses): the box holds the shirt from the top of the shoulders (BACK_T[0]) to the hem
(BACK_T[1]) on 2–94 % of its height (`garments.js garmentUv`). Tests: tests/test_team_text_number.py.
"""
from __future__ import annotations

import cv2
import numpy as np

import fidelity_measure as fm

T_RANGE = (-0.12, 1.0)   # rows of the rectified back for the number: from above the shoulder line to below the hips, in torso lengths
S_RANGE = (-0.85, 0.85)  # columns, in half shoulder widths (as tools/team_text.py)
BACK_T = (-0.08, 1.05)   # top of the shoulders and shirt hem in torso lengths below the shoulder line (approximate)
SEARCH_S = 0.45          # half width of the band searched for the print
SEARCH_T = (0.05, 0.95)  # rows searched: below the collar, above the hem
PRINT_DE = 15.0          # ΔE00 from the back's own fabric colour above which a pixel is print
ROW_SHARE = 0.04         # mean share of print pixels a row of the band needs at least (a narrow "1" covers little of the band) …
ROW_BACKGROUND = 2.0     # … and this multiple of the median row (folds, shadows: the print fills less than half of the searched rows)
MIN_HEIGHT = 0.08        # smallest print height in torso lengths
GAP_ROWS = 2             # rows below the threshold that may interrupt one print (thin strokes)
MIN_BACKS = 5


def _axes(shape, t_range=T_RANGE, s_range=S_RANGE):
    h, w = shape[:2]
    t = t_range[0] + (np.arange(h) + 0.5) / h * (t_range[1] - t_range[0])
    s = s_range[0] + (np.arange(w) + 0.5) / w * (s_range[1] - s_range[0])
    return t, s


def to_box(t) -> float:
    """Torso lengths below the shoulder line -> share of the sheet's back box."""
    return 0.02 + 0.94 * (t - BACK_T[0]) / (BACK_T[1] - BACK_T[0])


def _runs(rows):
    """[(start, end)] of the True runs in rows, bridging up to GAP_ROWS False rows."""
    out, start, gap = [], None, 0
    for i, on in enumerate(rows):
        if on:
            start, gap = (i if start is None else start), 0
        elif start is not None:
            gap += 1
            if gap > GAP_ROWS:
                out.append((start, i - gap))
                start, gap = None, 0
    if start is not None:
        out.append((start, len(rows) - 1 - gap))
    return out


def measure(backs, t_range=T_RANGE) -> dict | None:
    """{colour, centre, height, frames, source} from aligned rectified backs (BGR, same size), or None when no print stands out."""
    if len(backs) < MIN_BACKS:
        return None
    t, s = _axes(backs[0].shape, t_range)
    band = (np.abs(s)[None, :] < SEARCH_S) & ((t >= SEARCH_T[0]) & (t <= SEARCH_T[1]))[:, None]
    masks = []
    for b in backs:
        lab = cv2.cvtColor(np.asarray(b, np.float32) / 255.0, cv2.COLOR_BGR2Lab)
        fabric = np.median(lab[band], axis=0)
        masks.append((fm.ciede2000(lab, fabric) > PRINT_DE) & band)
    share = np.mean(masks, axis=0)
    width = band.sum(axis=1)
    profile = np.where(width > 0, share.sum(axis=1) / np.maximum(width, 1), 0)
    searched = (t >= SEARCH_T[0]) & (t <= SEARCH_T[1])
    rows = profile >= max(ROW_SHARE, ROW_BACKGROUND * float(np.median(profile[searched])))
    runs = [(a, b) for a, b in _runs(rows) if t[b] - t[a] + (t[1] - t[0]) >= MIN_HEIGHT]
    if not runs:
        return None
    a, b = max(runs, key=lambda r: share[r[0]:r[1] + 1].sum())
    step = t[1] - t[0]
    top, bottom = t[a] - step / 2, t[b] + step / 2
    inside = np.zeros(band.shape, bool)
    inside[a:b + 1] = True
    pixels = np.concatenate([img[m & inside] for img, m in zip(backs, masks)])
    if not len(pixels):
        return None
    bgr = np.median(pixels, axis=0)
    return {"colour": "#{:02x}{:02x}{:02x}".format(*(int(round(float(v))) for v in bgr[::-1])),
            "centre": round(float(to_box((top + bottom) / 2)), 4),
            "height": round(float(0.94 * (bottom - top) / (BACK_T[1] - BACK_T[0])), 4),
            "frames": len(backs), "source": "video"}
