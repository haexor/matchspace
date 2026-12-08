"""Bone directions brought into the human joint ranges (feature 027 US2, research R7, contract specs/027-natural-body/contracts/joint-ranges.md).

`project(d, table)` takes bone directions of the 20-joint skeleton (T, 20, 3; each row the unit direction from the parent joint, as
tools/pose_limits.py uses them) and moves every child bone that lies beyond a range of the table (tools/joint_ranges.py, scope "scene")
onto the border of that range, measured as tools/joint_angles.py measures it. An angle inside its range stays unchanged, so the
projection is continuous; directions stay unit vectors, so bone lengths stay. NaN rows stay NaN.

Order per side, each step on the result of the one before:
- hip: swing (flexion, extension; the flexion limit by the knee's bend) and spread (abduction, adduction); shank and foot turn along;
- knee: overstretch in the hips' forward plane (feature 028 R2), flexion, and the thigh's turn read from the knee's bending plane (hip
  rotation, where the knee is bent);
- ankle: up and down (dorsi- and plantarflexion), the foot's turn against the leg's front at every knee bend where the foot lies across
  the shank (028 R1: the hips' forward plane while the knee is nearly straight, the knee's own plane once it is bent) and the sole's
  tilt (inversion, eversion);
- spine: the shoulder line's sideways tilt against the hip line (lateral bend), the arms carried along;
- shoulder: the arm's swing forward and back (flexion, extension), out to the side (abduction) and across the chest (horizontal adduction); the upper arm's turn read from the forearm
  (where the elbow is bent); elbow: flexion;
- neck: nodding, the head's sideways bend and the turn of the face against the chest.
The trunk's lean, the pelvis, and the shoulder girdle's twist keep their own limits in tools/pose_limits.limit_directions, whose
caps lie within the table.

Tests: tests/test_range_projection.py, tests/test_range_projection_edge.py.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import joint_angles  # noqa: E402
import joint_ranges  # noqa: E402
from synth_poses import I  # noqa: E402

DEG = np.pi / 180
HEAD_CONE = 58 * DEG   # the head's whole tilt from the spine (nod and sideways bend together); check_motion's "Neck" flags 60°
TURN_FADE = 10.0       # degrees of elbow bend below joint_angles.BENT over which the upper arm's turn limit fades in
STRAIGHTEN = 0.25      # share of the unreachable turn arc's half from where the elbow straightens, fully at the arc's middle


def _dot(a, b):
    return (a * b).sum(axis=-1, keepdims=True)


def _unit(v):
    with np.errstate(invalid="ignore", divide="ignore"):
        return v / np.linalg.norm(v, axis=-1, keepdims=True)


def _flat(v, axis):
    return v - _dot(v, axis) * axis


def _turn(v, axis, angle):
    """v (n, 3) turned about the unit axis (n, 3) by angle (n, 1) radians (right hand)."""
    c, s = np.cos(angle), np.sin(angle)
    return v * c + np.cross(axis, v) * s + axis * _dot(axis, v) * (1 - c)


def _to(v, a, b):
    """v turned with the shortest rotation taking the unit direction a onto b."""
    axis = np.cross(a, b)
    s = np.linalg.norm(axis, axis=-1, keepdims=True)
    k = np.where(s > 1e-9, axis / np.maximum(s, 1e-12), 0.0)
    c = _dot(a, b)
    return np.where(s > 1e-9, v * c + np.cross(k, v) * s + k * _dot(k, v) * (1 - c), v)


def _entries(table):
    return {(e["joint"], e["direction"]): e for e in table["joints"] if e["scope"] == "scene"}


def _limit(entries, joint, direction, x=None):
    """Limit in radians: a number, or per frame (n, 1) when the entry depends on another angle x (degrees, (n,))."""
    e = entries[(joint, direction)]
    if not e.get("by"):
        return float(e["max"]) * DEG
    xs, ys = np.array(e["by"]["points"], float).T
    return (np.interp(np.nan_to_num(x), xs, ys) * DEG)[:, None]


def _knee(t, sk, left):
    """Bend (n, 1), twist (n, 1) of the knee and the plane's axes a, n (tools/joint_angles.py _leg)."""
    a = _unit(_flat(left, t))
    n = np.cross(a, t)
    perp = _flat(sk, t)
    twist = np.arctan2(_dot(perp, a), _dot(perp, n))
    bend = np.arccos(np.clip(_dot(t, sk), -1, 1))
    return bend, twist, a, n


