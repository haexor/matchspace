#!/usr/bin/env python3
"""Smoothing that trusts a body reading as much as it deserves (helper module).

A fixed low-pass filter treats a clear reading of a close player like the noisy one of a small, half-hidden player: set strong enough for
the second, it removes the quick shoulder drop of the first. Here every reading gets a quality (size in the image, occlusion, agreement
with its neighbours) and the smoother follows good readings closely and bad ones only loosely:

  1. reject_jumps: a reading that departs from the median of its +-2 neighbours by more than the body part's threshold while the
     neighbours agree with each other is a single-frame misreading; it is replaced by its neighbours' mean.
  2. quality: clip((height_px / FULL_HEIGHT)^2, FLOOR, 1) x (1 - occluded) x agreement.
  3. rts_smooth: Rauch-Tung-Striebel smoother (Kalman forwards, then backwards: no delay) with a constant-acceleration model per
     component; measurement noise sigma0^2 / quality, process noise from how quickly the body part can change its acceleration.
  4. a zero-phase low-pass at POST_CUTOFF: faster than a body part turns back and forth is not movement (jitter, SC-002).

Directions are smoothed as their three components and scaled back to unit length. Values: specs/018-natural-motion/research.md (R3).
Tests: tests/test_motion_smoothing.py.
"""
import math
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from scene_util import segments, unit  # noqa: E402

FULL_HEIGHT = 120.0   # px: from this height in the image a reading counts as fully trustworthy (the close scene's lead player is about 144 px)
FLOOR = 0.05          # smallest quality from size alone
AGREE_FLOOR = 0.2     # smallest agreement factor (a reading far from its neighbours)
NEIGHBOURS = 2        # frames on each side for the median
SWAP_COVER = 0.6      # share of the box covered by another player from which a reading may belong to him (duel): no trust at all


def angle(a, b):
    """Angle (rad) between unit vectors along the last axis."""
    return np.arccos(np.clip((a * b).sum(-1), -1.0, 1.0))


def neighbour_median(x):
    """Per frame the component-wise median of the +-NEIGHBOURS frames around it (without itself), scaled to unit length; (T, 3)."""
    T = len(x)
    out = np.full_like(x, np.nan)
    for t in range(T):
        idx = [s for s in range(t - NEIGHBOURS, t + NEIGHBOURS + 1) if s != t and 0 <= s < T and not np.isnan(x[s, 0])]
        if len(idx) >= 2:
            out[t] = unit(np.median(x[idx], axis=0))
    return out


def agreement(x, threshold):
    """Factor (T,) from 1 (the reading agrees with the median of its neighbours) down to AGREE_FLOOR (it departs by twice the threshold or more)."""
    off = angle(x, neighbour_median(x))
    f = 1.0 - (1.0 - AGREE_FLOOR) * np.clip((off - threshold) / threshold, 0.0, 1.0)
    return np.where(np.isnan(off), 1.0, f)


def reject_jumps(x, threshold):
    """Directions (T, 3) with single-frame jumps replaced: off the neighbours' median by more than threshold (rad) while the neighbours
    lie within half the threshold of it. NaN stays NaN. Returns the new directions and a mask of the replaced frames."""
    x = np.asarray(x, float).copy()
    med = neighbour_median(x)
    off = angle(x, med)
    out, replaced = x.copy(), np.zeros(len(x), bool)
    for t in np.flatnonzero(off > threshold):
        idx = [s for s in range(t - NEIGHBOURS, t + NEIGHBOURS + 1) if s != t and 0 <= s < len(x) and not np.isnan(x[s, 0])]
        if max(angle(x[idx], med[t][None]).max(), 0.0) <= threshold / 2:
            near = [s for s in (t - 1, t + 1) if 0 <= s < len(x) and not np.isnan(x[s, 0])] or idx
            out[t] = unit(x[near].mean(axis=0))
            replaced[t] = True
    return out, replaced


def quality(height_px, occluded, agree):
    """Trust in a reading (T,) between 0 and 1; NaN height (no reading) and a box covered by SWAP_COVER or more (the reading may belong to
    the other player of a duel: no feint may come from a swap) give 0, so the fixed smoothing applies there."""
    cover = np.clip(np.nan_to_num(np.asarray(occluded, float)), 0.0, 1.0)
    size = np.clip((np.asarray(height_px, float) / FULL_HEIGHT) ** 2, FLOOR, 1.0)
    q = size * (1.0 - cover) * np.asarray(agree, float)
    return np.where(np.isnan(np.asarray(height_px, float)) | (cover >= SWAP_COVER), 0.0, q)


