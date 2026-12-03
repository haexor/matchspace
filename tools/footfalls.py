"""Footfalls of a moving player: when and where each foot stands, how the swing foot travels, and the bounce (023 US2, research R2, R3).

A step phase runs at the step rate of the pace. Wherever the stored legs show a clear stance (the pipeline's own rule,
foot_planting.contacts), the phase is locked onto it, and between two such anchors the rate adapts within RATE_RANGE of the pace's.
From the phase follow the footfalls:
- each foot stands for the duty factor of the pace;
- its footprint lies on the path where the body passes over the foot (PLACE_AT of the stance), offset sideways by half the step width,
  or where the read ankle stands when it is close;
- the swing foot travels from one footprint to the next with a lift that grows with the pace.

The upper body rises and falls with the steps (bounce): walking is highest at mid-stance, running lowest. The pelvis is lowered where
the stance leg could not reach its footprint with the knee bent at least KNEE_BEND: the footprint never yields.

Phase: one unit is one step; the left foot touches down at even phases, the right at odd ones. Joints are on the pitch (x, y metres,
z height above the grass). Tests: tests/test_footfalls.py, tests/test_footfalls_bounce.py.
"""
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d

sys.path.insert(0, str(Path(__file__).parent))
import foot_planting  # noqa: E402
import pose_limits  # noqa: E402
from pose_limits import I  # noqa: E402
from scene_util import segments  # noqa: E402

# General human gait figures (spec assumption: general knowledge, not recordings of people), interpolated by pace (m/s).
RATE = ((0.7, 1.5), (1.0, 1.7), (1.4, 1.9), (3.0, 2.7), (5.0, 3.3), (7.0, 4.2))          # steps per second
DUTY = ((1.4, 0.60), (1.9, 0.57), (2.4, 0.42), (3.0, 0.38), (6.0, 0.27))      # share of a double step one foot is down
LIFT = ((1.4, 0.08), (3.0, 0.15), (7.0, 0.25))                                # m the swing foot rises
BOUNCE = ((0.7, 0.01), (1.0, 0.02), (1.4, 0.025), (2.0, 0.03), (3.0, 0.06), (6.0, 0.08))  # m peak to peak of the pelvis per step
GAIT_SIGN = ((1.9, 1.0), (2.4, -1.0))   # +1 walking (highest at mid-stance), -1 running (lowest at mid-stance)
STEP_WIDTH = ((1.9, 0.10), (2.4, 0.06))  # m sideways between the two feet's footprints

MOVING = 0.7            # m/s: from here a player walks in footfalls; slower, foot_planting holds the feet as before (from 1.0,
                        # the change-overs fell into slow walking and broke steps there)
CLOSE = 0.25            # s: shorter dips below MOVING do not split a moving stretch
MIN_STRETCH = 0.6       # s: shorter moving stretches keep the held feet
RATE_RANGE = (0.8, 1.25)  # step rate between two anchors, as a share of the pace's (0.6-1.6 let noisy readings make uneven,
                         # limping steps: cadence within 15 % stayed at 0.68)
MIN_ANCHOR = 3          # frames a stance must last to time the phase
READ_REACH = 0.25       # m: the read ankle at mid-stance is the footprint when it is this close to the planned one
HEEL_DIR = (0.65, 0.76)  # the heel joint lies this far back and down from the ankle, in heel lengths (pose_limits.directions_from_h36m)
KNEE_BEND = 15 * math.pi / 180  # the stance knee stays bent at least this much (spec: at least 5°; near straight the knee jumps)
HEEL_RISE = ((1.4, 45 * math.pi / 180), (3.0, 50 * math.pi / 180), (6.0, 55 * math.pi / 180))   # toe-down pitch at lift-off
RISE_FROM = 0.5         # share of the stance from which the heel rises
PLACE_AT = 0.5          # share of the stance at which the body is over the footprint: the measured position is the feet's own, so
                        # they stand around it (at 0.4 the feet stood ahead of it on average: +7 cm along the view, fidelity report)