def _leg(x, side, up, left, fwd, ent):
    sign = 1.0 if side == "l" else -1.0
    away = sign * left
    kn, an, he, to = (I[side + j] for j in ("Knee", "Ankle", "Heel", "Toe"))
    t, sk = x[:, kn], x[:, an]
    # hip: swing and spread, the flexion limit by the knee's bend as read
    bend, twist, _, _ = _knee(t, sk, left)
    knee_deg = np.where(np.abs(twist) > np.pi / 2, 0.0, bend)[:, 0] / DEG
    alpha = np.arctan2(_dot(t, fwd), -_dot(t, up))
    beta = np.arcsin(np.clip(_dot(t, away), -1, 1))
    alpha2 = np.clip(alpha, -_limit(ent, "hip", "extension"), _limit(ent, "hip", "flexion", knee_deg))
    beta2 = np.clip(beta, -_limit(ent, "hip", "adduction"), _limit(ent, "hip", "abduction"))
    moved = (np.abs(alpha2 - alpha) > 1e-12) | (np.abs(beta2 - beta) > 1e-12)
    t2 = np.cos(beta2) * (np.sin(alpha2) * fwd - np.cos(alpha2) * up) + np.sin(beta2) * away
    t2 = np.where(moved, t2, t)
    for j in (an, he, to):
        x[:, j] = _to(x[:, j], t, t2)
    x[:, kn] = t = t2
    sk = x[:, an]
    # knee: flexion, overstretch, the bending plane's turn (hip rotation). The overstretch is the shank's part in front of the thigh in
    # the hips' forward plane (028 R2): atan(sin(bend)·|cos(twist)| / cos(bend)), so a knee bent forwards is limited in that part only and
    # keeps a sideways part
    bend, twist, a, n = _knee(t, sk, left)
    forward = np.abs(twist) > np.pi / 2
    stretch = np.arctan(np.tan(_limit(ent, "knee", "extension")) / np.maximum(np.abs(np.cos(twist)), 1e-9))
    bend2 = np.where(forward, np.minimum(bend, stretch), np.minimum(bend, _limit(ent, "knee", "flexion")))
    rot = sign * twist                                                   # + internal
    rot2 = np.clip(rot, -_limit(ent, "hip", "externalRotation"), _limit(ent, "hip", "internalRotation"))
    turn_read = np.clip((bend / DEG - joint_angles.BENT + TURN_FADE) / TURN_FADE, 0, 1)
    turn_read = np.where(forward, 0.0, turn_read)
    twist2 = twist + turn_read * (sign * rot2 - twist)
    moved = (np.abs(bend2 - bend) > 1e-12) | (np.abs(twist2 - twist) > 1e-12)
    sk2 = np.cos(bend2) * t + np.sin(bend2) * (np.cos(twist2) * n + np.sin(twist2) * a)
    sk2 = np.where(moved, sk2, sk)
    for j in (he, to):
        x[:, j] = _to(x[:, j], sk, sk2)
    x[:, an] = sk = sk2
    _foot(x, side, sign, t, sk, up, left, fwd, ent)


def _sagittal(t, sk, left):
    """Signed knee angle in the hips' forward plane (n, 1): positive folded back, negative overstretched (tools/joint_angles.py _leg)."""
    return np.arctan2(_dot(np.cross(t, sk), _unit(_flat(left, t))), _dot(t, sk))