def _model(dt, jerk):
    F = np.array([[1, dt, dt * dt / 2], [0, 1, dt], [0, 0, 1.0]])
    Q = jerk ** 2 * np.array([[dt ** 5 / 20, dt ** 4 / 8, dt ** 3 / 6], [dt ** 4 / 8, dt ** 3 / 3, dt ** 2 / 2], [dt ** 3 / 6, dt ** 2 / 2, dt]])
    return F, Q


def rts_smooth(z, q, fps, jerk, sigma0):
    """Zero-lag smoothing of a series z (T,) or (T, D) with per-frame quality q (T,) in [0, 1] (0: no measurement, the model bridges).

    jerk: spectral density of the change of acceleration (units per s^3, per sqrt(Hz)); sigma0: measurement noise at quality 1.
    Frames where z is NaN count as quality 0; the result is NaN only before the first and after the last measurement of a segment."""
    z = np.asarray(z, float)
    flat = z.ndim == 1
    Z = z[:, None] if flat else z
    T, D = Z.shape
    q = np.where(np.isnan(Z).any(axis=1), 0.0, np.asarray(q, float))
    F, Q = _model(1.0 / fps, jerk)
    H = np.array([1.0, 0.0, 0.0])
    out = np.full((T, D), np.nan)
    measured = np.flatnonzero(q > 0)
    if len(measured) == 0:
        return out[:, 0] if flat else out
    a, b = measured[0], measured[-1] + 1
    for d in range(D):
        xs, Ps, xp, Pp = np.zeros((T, 3)), np.zeros((T, 3, 3)), np.zeros((T, 3)), np.zeros((T, 3, 3))
        x = np.array([Z[a, d], 0.0, 0.0])
        P = np.diag([sigma0 ** 2 / q[a], 1.0, 10.0])
        for t in range(a, b):
            if t > a:
                x, P = F @ x, F @ P @ F.T + Q
            xp[t], Pp[t] = x, P
            if q[t] > 0:
                R = sigma0 ** 2 / q[t]
                S = H @ P @ H + R
                K = P @ H / S
                x = x + K * (Z[t, d] - H @ x)
                P = P - np.outer(K, H @ P)
            xs[t], Ps[t] = x, P
        sm = xs[b - 1].copy()
        out[b - 1, d] = sm[0]
        for t in range(b - 2, a - 1, -1):
            C = Ps[t] @ F.T @ np.linalg.inv(Pp[t + 1])
            sm = xs[t] + C @ (sm - xp[t + 1])
            out[t, d] = sm[0]
    return out[:, 0] if flat else out


POST_CUTOFF = 6.0    # Hz: low-pass after the smoother (zero phase): what is faster than a body part turns is not movement


def smooth_direction(x, q, fps, jerk, sigma0, threshold):
    """Unit directions (T, 3) of one bone: jumps rejected, smoothed with quality q (T,) (times the agreement with the neighbours),
    back to unit length; per stretch of frames with values (NaN between stretches stays NaN)."""
    out = np.full_like(np.asarray(x, float), np.nan)
    for s, e in segments(~np.isnan(x[:, 0]), 1):
        seg, _ = reject_jumps(x[s:e], threshold)
        if e - s < 3:
            out[s:e] = seg
            continue
        w = np.asarray(q[s:e], float) * agreement(seg, threshold)
        if not (w > 0).any():
            w = np.full(e - s, FLOOR)
        y = rts_smooth(seg, w, fps, jerk, sigma0)
        if POST_CUTOFF and e - s > 12:
            from scipy.signal import butter, filtfilt
            bb, aa = butter(2, min(0.99, POST_CUTOFF / (fps / 2)))
            y = filtfilt(bb, aa, y, axis=0)
        out[s:e] = unit(y)
    return out


def cap_rate(x, max_step):
    """Directions (T, 3) turned at most max_step (rad) per frame, forwards and backwards averaged (no lag); NaN stays."""
    out = np.asarray(x, float).copy()
    for s, e in segments(~np.isnan(out[:, 0]), 2):
        seq = out[s:e]
        passes = []
        for part in (seq, seq[::-1]):
            y = part.copy()
            for t in range(1, len(y)):
                c = float(np.clip(y[t - 1] @ part[t], -1, 1))
                a = math.acos(c)
                if a > max_step:
                    perp = unit(part[t] - c * y[t - 1])
                    y[t] = math.cos(max_step) * y[t - 1] + math.sin(max_step) * perp
            passes.append(y)
        out[s:e] = unit(passes[0] + passes[1][::-1])
    return out