LAND_PITCH = ((1.9, -20 * math.pi / 180), (2.4, 8 * math.pi / 180), (6.0, 20 * math.pi / 180))   # at touch-down: heel strike / forefoot
LAND_TO = 0.3           # share of the stance by which the landing foot lies flat
MAX_DROP = 0.15         # m the pelvis may be lowered for the reach, only where needed: a standing foot must not float (the older
                        # pipeline grounded the lowest point in every frame); lowering whole steps by up to 20 cm instead shrank the
                        # figures and cost 0.05 IoU against the video, so the foot rolls first and the steady part is a percentile
MAX_PIVOT = {"Toe": 60 * math.pi / 180, "Heel": 25 * math.pi / 180}   # a foot rolls this much further about its toe (heel up) or heel (toe up) to stay in reach
DIP_EASE = 2            # frames over which a lowering beyond the steady one is eased in and out


REFERENCE_LEG = sum(pose_limits.bone_lengths(1.75)[n] for n in ("lKnee", "lAnkle"))   # hip to ankle of the figures above (m)


def leg_size(lengths):
    """A player's leg (hip to ankle) as a share of REFERENCE_LEG. The gait figures are for that leg; a shorter one walks like it at a
    Froude-equal pace: pace / sqrt(size), with the step rate times 1 / sqrt(size) and lift, bounce and step width times size."""
    return (lengths["lKnee"] + lengths["lAnkle"]) / REFERENCE_LEG


def equal_pace(pace, size):
    return np.nan_to_num(pace) / math.sqrt(size)


def table(pace, pairs):
    """Gait figure at `pace` (scalar or array), interpolated in `pairs` ((pace, value), ...), held beyond the ends."""
    xs, ys = zip(*pairs)
    return np.interp(np.nan_to_num(pace), xs, ys)


@dataclass
class Footfall:
    """One foot's stance: frames down..up (exclusive), the frame the body passes over the footprint (`mid`, PLACE_AT of the stance),
    footprint on the pitch, forward direction of the foot."""
    side: str
    down: int
    up: int
    mid: int
    k: float                # phase at the touch-down
    place: np.ndarray
    fwd: np.ndarray
    anchored: bool = False  # the timing comes from a stance the video shows
    read: bool = False      # the footprint is the read ankle


@dataclass
class Plan:
    phase: np.ndarray
    duty: np.ndarray
    stance: dict
    falls: list = field(default_factory=list)
    anchors: int = 0        # anchors the phase was locked onto
    size: float = 1.0       # leg as a share of REFERENCE_LEG (leg_size)


def moving_stretches(pace, present, fps, down=None):
    """Stretches (a, b) in which a player moves in footfalls: present, not on the ground, at least MOVING fast; short dips closed."""
    upright = present if down is None else present & ~down
    moving = upright & (np.nan_to_num(pace) >= MOVING)
    close = int(round(CLOSE * fps))
    for a, b in list(segments(upright & ~moving, 1)):
        if b - a <= close and a > 0 and b < len(pace) and moving[a - 1] and moving[b]:
            moving[a:b] = True
    return list(segments(moving, int(round(MIN_STRETCH * fps))))


def anchors_of(world, pos, fps, seen=None):
    """Clear stances of the stored legs: [(mid frame, side, seen by the video)], in time order."""
    out = []
    for side in "lr":
        stand = foot_planting.contacts(world[:, I[side + "Ankle"]], pos, fps)
        for a, b in segments(stand, MIN_ANCHOR):
            mid = (a + b - 1) // 2
            out.append((mid, side, bool(seen[mid]) if seen is not None else False))
    return sorted(out)


