"""Minimum distance between players: bodies may touch but not penetrate (helper module for tools/veo_scene.py).

Two bodies in contact (shoulder to shoulder, back to chest, duel) have pelvis centres about 0.3 to 0.5 m apart. Closer is not possible:
a torso is wider, and the pelvis centres would be inside each other. Paths measured from the frames can fall below this in a duel (the
boxes of both players overlap, the measurement confuses them). Here pairs that are too close are pushed apart symmetrically, only as far as the
minimum distance is missing, and the shift is smoothed over time so that nothing jumps. Anyone standing further apart is not touched:
no distance is created, only penetration is prevented.
"""
import numpy as np

MIN_DISTANCE = 0.30      # m: smallest distance between two pelvis centres
SMOOTH_FRAMES = 3.0      # frames (Gaussian) for smoothing the shift
ROUNDS = 6               # several players at once: pushing one can violate a new pair


def keep_apart(xy: np.ndarray, entities, min_distance=MIN_DISTANCE, rounds=ROUNDS, sigma=SMOOTH_FRAMES):
    """xy: paths (frames, figures, 2), NaN = not present; entities: indices of the players. Modifies xy in place.
    Returns: (number of frames with intervention, largest shift in m)."""
    from scipy.ndimage import gaussian_filter1d
    idx = list(entities)
    shift = np.zeros((xy.shape[0], len(idx), 2))
    for _ in range(rounds):
        pos = xy[:, idx] + shift
        moved = False
        for a in range(len(idx)):
            for b in range(a + 1, len(idx)):
                d = pos[:, b] - pos[:, a]
                dist = np.linalg.norm(d, axis=1)
                close = np.flatnonzero(~np.isnan(dist) & (dist < min_distance))
                if not len(close):
                    continue
                # Direction: how the players stand relative to each other; if they coincide the direction is undefined: then along the x axis
                direction = np.where(dist[close, None] > 1e-6, d[close] / np.maximum(dist[close, None], 1e-6), [[1.0, 0.0]])
                push = 0.5 * (min_distance - dist[close])[:, None] * direction
                shift[close, a] -= push
                shift[close, b] += push
                moved = True
        if not moved:
            break
    touched = np.linalg.norm(shift, axis=2) > 1e-9
    if not touched.any():
        return 0, 0.0
    # Smooth the shift, but never below what was needed for the separation
    smooth = gaussian_filter1d(shift, sigma, axis=0, mode="constant")
    result = np.where(np.abs(smooth) >= np.abs(shift), smooth, shift)
    for k, e in enumerate(idx):
        present = ~np.isnan(xy[:, e, 0])
        xy[present, e] += result[present, k]
    return int(touched.any(axis=1).sum()), float(np.linalg.norm(result, axis=2).max())
