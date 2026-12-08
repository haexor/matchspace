"""The foot from the step phase (feature 027 US2, research R6, data model "step phase").

Feet are a few pixels in the video, so the step phase is the most reliable information about them. Before this module the foot was set
level and forward in the world whatever the shank did, which folded the toes onto the shin.

- `phases(joints, positions, fps)`: per leg and frame the step phase. A stance comes from tools/gait_measure.stances (the pipeline's own
  rule, tools/foot_planting.contacts); its first LANDING share is `landing`, its last PUSH share `pushOff`, the rest `stance`. A moving foot
  off the ground is in `swing`; a player below walking pace stands (`none`).
- `apply(joints, positions, phases, bands, lengths, ...)`: heel and toe by phase:
  - landing: toes up by the band's landing angle (the middle of the published range, tools/gait_nature.RANGES), flattening to the
    ground by the end of the phase; the heel keeps its place over the grass, the ankle moves only across it (the landing leg stays as
    straight as it was: lifting the ankle about the heel bent the knee, more crouching on the demo scene) and the build grounds the heel;
  - stance and none: flat on the ground;
  - pushOff: the heel rises towards the band's push-off angle at lift-off, and at once wherever a flat foot would need more
    dorsiflexion than the range allows; the toe keeps its place over the grass (027 US3: turning about the ankle slid it). With the
    other foot down the leg follows the toe up as far as it reaches (tools/foot_planting.reach_leg); with the other foot in the air the
    ankle moves only across the grass and the body rises with the push-off (lifting the ankle there bent the knee: a quarter more
    crouching on the demo scene);
  - swing: the ankle eases from its push-off angle to RELAX and on to the next landing; the toe stays above the grass.
  Legs do not cross while moving: where the left ankle lies right of the right one (tools/visible_faults.py "Legs crossed"), the leg in
  the air steps out (both half where both are in the air or both stand), smoothed over ±SMOOTH frames; the knee follows.
  The foot points along the knee's bending plane (the trunk's forward where the knee is nearly straight), turned out by FOOT_OUT. A foot
  the body model read with high trust keeps its reading (FOOT_TRUST). Lying players (skip) keep their feet. The result goes through the
  range table (tools/range_projection.py) in tools/scene_poses.py.

Tests: tests/test_foot_pose.py.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import foot_planting  # noqa: E402
import gait_measure as gm  # noqa: E402
import gait_nature  # noqa: E402
import pose_limits  # noqa: E402
from scene_util import segments  # noqa: E402
from synth_poses import I  # noqa: E402

DEG = np.pi / 180
LANDING, PUSH = 0.15, 0.25          # shares of a stance: loading after touch-down; the latest start of the push-off
RELAX = -10 * DEG                   # ankle in the swing: about 10° plantarflexed
FOOT_OUT = 7 * DEG                  # the foot's resting turn-out against the knee's plane (within the table's typical footTurnOut)
DORSI_KEEP = 27 * DEG               # a stance foot lifts its heel before the ankle passes this (the table's 30° less a margin)
FOOT_TRUST = 0.8                    # body-model trust from which its foot reading is kept, fully at 1
SMOOTH = 2                          # frames on each side over which the foot's heading and the ankles' uncrossing are averaged
BLEND = 3                           # frames on each side over which the switch to and from a read foot is spread (R7)
TURN = 1000 * DEG                   # per second: the fastest the foot turns (check_motion "Bone spin" flags 2000°/s)
HOLD_TURN = 15 * DEG                # a standing foot's heading stays at most this far from the leg's, it pivots beyond (less lets the
                                    # foot follow a knee whose plane the video reads unsteadily; 8° still turned 8° in 4 frames)
TOE_CLEAR = 0.01                    # m: the lowest a swinging toe goes over the grass
# m: the swinging foot's lowest point at mid-swing at least this high over the standing foot's ground (027 US3: feet skimmed the grass at
# swing speed); the knee bends for it. Walking toe clearance is low (1-2 cm at mid-swing, more after toe-off: 4 cm bent the walking
# swing knee past its 50-70° range), runners fold the leg up.
SWING_CLEAR = {"walk": 0.02, "jog": 0.10, "run": 0.15, "sprint": 0.20}
GAP = 0.0                           # m: while moving, the left ankle stays at least this far left of the right one (along the hips)
HEEL_SHAPE = (-0.65, -0.76)         # the heel from the ankle: along the foot, along the sole's up (tools/pose_limits.directions_from_h36m)
NAMES = ("none", "landing", "stance", "pushOff", "swing")
FEET = [I[s + j] for s in "lr" for j in ("Heel", "Toe")]


def _mid(measure, band):
    lo, hi = gait_nature.RANGES[measure][band]
    return 0.5 * (lo + hi) * DEG


def _unit(v):
    with np.errstate(invalid="ignore", divide="ignore"):
        return v / np.linalg.norm(v, axis=-1, keepdims=True)


def _dot(a, b):
    return (a * b).sum(axis=-1, keepdims=True)


def phases(joints, positions, fps):
    """{side: phase names (T,)} and the speed band per frame (T,; None below walking pace) of one player: joints (T, 20, 3) relative to the
    ground point, positions (T, 2); NaN where absent."""
    present = ~np.isnan(positions[:, 0]) & ~np.isnan(joints[:, 0, 0])
    world = joints.copy()
    world[:, :, :2] += positions[:, None, :]
    pace, stand = gm.stances(world, positions, present, fps, I)
    bands = np.array([gm.band4_of(p) if np.isfinite(p) and p >= gm.MOVING else None for p in pace], dtype=object)
    moving = present & np.array([b is not None for b in bands])
    out = {}
    for side in "lr":
        ph = np.full(len(positions), "none", dtype=object)
        ph[moving & ~stand[side]] = "swing"
        for a, b in segments(stand[side] & moving, 1):
            n = b - a
            land, push = max(1, int(round(LANDING * n))), max(1, int(round(PUSH * n)))
            ph[a:b] = "stance"
            ph[max(a, b - push):b] = "pushOff"
            ph[a:a + land] = "landing"
        ph[~present] = "none"
        out[side] = ph
    return out, bands


def _frames(joints):
    up = _unit(joints[:, I["neck"]] - joints[:, I["pelvis"]])
    hips = joints[:, I["lHip"]] - joints[:, I["rHip"]]
    left = _unit(hips - _dot(hips, up) * up)
    return up, left, np.cross(left, up)


def heading(joints, side):
    """Direction (T, 3, horizontal) the foot points: across the knee's hinge axis, which stays level however far the knee bends (the
    thigh's part normal to the shank turns vertical, then backwards, once a running shank lies level behind the thigh), the trunk's
    forward where the knee is nearly straight or bent the wrong way, turned out by FOOT_OUT."""
    up, left, fwd = _frames(joints)
    sign = 1.0 if side == "l" else -1.0
    t = _unit(joints[:, I[side + "Knee"]] - joints[:, I[side + "Hip"]])
    sk = _unit(joints[:, I[side + "Ankle"]] - joints[:, I[side + "Knee"]])
    bend = np.arccos(np.clip(_dot(t, sk), -1, 1))
    flat = lambda v: _unit(v * np.array([1.0, 1.0, 0.0]))  # noqa: E731
    ahead = flat(fwd)
    across = flat(np.cross(np.cross(t, sk), np.array([0.0, 0.0, 1.0])))
    w = np.clip((bend - 10 * DEG) / (20 * DEG), 0, 1) * (_dot(across, ahead) > 0)
    h = _unit(np.nan_to_num(w * across) + (1 - w) * ahead)
    h = np.where(np.isfinite(h), h, ahead)
    away = flat(sign * left)
    return _unit(np.cos(FOOT_OUT) * h + np.sin(FOOT_OUT) * away)


def _foot(f, n_up, lengths, side):
    """Heel offset from the ankle and toe offset from the heel for foot direction f and sole's up n_up (n, 3)."""
    heel = _unit(HEEL_SHAPE[0] * f + HEEL_SHAPE[1] * n_up) * lengths[side + "Heel"]
    return heel, f * lengths[side + "Toe"]