def phase(pace, fps, anchors, duty, start=0.0, size=1.0):
    """Step phase per frame and the anchors used. anchors: [(frame, side)]: that foot is at mid-stance there.

    The phase runs at the pace's step rate; each anchor shifts it by less than one step to the nearest phase at which that foot is at
    mid-stance, and the shift is interpolated between anchors. An anchor that would push the rate out of RATE_RANGE is dropped."""
    n = len(pace)
    rate = table(equal_pace(pace, size), RATE) / math.sqrt(size) / fps
    free = start + np.concatenate([[0.0], np.cumsum(rate[:-1])])
    kept = []
    for m, side in sorted(anchors):
        target = (0.0 if side == "l" else 1.0) + duty[m]
        last = kept[-1][1] if kept else 0.0
        k = round((free[m] + last - target) / 2)
        shift = target + 2 * k - free[m]
        if kept:
            span = free[m] - free[kept[-1][0]]
            if span <= 0 or not RATE_RANGE[0] <= 1 + (shift - last) / span <= RATE_RANGE[1]:
                continue
        kept.append((m, shift))
    if not kept:
        return free, []
    frames, shifts = zip(*kept)
    return free + np.interp(np.arange(n), frames, shifts), list(frames)


def schedule(world, pos, pace, fps, seen=None, start=0.0, size=1.0):
    """Footfalls of one moving stretch. world: (n, 20, 3) stored joints on the pitch, pos: (n, 2) path, pace: (n,) m/s; seen: (n,) the
    frame's pose is read from the video; size: the player's leg_size. Returns a Plan."""
    n = len(pos)
    seen = np.zeros(n, bool) if seen is None else np.asarray(seen, bool)
    duty = table(equal_pace(pace, size), DUTY)
    found = anchors_of(world, pos, fps, seen)
    phi, used = phase(pace, fps, [(m, s) for m, s, _ in found], duty, start, size)
    used_at = {(m, s) for m, s, _ in found if m in used}
    stance = {"l": np.mod(phi, 2) < 2 * duty, "r": np.mod(phi - 1, 2) < 2 * duty}
    left = facing_left(world)
    plan = Plan(phi, duty, stance, anchors=len(used), size=size)
    for side, sign in (("l", 1.0), ("r", -1.0)):
        ankle = world[:, I[side + "Ankle"]]
        for a, b in segments(stance[side], 1):
            k = phi[a] - np.mod(phi[a] - (0.0 if side == "l" else 1.0), 2)
            mid = a + int(np.argmin(np.abs(phi[a:b] - (k + 2 * PLACE_AT * duty[a:b]))))
            place = pos[mid] + sign * table(equal_pace(pace[mid], size), STEP_WIDTH) * size / 2 * left[mid]
            read = bool(seen[mid] and ankle[mid, 2] < foot_planting.CONTACT_ON and np.linalg.norm(ankle[mid, :2] - place) <= READ_REACH)
            if read:
                place = ankle[mid, :2].copy()
            anchored = any(s == side and a <= m < b and seen[m] for m, s in used_at)
            plan.falls.append(Footfall(side, a, b, mid, float(k), place, np.array([left[mid, 1], -left[mid, 0]]), anchored, read))
    plan.falls.sort(key=lambda f: (f.down, f.side))
    return plan


def facing_left(world):
    """Horizontal unit vector to the body's left (from the hips) per frame; frames without a usable hip line keep the neighbour's."""
    v = world[:, I["lHip"], :2] - world[:, I["rHip"], :2]
    length = np.linalg.norm(v, axis=1)
    good = length > 1e-3
    out = np.zeros_like(v)
    out[good] = v[good] / length[good, None]
    if not good.any():
        out[:] = (0.0, 1.0)
        return out
    idx = np.flatnonzero(good)
    nearest = idx[np.clip(np.searchsorted(idx, np.arange(len(v))), 0, len(idx) - 1)]
    out[~good] = out[nearest[~good]]
    return out