def _foot(x, side, sign, t, sk, up, left, fwd, ent):
    he, to = I[side + "Heel"], I[side + "Toe"]
    s = -sk
    f = x[:, to]
    # up and down: dorsiflexion = 90° minus the angle between foot and shank
    dorsi = np.arcsin(np.clip(_dot(f, s), -1, 1))
    dorsi2 = np.clip(dorsi, -_limit(ent, "ankle", "plantarflexion"), _limit(ent, "ankle", "dorsiflexion"))
    across = _flat(f, s)
    across_size = np.linalg.norm(across, axis=-1, keepdims=True)
    front_raw = _flat(t, sk)
    front_size = np.linalg.norm(front_raw, axis=-1, keepdims=True)
    # A straight leg has no knee plane. Use the first trunk axis not parallel to the shank;
    # at least one of up/left/forward is perpendicular enough to make a finite direction.
    for axis in (up, left, fwd):
        candidate = _flat(axis, sk)
        use = (front_size <= 1e-9) & (np.linalg.norm(candidate, axis=-1, keepdims=True) > 1e-9)
        front_raw = np.where(use, candidate, front_raw)
        front_size = np.linalg.norm(front_raw, axis=-1, keepdims=True)
    front = _unit(front_raw)
    across = np.where(across_size > 1e-9, _unit(across), front)
    f2 = np.where(np.abs(dorsi2 - dorsi) > 1e-12, np.sin(dorsi2) * s + np.cos(dorsi2) * across, f)
    x[:, he] = _to(x[:, he], f, f2)
    x[:, to] = f = f2
    # the foot's turn against the leg's front at every knee bend (028 R1, tools/joint_angles.py _leg): the hips' forward plane turned
    # with the leg up to PLANE_FROM degrees of knee bend, the knee's own plane from PLANE_FULL, blended between; where the foot lies across
    bend = np.arccos(np.clip(_dot(t, sk), -1, 1))
    over = _sagittal(t, sk, left) < 0
    knee_deg = np.where(over[:, 0], 0.0, bend[:, 0] / DEG)
    w = np.clip((knee_deg - joint_angles.PLANE_FROM) / (joint_angles.PLANE_FULL - joint_angles.PLANE_FROM), 0, 1)[:, None]
    knee_front = np.nan_to_num(_unit(_flat(t, sk)))
    ref = _unit((1 - w) * _unit(np.cross(_flat(left, s), s)) + w * knee_front)
    fp = _flat(f, s)
    turn = sign * np.arctan2(_dot(fp, np.cross(s, ref)), _dot(fp, ref))
    ok = np.linalg.norm(fp, axis=-1, keepdims=True) >= joint_angles.FOOT_ACROSS
    turn2 = np.clip(turn, -_limit(ent, "ankle", "footTurnIn", knee_deg), _limit(ent, "ankle", "footTurnOut", knee_deg))
    delta = np.where(ok, turn2 - turn, 0.0)
    x[:, he] = _turn(x[:, he], s, sign * delta)
    x[:, to] = f = _turn(f, s, sign * delta)
    # the sole's tilt: rotate the heel about the foot's axis
    m = _unit(np.cross(f, -x[:, he]))
    inv = sign * np.arcsin(np.clip(_dot(s, m), -1, 1))
    inv2 = np.clip(inv, -_limit(ent, "ankle", "eversion"), _limit(ent, "ankle", "inversion"))
    sp = _flat(s, f)
    size = np.linalg.norm(sp, axis=-1, keepdims=True)
    b1 = np.where(size > 1e-9, sp / np.maximum(size, 1e-12), 0.0)
    b2 = np.cross(f, b1)
    theta = np.arctan2(_dot(m, b2), _dot(m, b1))
    target = np.clip(np.sin(sign * inv2) / np.maximum(size, 1e-12), -1, 1)
    theta2 = np.sign(theta) * np.arccos(target)
    psi = np.where((np.abs(inv2 - inv) > 1e-12) & (size > 1e-6), theta2 - theta, 0.0)
    x[:, he] = _turn(x[:, he], f, psi)


def _spine(x, up, c_fwd, ent):
    """Sideways bend: the shoulder line's tilt against the hip line's, the girdle and arms turned about the chest's forward axis."""
    ls, rs = I["lShoulder"], I["rShoulder"]
    line = _unit(x[:, ls] - x[:, rs])
    hips = _unit(x[:, I["lHip"]] - x[:, I["rHip"]])
    tilt = np.arcsin(np.clip(_dot(line, up), -1, 1))
    base = np.arcsin(np.clip(_dot(hips, up), -1, 1))
    limit = _limit(ent, "spine", "lateralBend")
    delta = np.clip(tilt, base - limit, base + limit) - tilt
    for j in ("lShoulder", "rShoulder", "lElbow", "rElbow", "lWrist", "rWrist"):
        x[:, I[j]] = np.where(np.abs(delta) > 1e-12, _turn(x[:, I[j]], c_fwd, delta), x[:, I[j]])


