"""Body volumes of a player for contact between players (helper module, 023 research R5).

12 volumes per player and frame from the 20 joints: the head as a sphere and 11 capsules (trunk, upper and lower arms, thighs, shins,
feet). Radii are typical for a body of 1.75 m and scale with the player's stature, which follows from the bone lengths
(pose_limits.bone_lengths). Two players' volumes overlap where the distance between two of their segments is below the sum of the radii.

Joints: (20, 3) or (T, 20, 3) in metres on the pitch (x, y horizontal, z up), names synth_poses.NAMES.
Tests: tests/test_body_volumes.py.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from pose_limits import CHAIN_SHARE, SHARE  # noqa: E402
from synth_poses import I  # noqa: E402

REFERENCE = 1.75   # m: the stature the radii below are given for
# name, start joint, end joint (the same for the head: a sphere), radius at REFERENCE (m)
PARTS = (
    ("head", "head", "head", 0.095),
    ("trunk", "pelvis", "neck", 0.115),
    ("upperArm.l", "lShoulder", "lElbow", 0.045), ("upperArm.r", "rShoulder", "rElbow", 0.045),
    ("foreArm.l", "lElbow", "lWrist", 0.035), ("foreArm.r", "rElbow", "rWrist", 0.035),
    ("thigh.l", "lHip", "lKnee", 0.075), ("thigh.r", "rHip", "rKnee", 0.075),
    ("shin.l", "lKnee", "lAnkle", 0.05), ("shin.r", "rKnee", "rAnkle", 0.05),
    ("foot.l", "lHeel", "lToe", 0.04), ("foot.r", "rHeel", "rToe", 0.04),
)
NAMES = tuple(p[0] for p in PARTS)
_START = np.array([I[p[1]] for p in PARTS])
_END = np.array([I[p[2]] for p in PARTS])
_RADIUS = np.array([p[3] for p in PARTS])


def stature(lengths):
    """Body height (m) of a player from their bone lengths (the inverse of pose_limits.bone_lengths for the thigh)."""
    return lengths["lKnee"] / (SHARE["thigh"] * CHAIN_SHARE)


def radii(lengths):
    """Radius per part (m) for a player."""
    return _RADIUS * stature(lengths) / REFERENCE


def capsules(joints):
    """End points of the parts: (..., 12, 2, 3)."""
    j = np.asarray(joints, float)
    return np.stack([j[..., _START, :], j[..., _END, :]], axis=-2)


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


def overlap(joints_a, radii_a, joints_b, radii_b):
    """Deepest overlap of two players in one frame: (depth m, part of a, part of b, unit horizontal direction a -> b).

    depth <= 0 means no overlap (the distance between the bodies is -depth). The direction comes from the closest points; where they
    coincide horizontally, from pelvis a to pelvis b."""
    ca, cb = capsules(joints_a), capsules(joints_b)
    p0, p1 = ca[:, None, 0], ca[:, None, 1]
    q0, q1 = cb[None, :, 0], cb[None, :, 1]
    cp, cq, dist = segment_distance(p0, p1, q0, q1)
    depth = radii_a[:, None] + radii_b[None, :] - dist
    i, k = np.unravel_index(int(np.argmax(depth)), depth.shape)
    way = (cq[i, k] - cp[i, k])[:2]
    if np.linalg.norm(way) < 1e-6:
        way = (np.asarray(joints_b)[I["pelvis"]] - np.asarray(joints_a)[I["pelvis"]])[:2]
    norm = np.linalg.norm(way)
    way = way / norm if norm > 1e-9 else np.array([1.0, 0.0])
    return float(depth[i, k]), NAMES[i], NAMES[k], way