def ankle_height(lengths, side="l"):
    """The ankle above the grass (m) with the foot flat: heel and toe joints on the grass, where the viewer's figure has its sole (the
    template's standing foot; raising the joints 2 cm above the grass set the silhouettes' base 12 cm farther, fidelity report)."""
    return _foot_shape(lengths, side)[1]


def _foot_shape(lengths, side):
    """back, down (m): the heel joint from the ankle in the foot's frame; the toe joint lies toe length ahead of the heel joint."""
    return HEEL_DIR[0] * lengths[side + "Heel"], HEEL_DIR[1] * lengths[side + "Heel"]


def foot_points(ankle, fwd, pitch, lengths, side):
    """Heel and toe (n, 3) of a foot whose ankle is at `ankle` (n, 3), pointing along `fwd` (n, 2), toe down by `pitch` (n,) rad."""
    toe_len = lengths[side + "Toe"]
    back, h = _foot_shape(lengths, side)
    c, s = np.cos(pitch)[:, None], np.sin(pitch)[:, None]
    flat = np.column_stack([fwd, np.zeros(len(fwd))])
    up = np.array([0.0, 0.0, 1.0])
    f = c * flat - s * up               # pitched forward: toe down for a positive pitch
    u = s * flat + c * up
    heel = ankle - back * f - h * u
    return heel, heel + toe_len * f


def _smoothstep(u):
    return u * u * (3 - 2 * u)


def _bump(u):
    """Swing lift shape: 0 at both ends, peak 1 at a third of the swing (the heel comes up quickly), soft landing."""
    return 6.75 * u * (1 - u) ** 2


def _stance_ankle(f, phi, duty, pace, lengths, size=1.0):
    """Ankle (m, 3) and toe-down pitch (m,) over the frames of footfall `f`. A runner lands on the forefoot (toe down, turning about the
    toe), a walker on the heel (toe up, turning about the heel); the foot then lies flat on the footprint, and in the last part the heel
    rises about the toe. The point the foot turns about stays where it stood."""
    t = np.arange(f.down, f.up)
    share = np.clip((phi[t] - f.k) / np.maximum(2 * duty[t], 1e-6), 0, 1)
    land = table(equal_pace(pace[f.down], size), LAND_PITCH) * (1 - _smoothstep(np.clip(share / LAND_TO, 0, 1)))
    pitch = land + table(equal_pace(pace[t], size), HEEL_RISE) * _smoothstep(np.clip((share - RISE_FROM) / (1 - RISE_FROM), 0, 1))
    toe_len = lengths[f.side + "Toe"]
    back, h = _foot_shape(lengths, f.side)
    z = np.array([0, 0, 1.0])
    flat = np.append(f.fwd, 0.0)
    heel = np.append(f.place, ankle_height(lengths) - h) - back * flat
    toe = heel + toe_len * flat
    c, s = np.cos(pitch)[:, None], np.sin(pitch)[:, None]
    fwd = c * flat - s * z
    up = s * flat + c * z
    on_toe = toe - (toe_len - back) * fwd + h * up
    on_heel = heel + back * fwd + h * up
    return np.where((pitch >= 0)[:, None], on_toe, on_heel), pitch