def _pitched(h, pitch):
    z = np.array([0.0, 0.0, 1.0])
    pitch = np.asarray(pitch, float)[:, None]
    return np.cos(pitch) * h + np.sin(pitch) * z, -np.sin(pitch) * h + np.cos(pitch) * z


def _smooth(v, frames):
    """Unit vectors (T, 3) averaged over ±frames within each run of finite rows."""
    out = v.copy()
    for a, b in segments(np.isfinite(v[:, 0]), 1):
        c = np.cumsum(np.vstack([np.zeros((1, 3)), v[a:b]]), axis=0)
        k = np.arange(b - a)
        lo, hi = np.maximum(k - frames, 0), np.minimum(k + frames + 1, b - a)
        out[a:b] = _unit(c[hi] - c[lo])
    return out


def _place_contact(out, side, h, pitch, pivot, lengths, level=None, anchor=None):
    """Stance-side feet: the foot pitched per frame about its pivot, "heel" at landing or "toe" at push-off (that point stays where the
    flat foot has it, the leg follows), or "ankle" (the leg stays as it is). Where `level` the ankle moves only across the grass (the
    contact point keeps its place over the grass, the build sets the height: the body rises with a push-off in the air instead of
    crouching). `anchor` (n, 3): where heel or toe stays over a whole landing or push-off (NaN: the flat foot's point in that frame).
    The foot rolls only as far as the leg reaches; the rest of the pitch turns about the ankle."""
    A = out[:, I[side + "Ankle"]]
    hip = out[:, I[side + "Hip"]]
    leg = np.maximum(lengths[side + "Knee"] + lengths[side + "Ankle"] - 2e-3, np.linalg.norm(A - hip, axis=1))
    heel0, toe0 = _foot(h, np.broadcast_to([0.0, 0.0, 1.0], h.shape), lengths, side)
    point_heel = A + heel0
    point_toe = point_heel + toe0
    if anchor is not None:
        held = ~np.isnan(anchor[:, 0])[:, None]
        point_heel = np.where(held & (pivot[:, None] == "heel"), anchor, point_heel)
        point_toe = np.where(held & (pivot[:, None] == "toe"), anchor, point_toe)

    def ankle_for(p):
        heel, toe = _foot(*_pitched(h, p), lengths, side)
        t = np.where(pivot[:, None] == "toe", point_toe - toe - heel, np.where(pivot[:, None] == "heel", point_heel - heel, A))
        if level is not None:
            t[:, 2] = np.where(level, A[:, 2], t[:, 2])
        return t
    target = ankle_for(pitch)
    short = np.linalg.norm(target - hip, axis=1) > leg
    if short.any():   # the largest share of the pitch the leg reaches (the flat foot's ankle is where the leg already is)
        lo, hi = np.zeros(len(A)), np.ones(len(A))
        for _ in range(10):
            mid = (lo + hi) / 2
            ok = np.linalg.norm(ankle_for(pitch * mid) - hip, axis=1) <= leg
            lo, hi = np.where(ok, mid, lo), np.where(ok, hi, mid)
        target = np.where(short[:, None], ankle_for(pitch * lo), target)
    move = np.linalg.norm(target - A, axis=1) > 1e-4      # only where the foot turns about heel or toe: elsewhere the leg stays as it is
    if move.any():
        knee, ankle = foot_planting.reach_leg(out[move], side, target[move], lengths)
        out[move, I[side + "Knee"]], out[move, I[side + "Ankle"]] = knee, ankle
    f, n_up = _pitched(h, pitch)
    heel, toe = _foot(f, n_up, lengths, side)
    ankle = out[:, I[side + "Ankle"]]
    out[:, I[side + "Heel"]] = ankle + heel
    out[:, I[side + "Toe"]] = ankle + heel + toe
    return f


