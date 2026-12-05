"""Closest points of line segments, broadcast over leading axes (numpy only: it also runs inside Blender's Python in the template build).

Used by tools/body_volumes.py (contact between players) and tools/body_model.py (body parts of one player). Tests: tests/test_body_volumes.py.
"""
import numpy as np


def segment_distance(p0, p1, q0, q1):
    """Closest points and distance between segments p0-p1 and q0-q1 (broadcast over leading axes): (point on p, point on q, distance)."""
    d1, d2, r = p1 - p0, q1 - q0, p0 - q0
    a = np.einsum("...i,...i->...", d1, d1)
    e = np.einsum("...i,...i->...", d2, d2)
    f = np.einsum("...i,...i->...", d2, r)
    c = np.einsum("...i,...i->...", d1, r)
    b = np.einsum("...i,...i->...", d1, d2)
    denom = a * e - b * b
    safe_a, safe_e = np.maximum(a, 1e-12), np.maximum(e, 1e-12)
    s = np.where(denom > 1e-12, np.clip((b * f - c * e) / np.maximum(denom, 1e-12), 0, 1), 0.0)
    s = np.where(a <= 1e-12, 0.0, s)
    # If q is a point, project it onto p instead of leaving s at zero.
    s = np.where((e <= 1e-12) & (a > 1e-12), np.clip(-c / safe_a, 0, 1), s)
    t = np.where(e <= 1e-12, 0.0, (b * s + f) / safe_e)
    # t outside [0, 1]: clamp it and recompute s for the clamped t
    t_clamped = np.clip(t, 0, 1)
    s = np.where(t != t_clamped, np.where(a <= 1e-12, 0.0, np.clip((b * t_clamped - c) / safe_a, 0, 1)), s)
    t = t_clamped
    cp = p0 + d1 * s[..., None]
    cq = q0 + d2 * t[..., None]
    return cp, cq, np.linalg.norm(cp - cq, axis=-1)


def segment_distance_candidates(p0, p1, q0, q1):
    """Closest pair plus endpoint projections that may share the same minimum distance (parallel segment axes)."""
    cp, cq, distance = segment_distance(p0, p1, q0, q1)
    candidates = [(cp, cq)]
    d1, d2 = p1 - p0, q1 - q0
    a = np.einsum("...i,...i->...", d1, d1)
    e = np.einsum("...i,...i->...", d2, d2)
    for s in (np.zeros_like(a), np.ones_like(a)):
        point = p0 + d1 * s[..., None]
        t = np.clip(np.einsum("...i,...i->...", point - q0, d2) / np.maximum(e, 1e-12), 0, 1)
        candidates.append((point, q0 + d2 * t[..., None]))
    for t in (np.zeros_like(e), np.ones_like(e)):
        point = q0 + d2 * t[..., None]
        s = np.clip(np.einsum("...i,...i->...", point - p0, d1) / np.maximum(a, 1e-12), 0, 1)
        candidates.append((p0 + d1 * s[..., None], point))
    return candidates, distance