def foot_paths(plan, world, pace, lengths):
    """Ankle, heel and toe targets per side ({side: ((n, 3), (n, 3), (n, 3))}) and the stance per side ((n,) bool).

    Stance: the foot is flat on its footprint, and in the last part the heel rises about the toe. Swing: from where the foot lifted
    to the next footprint, with a lift that grows with the pace. Before the first and after the last footfall of the stretch the foot
    travels from or to where the stored leg has it."""
    n = len(plan.phase)
    phi = plan.phase
    lift = table(equal_pace(pace, plan.size), LIFT) * plan.size
    out, stance = {}, {}
    left = facing_left(world)
    stored_fwd = np.column_stack([left[:, 1], -left[:, 0]])
    for side in "lr":
        a_idx = I[side + "Ankle"]
        ankle, fwd, pitch = np.zeros((n, 3)), np.zeros((n, 2)), np.zeros(n)
        mine = [f for f in plan.falls if f.side == side]
        for f in mine:
            ankle[f.down:f.up], pitch[f.down:f.up] = _stance_ankle(f, phi, plan.duty, pace, lengths, plan.size)
            fwd[f.down:f.up] = f.fwd
        for prev, nxt in zip([None] + mine, mine + [None]):
            g0 = prev.up if prev else 0
            g1 = nxt.down if nxt else n
            if g1 <= g0:
                continue
            frm = ankle[g0 - 1] if prev else world[0, a_idx]
            to = ankle[g1] if nxt else world[n - 1, a_idx]
            f0 = prev.fwd if prev else stored_fwd[0]
            f1 = nxt.fwd if nxt else stored_fwd[n - 1]
            p0 = pitch[g0 - 1] if prev else 0.0
            lifted = phi[g0 - 1] if prev else (nxt.k - 2 + 2 * plan.duty[0] if nxt else phi[0])
            landed = nxt.k if nxt else (prev.k + 2 if prev else phi[-1] + 1)
            t = np.arange(g0, g1)
            u = np.clip((phi[t] - lifted) / max(landed - lifted, 1e-6), 0, 1)
            if prev is None:            # the stored foot at the stretch's start is the swing's start
                u = np.clip((u - u[0]) / max(1 - u[0], 1e-6), 0, 1)
            w = _smoothstep(u)[:, None]
            ankle[t] = frm * (1 - w) + to * w
            ankle[t, 2] += lift[t] * _bump(u)
            heading = f0 * (1 - w) + f1 * w
            fwd[t] = heading / np.maximum(np.linalg.norm(heading, axis=1, keepdims=True), 1e-9)
            pitch[t] = p0 * (1 - w[:, 0]) + (pitch[g1] if nxt else 0.0) * w[:, 0]
        heel, toe = foot_points(ankle, fwd, pitch, lengths, side)
        stance[side] = np.zeros(n, bool)
        for f in mine:
            stance[side][f.down:f.up] = True
        low = np.minimum(heel[:, 2], toe[:, 2])
        sole = ankle_height(lengths) - _foot_shape(lengths, side)[1]     # heel and toe joints above the shoe's sole
        raise_by = np.where(stance[side], 0.0, np.maximum(sole - low, 0))   # a pitched swing foot keeps its shoe above the grass
        for v in (ankle, heel, toe):
            v[:, 2] += raise_by
        out[side] = (ankle, heel, toe)
    return out, stance


def bounce(phi, pace, duty, size=1.0):
    """Vertical offset (n,) of the pelvis and everything above it: walking highest, running lowest at mid-stance; 0 below MOVING."""
    equal = equal_pace(pace, size)
    amp = np.where(np.nan_to_num(pace) >= MOVING, table(equal, BOUNCE) * size, 0.0)
    return table(equal, GAIT_SIGN) * amp / 2 * np.cos(2 * math.pi * (phi - duty))


