"""Joint angles of the 20-joint skeleton (feature 027, research R3, contract specs/027-natural-body/contracts/joint-ranges.md).

`angles(joints)` reads, from joint positions (..., 20, 3) with x forward, y left, z up, one angle in degrees per joint, direction and side.
Keys are "joint.direction.side" ("ankle.dorsiflexion.l") or "joint.direction" for spine and neck. Every direction is the positive part of
its signed angle: a knee bent 30° gives knee.flexion 30 and knee.extension 0. An angle that is undefined in a frame is NaN there:

- the hip's turn needs the knee bent at least BENT degrees;
- the foot's turn is read at every knee bend (feature 028, research R1): against the hips' forward plane while the knee is nearly
  straight (up to PLANE_FROM), against the knee's bending plane from PLANE_FULL, blended between; it needs the foot across the shank
  (FOOT_ACROSS), not folded along it;
- the knee's overstretch is the shank in front of the thigh in the hips' forward plane (028 R2), its flexion the whole bend otherwise;
- the shoulder's turn needs the elbow bent at least BENT degrees;
- the shoulder's sagittal, frontal and horizontal angles each need the arm to lie near their plane (ARM_PLANE);
- missing joints (NaN) give NaN.

Frames (as tools/pose_limits.limit_directions):
- trunk: up = pelvis -> neck; left = the hip line square to up; forward = left x up. The pelvis's own tilt is not observable on these joints,
  so the hip is measured against the trunk line, which includes the lower back (R3);
- chest: left = the shoulder line square to the trunk's up; forward = left x up.

The same formulas exist in web/app/lib/scene/joint-angles.ts; both read tests/fixtures/joint-angles.json within 0.1°.
Tests: tests/test_joint_angles.py.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from synth_poses import I  # noqa: E402

BENT = 20.0         # degrees: below this a bending plane is too uncertain for a turn
ARM_PLANE = 0.7     # |component| of the upper arm out of a plane above which that plane's angle is not read
FOOT_ACROSS = 0.5   # the foot's part square to the shank below which its turn is not read (a foot folded along the shin)
PLANE_FROM = 10.0   # degrees of knee bend up to which the foot's turn is read against the hips' forward plane (028 R1) ...
PLANE_FULL = 30.0   # ... and from which against the knee's own bending plane, blended between
DEG = 180 / np.pi


def _dot(a, b):
    return (a * b).sum(axis=-1)


def _unit(v):
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    with np.errstate(invalid="ignore", divide="ignore"):
        return v / n


def _flat(v, axis):
    """v without its part along the unit vector axis."""
    return v - _dot(v, axis)[..., None] * axis


def _angle(a, b):
    return np.arccos(np.clip(_dot(_unit(a), _unit(b)), -1, 1)) * DEG


def _signed(a, b, axis):
    """Signed angle (degrees) from a to b about axis."""
    return np.arctan2(_dot(np.cross(a, b), axis), _dot(a, b)) * DEG


def _pos(x):
    return np.where(np.isnan(x), np.nan, np.maximum(x, 0.0))


def _rotate_rest(rest, to, v):
    """Turn v by the shortest rotation taking the unit vector rest onto the unit vector to (both (..., 3))."""
    axis = np.cross(rest, to)
    s = np.linalg.norm(axis, axis=-1, keepdims=True)
    c = _dot(rest, to)[..., None]
    with np.errstate(invalid="ignore", divide="ignore"):
        k = np.where(s > 1e-9, axis / s, 0.0)
    return v * c + np.cross(k, v) * s + k * _dot(k, v)[..., None] * (1 - c)


def frames(j):
    """Trunk frame (up, left, forward) and chest frame (left, forward) of joints (..., 20, 3)."""
    up = _unit(j[..., I["neck"], :] - j[..., I["pelvis"], :])
    left = _unit(_flat(j[..., I["lHip"], :] - j[..., I["rHip"], :], up))
    fwd = np.cross(left, up)
    c_left = _unit(_flat(j[..., I["lShoulder"], :] - j[..., I["rShoulder"], :], up))
    c_fwd = np.cross(c_left, up)
    return up, left, fwd, c_left, c_fwd


def _leg(j, side, up, left, fwd, out):
    sign = 1.0 if side == "l" else -1.0
    away = sign * left
    hip, knee, ankle = (j[..., I[side + n], :] for n in ("Hip", "Knee", "Ankle"))
    heel, toe = j[..., I[side + "Heel"], :], j[..., I[side + "Toe"], :]
    t = _unit(knee - hip)
    sk = _unit(ankle - knee)
    swing = np.arctan2(_dot(t, fwd), -_dot(t, up)) * DEG
    spread = np.arcsin(np.clip(_dot(t, away), -1, 1)) * DEG
    out[f"hip.flexion.{side}"] = _pos(swing)
    out[f"hip.extension.{side}"] = _pos(-swing)
    out[f"hip.abduction.{side}"] = _pos(spread)
    out[f"hip.adduction.{side}"] = _pos(-spread)
    # the knee's bending plane: twist 0 when the shank folds straight back (tools/pose_limits.limit_leg)
    a = _unit(_flat(left, t))
    n = np.cross(a, t)
    perp = _flat(sk, t)
    twist = np.arctan2(_dot(perp, a), _dot(perp, n)) * DEG
    bend = _angle(t, sk)
    forward = np.abs(twist) > 90
    # overstretch: the shank in front of the thigh in the hips' forward plane, turned with the thigh (a: the hips' left square to it;
    # 028 R2); a sideways part of a nearly straight knee is not it
    sag = np.arctan2(_dot(np.cross(t, sk), a), _dot(t, sk)) * DEG
    over = sag < 0
    out[f"knee.flexion.{side}"] = np.where(np.isnan(bend), np.nan, np.where(over, 0.0, bend))
    out[f"knee.extension.{side}"] = np.where(np.isnan(bend), np.nan, np.where(over, -sag, 0.0))
    bent = (bend >= BENT) & ~forward
    rot = np.where(bent, sign * twist, np.nan)         # + internal: the shank swings outward when the thigh turns in
    out[f"hip.internalRotation.{side}"] = _pos(rot)
    out[f"hip.externalRotation.{side}"] = _pos(-rot)
    # ankle: shank up (ankle -> knee) against the foot (heel -> toe)
    s = _unit(knee - ankle)
    f = _unit(toe - heel)
    dorsi = 90.0 - _angle(f, s)
    out[f"ankle.dorsiflexion.{side}"] = _pos(dorsi)
    out[f"ankle.plantarflexion.{side}"] = _pos(-dorsi)
    m = _unit(np.cross(f, ankle - heel))               # normal of the plane heel-ankle-toe (points right for an upright foot)
    inv = sign * np.arcsin(np.clip(_dot(s, m), -1, 1)) * DEG
    out[f"ankle.inversion.{side}"] = _pos(inv)
    out[f"ankle.eversion.{side}"] = _pos(-inv)
    # the foot's turn against the leg's front (028 R1): the knee's bending plane (the shin's front, square to the shank) from PLANE_FULL
    # degrees of knee bend, the hips' forward plane up to PLANE_FROM, blended between; an overstretched knee has no plane of its own
    w = np.where(over, 0.0, np.clip((np.nan_to_num(bend) - PLANE_FROM) / (PLANE_FULL - PLANE_FROM), 0, 1))[..., None]
    knee_front = np.nan_to_num(_unit(t - _dot(t, sk)[..., None] * sk))   # undefined for a straight knee, where w is 0
    hips_front = _unit(np.cross(_flat(left, s), s))    # the hips' forward turned with the leg's swing (a raised leg's front points up)
    blended_front = _unit((1 - w) * hips_front + w * knee_front)
    front = np.where(w >= 1.0, knee_front, blended_front)
    lateral = np.cross(s, front)                        # points to the body's left for a knee bending normally
    fp = _flat(f, s)
    across = np.linalg.norm(fp, axis=-1) >= FOOT_ACROSS
    turn = np.where(across, sign * np.arctan2(_dot(fp, lateral), _dot(fp, front)) * DEG, np.nan)
    out[f"ankle.footTurnOut.{side}"] = _pos(turn)
    out[f"ankle.footTurnIn.{side}"] = _pos(-turn)


def _arm(j, side, up, c_left, c_fwd, out):
    sign = 1.0 if side == "l" else -1.0
    away = sign * c_left
    shoulder, elbow, wrist = (j[..., I[side + n], :] for n in ("Shoulder", "Elbow", "Wrist"))
    u = _unit(elbow - shoulder)
    w = _unit(wrist - elbow)
    side_part, fwd_part, up_part = _dot(u, away), _dot(u, c_fwd), _dot(u, up)
    sag = np.arctan2(fwd_part, -up_part) * DEG                       # 0 hanging, 90 forward, 180 overhead
    sag = np.where(sag < -120, sag + 360, sag)                      # overhead and slightly back is still flexion
    in_plane = np.abs(side_part) < ARM_PLANE
    out[f"shoulder.flexion.{side}"] = np.where(in_plane, _pos(sag), np.nan)
    out[f"shoulder.extension.{side}"] = np.where(in_plane, _pos(-sag), np.nan)
    front = np.arctan2(side_part, -up_part) * DEG
    front = np.where(front < -120, front + 360, front)
    out[f"shoulder.abduction.{side}"] = np.where(np.abs(fwd_part) < ARM_PLANE, _pos(front), np.nan)
    raised = np.arccos(np.clip(-up_part, -1, 1)) * DEG >= 45
    horizontal = np.arctan2(fwd_part, side_part) * DEG              # 0 out to the side, 90 forward, beyond: across the chest
    out[f"shoulder.horizontalAdduction.{side}"] = np.where(raised & (np.abs(up_part) < ARM_PLANE), _pos(horizontal), np.nan)
    bend = _angle(u, w)
    out[f"elbow.flexion.{side}"] = bend
    # the upper arm's turn: the forearm against where it points at rest (arm hanging, forearm forward), carried along by the arm's swing
    rest = np.broadcast_to(-up, u.shape)
    ref = _flat(_rotate_rest(rest, u, c_fwd), u)
    wp = _flat(w, u)
    rot = np.where(bend >= BENT, -sign * _signed(ref, wp, u), np.nan)   # + external: the forearm turns away from the body
    out[f"shoulder.externalRotation.{side}"] = _pos(rot)
    out[f"shoulder.internalRotation.{side}"] = _pos(-rot)


def angles(joints):
    """Angles (degrees) of joints (..., 20, 3): {key: array (...)}; NaN where undefined (module docstring)."""
    j = np.asarray(joints, dtype=float)
    up, left, fwd, c_left, c_fwd = frames(j)
    out = {}
    for side in "lr":
        _leg(j, side, up, left, fwd, out)
        _arm(j, side, up, c_left, c_fwd, out)
    shoulders = j[..., I["lShoulder"], :] - j[..., I["rShoulder"], :]
    hips = j[..., I["lHip"], :] - j[..., I["rHip"], :]
    out["spine.rotation"] = np.abs(_signed(_flat(hips, up), _flat(shoulders, up), up))
    tilt = np.arcsin(np.clip(_dot(_unit(shoulders), up), -1, 1)) - np.arcsin(np.clip(_dot(_unit(hips), up), -1, 1))
    out["spine.lateralBend"] = np.abs(tilt) * DEG
    h = _unit(j[..., I["head"], :] - j[..., I["neck"], :])
    nod = np.arctan2(_dot(h, c_fwd), _dot(h, up)) * DEG
    out["neck.flexion"] = _pos(nod)
    out["neck.extension"] = _pos(-nod)
    out["neck.lateralBend"] = np.abs(np.arcsin(np.clip(_dot(h, c_left), -1, 1))) * DEG
    nose = _flat(j[..., I["nose"], :] - j[..., I["head"], :], h)
    out["neck.rotation"] = np.abs(_signed(_flat(c_fwd, h), nose, h))
    return out