def _arm(x, side, up, c_left, c_fwd, ent):
    sign = 1.0 if side == "l" else -1.0
    el, wr = I[side + "Elbow"], I[side + "Wrist"]
    u = x[:, el]
    # the arm's swing backwards (extension) and across the chest (horizontal adduction), as tools/joint_angles.py reads them
    away = sign * c_left
    side_part, fwd_part, up_part = _dot(u, away), _dot(u, c_fwd), _dot(u, up)
    sag = np.arctan2(fwd_part, -up_part)
    sag = np.where(sag < -120 * DEG, sag + 2 * np.pi, sag)
    in_plane = np.abs(side_part) < joint_angles.ARM_PLANE
    sag2 = np.where(in_plane, np.clip(sag, -_limit(ent, "shoulder", "extension"), _limit(ent, "shoulder", "flexion")), sag)
    radius = np.hypot(fwd_part, up_part)
    u2 = np.where(np.abs(sag2 - sag) > 1e-12, side_part * away + radius * (np.sin(sag2) * c_fwd - np.cos(sag2) * up), u)
    side_part, fwd_part, up_part = _dot(u2, away), _dot(u2, c_fwd), _dot(u2, up)
    front = np.arctan2(side_part, -up_part)
    front = np.where(front < -120 * DEG, front + 2 * np.pi, front)
    front2 = np.where(np.abs(fwd_part) < joint_angles.ARM_PLANE, np.minimum(front, _limit(ent, "shoulder", "abduction")), front)
    radius = np.hypot(side_part, up_part)
    u2 = np.where(np.abs(front2 - front) > 1e-12, fwd_part * c_fwd + radius * (np.sin(front2) * away - np.cos(front2) * up), u2)
    raised = np.arccos(np.clip(-_dot(u2, up), -1, 1)) >= 45 * DEG
    side_part, fwd_part, up_part = _dot(u2, away), _dot(u2, c_fwd), _dot(u2, up)
    horizontal = np.arctan2(fwd_part, side_part)
    limit = _limit(ent, "shoulder", "horizontalAdduction")
    flat = np.hypot(side_part, fwd_part)
    over = raised & (horizontal > limit)
    u2 = np.where(over, flat * (np.cos(limit) * away + np.sin(limit) * c_fwd) + up_part * up, u2)
    x[:, wr] = _to(x[:, wr], u, u2)
    x[:, el] = u = u2
    w = x[:, wr]
    bend = np.arccos(np.clip(_dot(u, w), -1, 1))
    bend2 = np.minimum(bend, _limit(ent, "elbow", "flexion"))
    wp = _flat(w, u)
    ref_raw = _flat(joint_angles._rotate_rest(-up, u, c_fwd), u)
    ref_size = np.linalg.norm(ref_raw, axis=-1, keepdims=True)
    wp_size = np.linalg.norm(wp, axis=-1, keepdims=True)
    ref_raw = np.where((ref_size <= 1e-9) & (wp_size > 1e-9), wp, ref_raw)
    ref = _unit(ref_raw)
    rot = -sign * np.arctan2(_dot(np.cross(ref, wp), u), _dot(ref, wp))     # + external
    # a turn the shoulder cannot reach goes to the nearer border along the circle; deep in that arc (a forearm read as bent backwards)
    # the elbow straightens, fully at the arc's middle, so the two borders meet and the forearm never flips from one to the other
    inner, outer = _limit(ent, "shoulder", "internalRotation"), _limit(ent, "shoulder", "externalRotation")
    half = np.pi - 0.5 * (inner + outer)
    beyond = np.mod(rot - outer, 2 * np.pi)
    depth = np.where(beyond < 2 * half, np.minimum(beyond, 2 * half - beyond), 0.0)
    back = np.where(beyond < half, -depth, depth)
    read = np.clip((bend / DEG - joint_angles.BENT + TURN_FADE) / TURN_FADE, 0, 1)     # the turn is read from BENT on
    rot2 = rot + read * back
    bend2 = bend2 * (1 - read * np.clip((depth - STRAIGHTEN * half) / np.maximum((1 - STRAIGHTEN) * half, 1e-12), 0, 1))
    moved = (np.abs(bend2 - bend) > 1e-12) | (np.abs(rot2 - rot) > 1e-12)
    w2 = np.cos(bend2) * u + np.sin(bend2) * _turn(ref, u, -sign * rot2)
    x[:, wr] = np.where(moved, w2, w)