def pivot_to_reach(feet, stance, hips, lengths):
    """Standing feet whose ankle is out of the hip's reach roll further, as real feet do: in the second half of a stance the heel rises
    about the toe, in the first half the toe rises about the heel, by the least angle (steps of 2°, at most MAX_PIVOT) that brings the
    ankle into reach. The point the foot turns about stays, so the foot does not slide. feet: {side: (ankle, heel, toe)} (n, 3) each, stance: {side: (n,)},
    hips: {side: (n, 3)}. Returns new feet and the frames that rolled further."""
    out, rolled = {}, 0
    for side in "lr":
        ankle, heel, toe = (v.copy() for v in feet[side])
        reach = leg_reach(lengths, side)
        toe_len = lengths[side + "Toe"]
        back, h = _foot_shape(lengths, side)
        z = np.array([0, 0, 1.0])
        late = np.zeros(len(ankle), bool)
        for a, b in segments(stance[side], 1):
            late[a + (b - a) // 2:b] = True
        for t in np.flatnonzero(stance[side] & (np.linalg.norm(hips[side] - ankle, axis=1) > reach)):
            f = (toe[t] - heel[t]) / max(np.linalg.norm(toe[t] - heel[t]), 1e-9)
            flat = np.append(f[:2] / max(np.linalg.norm(f[:2]), 1e-9), 0.0)
            pitch = -math.asin(np.clip(f[2], -1, 1))
            behind = late[t]
            steps = np.arange(2, MAX_PIVOT["Toe" if behind else "Heel"] * 180 / math.pi + 1, 2) * math.pi / 180
            for extra in steps:
                p = pitch + extra if behind else pitch - extra
                fp = math.cos(p) * flat - math.sin(p) * z
                up = math.sin(p) * flat + math.cos(p) * z
                a = toe[t] - (toe_len - back) * fp + h * up if behind else heel[t] + back * fp + h * up
                if np.linalg.norm(hips[side][t] - a) <= reach or extra == steps[-1]:
                    break
            new_heel, new_toe = foot_points(a[None], flat[None, :2], np.array([p]), lengths, side)
            ankle[t], heel[t], toe[t] = a, new_heel[0], new_toe[0]
            rolled += 1
        changed = [new - old for new, old in zip((ankle, heel, toe), feet[side])]
        for a, b in segments(~stance[side], 1):   # the swing starts from the rolled lift-off and ends in the rolled landing
            u = (np.arange(a, b) - a + 1) / (b - a + 1)
            for new, d in zip((ankle, heel, toe), changed):
                start = d[a - 1] if a > 0 else 0.0
                end = d[b] if b < len(d) else 0.0
                new[a:b] += start * (1 - u)[:, None] + end * u[:, None]
        out[side] = (ankle, heel, toe)
    return out, rolled


def leg_reach(lengths, side):
    """Hip-ankle distance with the knee bent KNEE_BEND (interior angle 180° - KNEE_BEND)."""
    l1, l2 = lengths[side + "Knee"], lengths[side + "Ankle"]
    return math.sqrt(l1 ** 2 + l2 ** 2 + 2 * l1 * l2 * math.cos(KNEE_BEND))


def _window(x, half, reduce):
    padded = np.pad(x, half, mode="edge")
    view = np.lib.stride_tricks.sliding_window_view(padded, 2 * half + 1)
    return reduce(view, axis=1)


def reach_drop(hips, ankles, lengths, half, stance=None):
    """How far (n,) the pelvis is lowered so every standing foot (stance: {side: (n,) bool}, all frames when None) is in reach of its
    hip with the knee bent. A steady part follows the deficit over the step (its 90th percentile over ±half frames, averaged), so single
    spikes do not lower a whole step; where a frame needs more, it dips there, eased over a few frames. In walking that dip falls into the
    double support, where the body is lowest anyway. A swing foot out of reach follows its leg."""
    need = np.zeros(len(next(iter(hips.values()))))
    for side in "lr":
        d = hips[side] - ankles[side]
        horizontal = np.linalg.norm(d[:, :2], axis=1)
        reach = leg_reach(lengths, side)
        short = d[:, 2] - np.sqrt(np.maximum(reach ** 2 - horizontal ** 2, 0.0))
        need = np.maximum(need, short if stance is None else np.where(stance[side], short, 0.0))
    need = np.clip(need, 0.0, MAX_DROP)
    if half < 1 or not need.any():
        return need
    steady = _window(_window(need, half, lambda v, axis: np.percentile(v, 90, axis=axis)), half, np.mean)
    rest = np.maximum(need - steady, 0.0)
    eased = gaussian_filter1d(_window(rest, DIP_EASE, np.max), DIP_EASE / 2, mode="nearest")
    return steady + np.maximum(eased, rest)