def _held(h):
    """Headings (n, 3) of one ground contact: their mean, held, but at most HOLD_TURN away from each frame's own heading (a body that
    turns on a standing foot pivots it on the ball instead of twisting the leg against it, 027 US3: feet turned in by up to 86°)."""
    own = np.arctan2(h[:, 1], h[:, 0])
    mean = _unit(np.nanmean(h, axis=0))
    off = np.angle(np.exp(1j * (np.arctan2(mean[1], mean[0]) - own)))
    yaw = own + np.clip(np.nan_to_num(off), -HOLD_TURN, HOLD_TURN)
    out = np.column_stack([np.cos(yaw), np.sin(yaw), np.zeros(len(h))])
    return np.where(np.isfinite(h[:, :1]), out, h)


def _anchors(out, side, h, p, act, positions, lengths):
    """(T, 3) relative to the ground position: the flat foot's heel where the landing hands over to the stance, held over the landing,
    and its toe where the stance hands over to the push-off, held over the push-off; NaN elsewhere."""
    T = len(out)
    anchor = np.full((T, 3), np.nan)
    heel0, toe0 = _foot(h, np.broadcast_to([0.0, 0.0, 1.0], h.shape), lengths, side)
    flat_heel = out[:, I[side + "Ankle"]] + heel0
    ground = np.column_stack([np.asarray(positions, float), np.zeros(T)])
    for name, point in (("landing", flat_heel), ("pushOff", flat_heel + toe0)):
        for a, b in segments((p == name) & act, 1):
            if name == "landing":
                k = b if b < T and act[b] and p[b] == "stance" else b - 1
            else:
                k = a - 1 if a > 0 and act[a - 1] and p[a - 1] == "stance" else a
            anchor[a:b] = point[k] + ground[k] - ground[a:b]
    return anchor


