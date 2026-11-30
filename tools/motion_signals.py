#!/usr/bin/env python3
"""Body-part series of a motion and how much of a measured motion a shown one keeps (helper module).

The liveliness measurement (tools/motion_report.py) compares, per player, the motion the body model read (raw, before any smoothing
or limit) with the motion the viewer plays. Both are turned into the same angle series in the body's own heading frame:

  trunkLean     pelvis -> neck against the vertical, sideways (deg)
  trunkPitch    the same, forwards (deg); depth is inferred from one camera, so this part is reported but not in the scene mean
  trunkTwist    shoulder line against hip line about the vertical (deg)
  pelvisTilt    hip line against the horizontal (deg)
  shoulderTilt  shoulder line against the horizontal (deg)
  sideShift     pelvis across the heading relative to the middle of the ankles (cm): the weight over one foot

Movement of the human body lies in the band BAND (Hz); what is faster is jitter. `kept` is the least-squares gain of the shown series
onto the raw one in the band (1: the figure makes all of the measured movement, 0.5: half of it), `correlation` whether it makes it at
the same time, `jitter` the RMS of the shown series above the band. `keptQuick` is the gain in the quick part QUICK alone: slow lean and
turning dominate the whole band and survive any smoothing, the feints live above 2 Hz. Deterministic. Tests: tests/test_motion_signals.py.
"""
import math
from pathlib import Path
import sys

import numpy as np
from scipy.signal import butter, filtfilt

sys.path.insert(0, str(Path(__file__).parent))
from scene_util import segments, unit  # noqa: E402
from synth_poses import I  # noqa: E402

BAND = (0.5, 6.0)          # Hz: human body movement (trunk, pelvis, shoulders turn back and forth at most about 6 times per second)
QUICK = (2.0, 6.0)         # Hz: the quick part of it (feints, a dropped shoulder within 0.2 s); slow movement dominates BAND
MIN_SEGMENT = 25           # frames: shorter stretches are not filtered (the band filter needs about a second)
MAX_GAP = 3                # frames: shorter gaps in a reading are bridged in a straight line before filtering
PARTS = ("trunkLean", "trunkPitch", "trunkTwist", "pelvisTilt", "shoulderTilt", "sideShift")
UNITS = {p: "cm" if p == "sideShift" else "deg" for p in PARTS}
SCENE_PARTS = ("trunkLean", "trunkTwist", "pelvisTilt", "shoulderTilt")   # the mean of SC-001: trunk, pelvis, shoulders
DEG = 180 / math.pi
Z = np.array([0.0, 0.0, 1.0])


def pelvis_offset(joints):
    """Pelvis relative to the middle of the ankles (T, 3) from joint positions (T, 20, 3)."""
    return joints[:, I["pelvis"]] - (joints[:, I["lAnkle"]] + joints[:, I["rAnkle"]]) / 2


def series(d, offset):
    """Body-part series {part: (T,)} from bone directions (T, 20, 3) and pelvis offsets (T, 3); NaN where d is NaN."""
    with np.errstate(invalid="ignore"):
        hips = d[:, I["lHip"]] - d[:, I["rHip"]]
        left = unit(hips * [1, 1, 0])
        fwd = np.cross(left, Z)
        up = unit(d[:, I["neck"]])
        shoulders = unit(d[:, I["lShoulder"]] - d[:, I["rShoulder"]])
        hip_line = unit(hips)
        yaw = lambda v: np.arctan2(v[:, 1], v[:, 0])   # noqa: E731
        twist = np.angle(np.exp(1j * (yaw(shoulders) - yaw(hip_line))))
        out = {
            "trunkLean": np.arcsin(np.clip((up * left).sum(-1), -1, 1)) * DEG,
            "trunkPitch": np.arcsin(np.clip((up * fwd).sum(-1), -1, 1)) * DEG,
            "trunkTwist": twist * DEG,
            "pelvisTilt": np.arcsin(np.clip(hip_line[:, 2], -1, 1)) * DEG,
            "shoulderTilt": np.arcsin(np.clip(shoulders[:, 2], -1, 1)) * DEG,
            "sideShift": (offset * left).sum(-1) * 100,
        }
    gone = np.isnan(d[:, I["neck"], 0]) | np.isnan(d[:, I["lHip"], 0])
    for v in out.values():
        v[gone] = np.nan
    return out


def bridge(x, max_gap=MAX_GAP):
    """Gaps of at most max_gap frames between two values filled in a straight line; longer gaps and the ends stay NaN."""
    x = np.asarray(x, float).copy()
    ok = ~np.isnan(x)
    idx = np.flatnonzero(ok)
    if len(idx) < 2:
        return x
    for a, b in zip(idx[:-1], idx[1:]):
        if 1 < b - a <= max_gap + 1:
            x[a + 1:b] = np.interp(np.arange(a + 1, b), [a, b], [x[a], x[b]])
    return x


def _filtered(x, mask, fps, kind, band=None):
    out = np.full(len(x), np.nan)
    lo, hi = band or BAND
    b, a = butter(2, [lo / (fps / 2), min(hi / (fps / 2), 0.99)], "band") if kind == "band" else butter(2, min(hi / (fps / 2), 0.99), "high")
    for s, e in segments(mask, MIN_SEGMENT):
        out[s:e] = filtfilt(b, a, x[s:e])
    return out


def in_band(x, fps, mask=None, band=None):
    """Band-passed series (BAND or the given band), NaN outside segments of at least MIN_SEGMENT frames (where mask and x are valid)."""
    x = np.asarray(x, float)
    mask = ~np.isnan(x) if mask is None else mask & ~np.isnan(x)
    return _filtered(x, mask, fps, "band", band)


def above_band(x, fps):
    """High-passed series above BAND (jitter), NaN outside segments of at least MIN_SEGMENT frames."""
    x = np.asarray(x, float)
    return _filtered(x, ~np.isnan(x), fps, "high")


def jitter(shown, fps):
    """RMS of the shown series above the band; None without a long enough stretch."""
    h = above_band(shown, fps)
    ok = ~np.isnan(h)
    return float(np.sqrt(np.mean(h[ok] ** 2))) if ok.any() else None


def compare(raw, shown, fps):
    """kept, correlation and jitter of a shown series against a raw one (both (T,), NaN = no value).

    kept and correlation are None when the two overlap for less than MIN_SEGMENT frames or the raw series does not move in the band."""
    raw = bridge(raw)
    both = ~np.isnan(raw) & ~np.isnan(shown)

    def gain(band):
        r, s = in_band(raw, fps, both, band), in_band(shown, fps, both, band)
        ok = ~np.isnan(r) & ~np.isnan(s)
        energy = float((r[ok] ** 2).sum()) if ok.any() else 0.0
        if ok.sum() < MIN_SEGMENT or energy <= 1e-9:
            return None, None, int(ok.sum())
        cross = float((s[ok] * r[ok]).sum())
        return cross / energy, cross / math.sqrt(energy * max(float((s[ok] ** 2).sum()), 1e-12)), int(ok.sum())

    kept, correlation, frames = gain(BAND)
    quick, _, _ = gain(QUICK)
    return {"kept": kept, "keptQuick": quick, "correlation": correlation, "jitter": jitter(shown, fps), "frames": frames}


def speed(x, fps, span=5):
    """Change of the band-passed series over `span` frames (centred), absolute; NaN where not defined. span 5 at 25 fps = 0.2 s."""
    b = in_band(bridge(x), fps)
    out = np.full(len(b), np.nan)
    h = span // 2
    out[h:len(b) - (span - h)] = np.abs(b[span:] - b[:-span]) if len(b) > span else np.nan
    return out