def _neck(x, up, c_left, c_fwd, ent):
    h = x[:, I["head"]]
    # nodding (flexion, extension) and the sideways bend of the head against the chest, the face carried along
    nod = np.arctan2(_dot(h, c_fwd), _dot(h, up))
    nod2 = np.clip(nod, -_limit(ent, "neck", "extension"), _limit(ent, "neck", "flexion"))
    side = np.arcsin(np.clip(_dot(h, c_left), -1, 1))
    lateral = _limit(ent, "neck", "lateralBend")
    side2 = np.clip(side, -lateral, lateral)
    h2 = np.cos(side2) * (np.cos(nod2) * up + np.sin(nod2) * c_fwd) + np.sin(side2) * c_left
    h2 = np.where((np.abs(nod2 - nod) > 1e-12) | (np.abs(side2 - side) > 1e-12), h2, h)
    x[:, I["nose"]] = _to(x[:, I["nose"]], h, h2)
    x[:, I["head"]] = h = h2
    # nodding and the sideways bend together: the head's whole tilt from the spine stays within HEAD_CONE (check_motion "Neck")
    c = np.clip(_dot(h, up), -1, 1)[:, 0]
    over = np.arccos(c) > HEAD_CONE
    if over.any():
        h3 = np.cos(HEAD_CONE) * up + np.sin(HEAD_CONE) * _unit(h - c[:, None] * up)
        h3 = np.where(over[:, None], h3, h)
        x[:, I["nose"]] = _to(x[:, I["nose"]], h, h3)
        x[:, I["head"]] = h = h3
    nose = x[:, I["nose"]]
    face = _flat(nose, h)
    ref = _unit(_flat(c_fwd, h))
    rot = np.arctan2(_dot(np.cross(ref, face), h), _dot(ref, face))
    limit = _limit(ent, "neck", "rotation")
    rot2 = np.clip(rot, -limit, limit)
    x[:, I["nose"]] = np.where(np.abs(rot2 - rot) > 1e-12, _turn(nose, h, rot2 - rot), nose)


def project(d, table=None):
    """Bone directions (T, 20, 3) with every scene range of the table kept (module docstring); NaN rows stay."""
    table = table or joint_ranges.load()
    ent = _entries(table)
    out = np.array(d, float, copy=True)
    ok = np.isfinite(out).all(axis=(1, 2))
    if not ok.any():
        return out
    x = out[ok]
    up = _unit(x[:, I["neck"]])
    left = _unit(_flat(x[:, I["lHip"]] - x[:, I["rHip"]], up))
    fwd = np.cross(left, up)
    c_left = _unit(_flat(x[:, I["lShoulder"]] - x[:, I["rShoulder"]], up))
    c_fwd = np.cross(c_left, up)
    _spine(x, up, c_fwd, ent)
    c_left = _unit(_flat(x[:, I["lShoulder"]] - x[:, I["rShoulder"]], up))
    c_fwd = np.cross(c_left, up)
    for side in "lr":
        _leg(x, side, up, left, fwd, ent)
        _arm(x, side, up, c_left, c_fwd, ent)
    _neck(x, up, c_left, c_fwd, ent)
    out[ok] = x
    return out


def smooth_change(before, after, frames=3):
    """Directions `after` (T, 20, 3) whose change against `before` is averaged over ±frames within each run of finite frames (research R7:
    where the projection acts it may not jump from one frame to the next). Callers check the ranges again afterwards."""
    change = np.where(np.isfinite(after) & np.isfinite(before), after - before, 0.0)
    ok = np.isfinite(before).all(axis=(1, 2))
    out = np.array(after, float, copy=True)
    start = None
    for t, good in enumerate(list(ok) + [False]):
        if good and start is None:
            start = t
        elif not good and start is not None:
            c = np.cumsum(np.concatenate([np.zeros((1,) + change.shape[1:]), change[start:t]]), axis=0)
            k = np.arange(t - start)
            lo, hi = np.maximum(k - frames, 0), np.minimum(k + frames + 1, t - start)
            mean = (c[hi] - c[lo]) / (hi - lo)[:, None, None]
            out[start:t, 1:] = _unit(before[start:t, 1:] + mean[:, 1:])
            start = None
    return out
