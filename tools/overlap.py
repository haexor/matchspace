"""Overlap of two players in the frame: keypoints there are unsure (helper module).

When two players stand on top of each other in the frame (duel, foul), the keypoint estimator mixes points of both bodies; the skeletons get tangled. Where the box
of one player is strongly covered by the box of another, his keypoints therefore count for less: the natural motion as a template then carries
more, instead of a wrongly assigned point pulling a leg straight through the other player.
"""
import numpy as np

START = 0.25      # overlap (share of the smaller box) from which the weight drops
SLOPE = 1.6       # weight loss per share above START
FLOOR = 0.15      # smallest factor: with no keypoints at all only the template would remain


def covered_share(a: np.ndarray, b: np.ndarray) -> float:
    """Share of the intersection area in the smaller box; a, b: x1, y1, x2, y2."""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    small = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return float(w * h / small) if small > 0 else 0.0


def weight_factor(obs: dict, key) -> np.ndarray:
    """Factor (n,) per frame for the keypoints of key: 1 without overlap, down to FLOOR at full overlap. obs: player -> (n, 9) with lens in column 0,
    box in 1 to 4 (NaN without detection)."""
    mine = obs[key]
    factor = np.ones(len(mine))
    for fi in np.flatnonzero(~np.isnan(mine[:, 0])):
        worst = 0.0
        for other, rows in obs.items():
            if other == key or np.isnan(rows[fi, 0]) or rows[fi, 0] != mine[fi, 0]:
                continue
            worst = max(worst, covered_share(mine[fi, 1:5], rows[fi, 1:5]))
        factor[fi] = float(np.clip(1.0 - SLOPE * max(worst - START, 0.0), FLOOR, 1.0))
    return factor
