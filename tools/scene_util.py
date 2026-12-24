"""Pure array helpers of the scene computation (tools/veo_scene.py): median, segments, holding gaps, converting the frame rate.

Also the leaf helpers that the pose and track modules share (unit vectors, box overlap). Imports nothing but numpy, so any
tool can use it without a cycle. No file, video or network access. Tests: tests/test_scene_util.py.
"""
import numpy as np


def running_median(values, window):
    half = window // 2
    with np.errstate(all="ignore"):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            return np.array([np.nanmedian(values[max(0, i - half):i + half + 1]) for i in range(len(values))])


def unit(v):
    """Vectors scaled to length 1 along the last axis (a vector shorter than 1e-9 is scaled by 1e-9 instead, so zero stays zero)."""
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def box_iou(a, b):
    """Intersection over union of two boxes (x1, y1, x2, y2); 0 if they have no area."""
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def convolve_same(x, kernel):
    """np.convolve(x, kernel, "same") that keeps the length of x also when x is shorter than the kernel (numpy then returns the kernel's length)."""
    start = (len(kernel) - 1) // 2
    return np.convolve(x, kernel, "full")[start:start + len(x)]


def segments(mask, minimum):
    """Contiguous segments (start, end exclusive) in which mask is true and which are at least minimum long."""
    start = None
    for i, ok in enumerate(list(mask) + [False]):
        if ok and start is None:
            start = i
        elif not ok and start is not None:
            if i - start >= minimum:
                yield start, i
            start = None


def hold(values, limit):
    """Fills gaps (NaN) along time with the nearest valid frame, at most limit frames away."""
    out = values.copy()
    good = np.flatnonzero(~np.isnan(values.reshape(len(values), -1)[:, 0]))
    if not len(good):
        return out
    for i in np.flatnonzero(np.isnan(values.reshape(len(values), -1)[:, 0])):
        j = good[np.argmin(np.abs(good - i))]
        if abs(j - i) <= limit:
            out[i] = values[j]
    return out


def resample(values, n_out, ratio):
    """Linear conversion of a frame sequence (n, ...) to n_out frames; frame i of the output lies at i * ratio. NaN stays NaN."""
    src = np.arange(n_out) * ratio
    a = np.minimum(src.astype(int), len(values) - 1)
    b = np.minimum(a + 1, len(values) - 1)
    w = (src - a).reshape(-1, *([1] * (values.ndim - 1)))
    return values[a] + (values[b] - values[a]) * w


def resample_keypoints(kp, lens, n_out, ratio):
    """Convert keypoints (n, 17, 3) and lens (n,) to n_out frames; frame i of the output lies at i * ratio.

    Between two detected frames of the same lens the values are averaged, otherwise the nearer one is taken."""
    src = np.arange(n_out) * ratio
    a = np.minimum(src.astype(int), len(kp) - 1)
    b = np.minimum(a + 1, len(kp) - 1)
    w = src - a
    ok_a, ok_b = ~np.isnan(kp[a, 0, 0]) & ~np.isnan(lens[a]), ~np.isnan(kp[b, 0, 0]) & ~np.isnan(lens[b])
    near = np.where((w < 0.5) | ~ok_b, a, b)
    out, lens_out = kp[near].copy(), lens[near].copy()
    both = ok_a & ok_b & (lens[a] == lens[b])
    mixed = kp[a] * (1 - w)[:, None, None] + kp[b] * w[:, None, None]
    mixed[:, :, 2] = np.minimum(kp[a, :, 2], kp[b, :, 2])
    out[both] = mixed[both]
    none = ~(ok_a | ok_b) | np.isnan(out[:, 0, 0])
    out[none], lens_out[none] = np.nan, np.nan
    return out, lens_out


def runs(mask):
    """Contiguous True sections as [(from, to)] (inclusive)."""
    return [(a, b - 1) for a, b in segments(mask, 1)]