def apply(joints, positions, ph, bands, lengths, trust=None, skip=None, seen=None, fps=25):
    """Joints (T, 20, 3) with heel and toe (and, where the foot turns about heel or toe, knee and ankle) set by the step phase. Frames
    with a trusted body-model reading (trust) or feet read from the video (seen, tools/foot_fit.py) keep their feet."""
    out = np.array(joints, float, copy=True)
    T = len(out)
    present = ~np.isnan(out[:, 0, 0])
    keep = np.zeros(T) if trust is None else np.clip((np.nan_to_num(np.asarray(trust, float)) - FOOT_TRUST) / (1 - FOOT_TRUST), 0, 1)
    if seen is not None:
        seen_by_side = seen if isinstance(seen, dict) else {side: seen for side in "lr"}
    else:
        seen_by_side = {}
    keep = _ease(keep, present, BLEND)
    keep_by_side = {}
    for side in "lr":
        keep_by_side[side] = keep.copy()
        if side in seen_by_side:
            keep_by_side[side] = _ease(np.maximum(keep_by_side[side], np.asarray(seen_by_side[side], float)), present, BLEND)
    skip = np.zeros(T, bool) if skip is None else np.asarray(skip, bool)
    original = out.copy()
    uncross(out, ph, bands, lengths, present & ~skip, keep_by_side)
    for side in "lr":
        keep_side = keep_by_side[side]
        p = ph[side]
        act = present & ~skip
        h = _smooth(np.where(act[:, None], heading(out, side), np.nan), SMOOTH)
        for a, b in segments(act & np.isin(p, ("landing", "stance", "pushOff")), 1):
            h[a:b] = _held(h[a:b])   # a standing foot keeps its heading: turning about the ankle slides heel and toe
        pitch = np.zeros(T)
        # the heel rises about the toe, landing turns about the heel: the contact point keeps its place (_place_contact). With the other
        # foot down the leg follows the toe up; landing, and a push-off with the other foot in the air, move the ankle only across the
        # grass and the build grounds the lowest point (turning fully about the heel or toe there bent the knee: more crouching)
        pivot = np.full(T, "toe", dtype=object)
        level = (ph["r" if side == "l" else "l"] == "swing") | (p == "landing")
        anchor = _anchors(out, side, h, p, act, positions, lengths)
        for name in ("landing", "pushOff"):
            for a, b in segments((p == name) & act, 1):
                band = bands[a] or "walk"
                k = (np.arange(b - a) + 1) / (b - a)
                if name == "landing":
                    pitch[a:b] = _mid("landing", band) * (1 - k + 1 / (b - a))
                    pivot[a:b] = "heel"
                else:
                    pitch[a:b] = -_mid("pushOff", band) * k
        contact = act & np.isin(p, ("landing", "stance", "pushOff", "none"))
        # A stationary, already planted foot needs no phase correction. In particular,
        # do not rotate a sound reading to the synthetic resting heading on every frame.
        f = _unit(out[:, I[side + "Toe"]] - out[:, I[side + "Heel"]])
        s = _unit(out[:, I[side + "Knee"]] - out[:, I[side + "Ankle"]])
        dorsi = np.arcsin(np.clip(_dot(f, s)[:, 0], -1, 1))
        desired = heading(out, side)
        heading_ok = np.sum(_unit(f[:, :2]) * _unit(desired[:, :2]), axis=1) >= np.cos(2 * DEG)
        planted = (p == "none") & (np.abs(dorsi) <= DORSI_KEEP) & (np.abs(f[:, 2]) <= np.sin(DEG)) & heading_ok
        contact &= ~planted
        old = original
        if contact.any():
            idx = np.flatnonzero(contact)
            sub = out[idx]
            for _ in range(3):   # the heel rises where a flat foot would need more dorsiflexion than the range
                s = _unit(sub[:, I[side + "Knee"]] - sub[:, I[side + "Ankle"]])
                f, _ = _pitched(h[idx], pitch[idx])
                over = np.arcsin(np.clip(_dot(f, s)[:, 0], -1, 1)) - DORSI_KEEP
                lift = (over > 0) & (p[idx] != "landing")
                pitch[idx] = np.where(lift, pitch[idx] - over, pitch[idx])
                sub = out[idx].copy()
                _place_contact(sub, side, h[idx], pitch[idx], pivot[idx], lengths, level[idx], anchor[idx])
            out[idx] = sub
        swing = act & (p == "swing")
        for a, b in segments(swing, 1):
            _swing(out, side, a, b, h, lengths, SWING_CLEAR.get(bands[(a + b) // 2] or "walk", SWING_CLEAR["walk"]),
                   ph["r" if side == "l" else "l"][a:b] != "swing")
        w = keep_side[:, None]
        for j in ("Knee", "Ankle", "Heel", "Toe"):
            k = I[side + j]
            out[:, k] = np.where(act[:, None], w * old[:, k] + (1 - w) * out[:, k], old[:, k])
        # the foot turns at most TURN per second: switches of phase or of the reading do not jump; a read foot keeps its reading
        a_, h_, t_ = (I[side + j] for j in ("Ankle", "Heel", "Toe"))
        own = act & (keep_side < 1)
        heel = _limit_turn(_unit(out[:, h_] - out[:, a_]), own, TURN / fps)
        toe = _limit_turn(_unit(out[:, t_] - out[:, h_]), own, TURN / fps)
        out[own, h_] = out[own, a_] + heel[own] * lengths[side + "Heel"]
        out[own, t_] = out[own, h_] + toe[own] * lengths[side + "Toe"]
        # The knee-target rate in gait shaping happens before this foot pass,
        # whose changed ankle can still turn the placed shin quickly. Limit the
        # actual swing shank and move its free foot with it. Contact frames stay
        # planted; the swing leg keeps both segment lengths.
        k_ = I[side + "Knee"]
        free_swing = own & (p == "swing")
        shank = _limit_turn(_unit(out[:, k_] - out[:, a_]), own, TURN / fps)
        target_ankle = out[:, k_] - shank * lengths[side + "Ankle"]
        delta = target_ankle - out[:, a_]
        out[free_swing, a_] = target_ankle[free_swing]
        out[free_swing, h_] += delta[free_swing]
        out[free_swing, t_] += delta[free_swing]
        contact = own & ~free_swing
        out[contact, k_] = out[contact, a_] + shank[contact] * lengths[side + "Ankle"]
    # grounded as pose_limits.build does: the lowest point (its half thickness) on the grass; a heel down at landing or a toe down at
    # a push-off in the air lifts the body
    read_foot = np.maximum(keep_by_side["l"], keep_by_side["r"]) >= 1
    changed = present & ~skip & ~read_foot & (np.abs(np.nan_to_num(out - np.asarray(joints, float))) > 1e-9).any(axis=(1, 2))
    out[changed, :, 2] -= (out[changed, :, 2] - pose_limits.CLEARANCE).min(axis=1)[:, None]
    return out


def _limit_turn(v, free, step):
    """Unit vectors (T, 3) whose frames `free` turn at most `step` (radians) against their neighbours: a forward and a backward pass."""
    out = v.copy()
    for order in (range(1, len(v)), range(len(v) - 2, -1, -1)):
        for t in order:
            prev = t - 1 if order.step == 1 else t + 1
            if not free[t] or not np.isfinite(out[prev]).all() or not np.isfinite(out[t]).all():
                continue
            c = float(np.clip(out[t] @ out[prev], -1, 1))
            if np.arccos(c) > step:
                perp = out[t] - c * out[prev]
                n = np.linalg.norm(perp)
                if n > 1e-9:
                    out[t] = np.cos(step) * out[prev] + np.sin(step) * perp / n
    return out


def _ease(w, present, frames):
    """Weights (T,) averaged over ±frames within each run of present frames, never below their own value where it is 1 (a read foot
    stays read; the switch to and from it takes 2 × frames + 1 frames)."""
    out = np.array(w, float, copy=True)
    for a, b in segments(present, 1):
        c = np.concatenate([[0.0], np.cumsum(w[a:b])])
        k = np.arange(b - a)
        lo, hi = np.maximum(k - frames, 0), np.minimum(k + frames + 1, b - a)
        out[a:b] = np.where(w[a:b] >= 1, 1.0, (c[hi] - c[lo]) / (hi - lo))
    return out


def uncross(out, ph, bands, lengths, act, keep=None):
    """Moves the ankles of a moving player apart where the left one lies right of the right one (in place); the knees follow."""
    _, left, _ = _frames(out)
    left = np.nan_to_num(_unit(left * np.array([1.0, 1.0, 0.0])))
    moving = act & np.array([b is not None for b in bands])
    gap = _dot(out[:, I["lAnkle"]] - out[:, I["rAnkle"]], left)[:, 0]
    need = np.where(moving & np.isfinite(gap), np.maximum(GAP - gap, 0.0), 0.0)
    if not need.any():
        return
    air = {s: ph[s] == "swing" for s in "lr"}
    share = {"l": np.where(air["l"] == air["r"], 0.5, air["l"].astype(float)), "r": None}
    share["r"] = 1.0 - share["l"]
    if keep is not None:
        free = {s: keep[s] < 1 for s in "lr"}
        only_left, only_right = free["l"] & ~free["r"], free["r"] & ~free["l"]
        share["l"] = np.where(only_left, 1.0, np.where(only_right, 0.0, share["l"]))
        share["r"] = 1.0 - share["l"]
    for side, sign in (("l", 1.0), ("r", -1.0)):
        shift = need * share[side]
        if keep is not None:
            shift = np.where(keep[side] < 1, shift, 0.0)
        for a, b in segments(act, 1):
            c = np.concatenate([[0.0], np.cumsum(shift[a:b])])
            k = np.arange(b - a)
            lo, hi = np.maximum(k - SMOOTH, 0), np.minimum(k + SMOOTH + 1, b - a)
            shift[a:b] = np.maximum(shift[a:b], (c[hi] - c[lo]) / (hi - lo))
        idx = np.flatnonzero(shift > 0)
        if not len(idx):
            continue
        sub = out[idx]
        ankle = sub[:, I[side + "Ankle"]].copy()
        knee, new = foot_planting.reach_leg(sub, side, ankle + sign * shift[idx, None] * left[idx], lengths)
        moved = new - ankle
        out[idx, I[side + "Knee"]], out[idx, I[side + "Ankle"]] = knee, new
        for j in ("Heel", "Toe"):
            out[idx, I[side + j]] += moved


def _ankle_angle(out, side, f):
    s = _unit(out[:, I[side + "Knee"]] - out[:, I[side + "Ankle"]])
    return np.arcsin(np.clip(_dot(f, s)[:, 0], -1, 1))


def _swing(out, side, a, b, h, lengths, clear=0.0, down=None):
    """The ankle eases from the angle before the swing to RELAX and on to the angle after it; the toe stays above the grass. The foot's
    lowest point rises to `clear` (m) over the lowest point of the other foot at mid-swing (sine over the swing) where that foot is down
    (`down`, bool (b - a,)); the knee bends for it. With both feet in the air (a running stride's flight) nothing is raised: the other
    foot is no ground, and raising over it bent both knees (027 US3: crouch 6 % -> 18 % of moving frames)."""
    T = len(out)
    def angle_at(t):
        if t < 0 or t >= T or not np.isfinite(out[t, 0, 0]):
            return RELAX
        f = _unit(out[t:t + 1, I[side + "Toe"]] - out[t:t + 1, I[side + "Heel"]])
        return float(_ankle_angle(out[t:t + 1], side, f)[0])
    a0, a1 = angle_at(a - 1), angle_at(b)
    u = (np.arange(b - a) + 1) / (b - a + 1)
    ease = lambda x: x * x * (3 - 2 * x)  # noqa: E731
    target = np.where(u < 0.4, a0 + (RELAX - a0) * ease(np.clip(u / 0.4, 0, 1)),
                      RELAX + (a1 - RELAX) * ease(np.clip((u - 0.4) / 0.6, 0, 1)))
    def put(target):
        seg = out[a:b]
        s = _unit(seg[:, I[side + "Knee"]] - seg[:, I[side + "Ankle"]])
        # square to the shank, across the heading's level side axis: h's part normal to the shank vanished, and its direction spun, once
        # a running shank lay level along the heading
        side_axis = _unit(np.cross(np.array([0.0, 0.0, 1.0]), h[a:b]))
        front = np.cross(side_axis, s)
        fallback = np.cross(np.array([0.0, 0.0, 1.0]), s)
        fallback = np.where((np.linalg.norm(fallback, axis=1) < 1e-8)[:, None], np.cross(np.array([1.0, 0.0, 0.0]), s), fallback)
        front = _unit(np.where((np.linalg.norm(front, axis=1) < 1e-8)[:, None], fallback, front))
        ankle = seg[:, I[side + "Ankle"]]
        for _ in range(3):
            f = np.sin(target)[:, None] * s + np.cos(target)[:, None] * front
            n_up = _unit(s - _dot(s, f) * f)
            heel, toe = _foot(f, n_up, lengths, side)
            low = np.minimum((ankle + heel)[:, 2], (ankle + heel + toe)[:, 2]) - TOE_CLEAR
            target = np.where(low < 0, target - low / lengths[side + "Toe"], target)   # toe up until it clears the grass
        seg[:, I[side + "Heel"]] = ankle + heel
        seg[:, I[side + "Toe"]] = ankle + heel + toe
        out[a:b] = seg

    put(target)
    if clear > 0:
        other = "r" if side == "l" else "l"
        ground = np.minimum(out[a:b, I[other + "Heel"], 2], out[a:b, I[other + "Toe"], 2])
        low = np.minimum(out[a:b, I[side + "Heel"], 2], out[a:b, I[side + "Toe"], 2])
        need = np.nan_to_num(ground + clear * np.sin(np.pi * u) - low)
        if down is not None:
            need = np.where(down, need, 0.0)
        if (need > 0).any():
            raised = out[a:b, I[side + "Ankle"]].copy()
            raised[:, 2] += np.maximum(need, 0)
            knee, ankle = foot_planting.reach_leg(out[a:b], side, raised, lengths)
            out[a:b, I[side + "Knee"]], out[a:b, I[side + "Ankle"]] = knee, ankle
            put(target)   # the foot again against the bent shank


def place(joints, positions, lengths, fps, trust=None, skip=None, seen=None):
    """phases and apply in one: the build's last foot pass (tools/scene_poses.py)."""
    ph, bands = phases(joints, positions, fps)
    return apply(joints, positions, ph, bands, lengths, trust, skip, seen, fps)
