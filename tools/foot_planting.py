#!/usr/bin/env python3
"""Hold standing feet on the ground (helper module for tools/pose_limits.py).

A foot that is planted stays in its place on the grass until it lifts off (no sliding); the leg is repositioned to
fit. Where the prior currently shows no gait (standing, creeping), the figure takes individual steps instead of gliding
over the grass with held feet or overstretching the leg.

  contacts:   frames in which a foot is standing (ankle low and slower than the body);
  stance:     contacts plus the stance the gait shows (027 US3): moving, the foot low and going back against the body;
  body_pace:  speed of the body, from which it follows whether the prior shows a gait;
  step_plan:  steps where no gait is visible;
  plant_feet: joints of a figure with held feet, including the slip measure before and after.
Axes: x, y horizontal, z up; positions relative to the pelvis.
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from pose_limits import CLEARANCE, DEG, I, dot  # noqa: E402
from scene_util import segments, unit  # noqa: E402

CONTACT_ON, CONTACT_OFF = 0.105, 0.14   # ankle height (m) below which a foot touches down or above which it lifts off
# A standing foot rests on the grass, a swinging one is about twice as fast as the body.
# Limits for the speed of the foot over the grass: share of the body speed plus a fixed amount (m/s).
SLOW_ON, SLOW_OFF = (0.5, 0.3), (0.9, 0.5)
MAX_SLIP = 0.4                         # m: a standing foot may deviate this far from its estimated position
STILL_PACE = 0.5                        # m/s: below this the prior shows no gait (tools/motion_clips.STANDING); individual steps there
STEP_REACH = 0.22                       # m: the body may move this far from a standing foot, then it steps after
STEP_TAKES = 0.35                       # s: duration of such a step
STEP_LIFT = 0.08                        # m: the foot lifts this high in doing so
MIN_CONTACT = 3                         # frames
STANCE_HIGH = 0.17                      # m: in a gait a standing ankle stays below this (on the toes about 11-15 cm)
STANCE_LEVEL = 0.04                     # m: ... and at most this far above the other ankle
STANCE_BACK = 0.25                      # share of the pace: a standing foot goes back against the body at least this fast (prior: 0.35-0.45)
REACH = 0.995                           # share of the leg length a held foot may ask for
FADE = 5                                # frames over which a correction fades out before and after touching down
POLE_NOISE = 0.01                       # m: a knee this near the line hip-ankle shows no sideways turn (nah-ki: >30° in 37 % of such legs)
POLE_SURE = 0.06                        # m: from this far off the line (knee bent about 15°) its turn counts fully (>30° in 2-4 %)


def _speed(xy, fps, span=1):
    v = np.zeros(len(xy))
    if len(xy) > 2 * span:
        v[span:-span] = np.linalg.norm(xy[2 * span:] - xy[:-2 * span], axis=1) * fps / (2 * span)
        v[:span], v[-span:] = v[span], v[-span - 1]
    return v


def contacts(ankle, body, fps):
    """Frames in which a foot is standing: ankle low and clearly slower than the body over the grass.

    ankle: (n, 3) in the pitch, body: (n, 2) ground position of the player."""
    foot, pace = _speed(ankle[:, :2], fps), _speed(body, fps, 3)
    on = (ankle[:, 2] < CONTACT_ON) & (foot < SLOW_ON[0] * pace + SLOW_ON[1])
    keep = (ankle[:, 2] < CONTACT_OFF) & (foot < SLOW_OFF[0] * pace + SLOW_OFF[1])
    state, out = False, np.zeros(len(ankle), bool)
    for t in range(len(ankle)):
        state = bool(on[t] or (state and keep[t]))
        out[t] = state
    for a, b in segments(~out, 1):  # close short dropouts of one or two frames in the middle of a stand
        if 0 < a and b < len(out) and b - a <= 2 and keep[a:b].all():
            out[a:b] = True
    return out


def stance(world, body, fps, side):
    """Frames in which one foot stands (027 US3): contacts, plus in a gait the frames in which the ankle is low (below STANCE_HIGH and not
    clearly above the other one) and goes back against the body. A gait stance foot rolls over heel and toes and the prior moves it at
    about 0.6 of the body speed, so contacts alone misses most stances; standing still, contacts alone decides.

    world: (n, 20, 3) in the pitch, body: (n, 2) ground position."""
    ankle, other = world[:, I[side + "Ankle"]], world[:, I[("r" if side == "l" else "l") + "Ankle"]]
    out = contacts(ankle, body, fps)
    n = len(body)
    if n < 3:
        return out
    pace = _speed(body, fps, 3)
    travel = np.zeros((n, 2))
    travel[1:-1] = body[2:] - body[:-2]
    travel[0], travel[-1] = travel[1], travel[-2]
    travel = unit(np.column_stack([travel, np.zeros(n)]))[:, :2]
    foot = np.gradient(ankle[:, :2], axis=0) * fps
    back = ((foot - travel * pace[:, None]) * travel).sum(axis=1) < -STANCE_BACK * pace
    low = (ankle[:, 2] < STANCE_HIGH) & (ankle[:, 2] <= other[:, 2] + STANCE_LEVEL)
    gait = (pace >= STILL_PACE) & low & back
    for a, b in segments(gait, 1):
        if b - a < MIN_CONTACT:
            gait[a:b] = False
    return out | gait


def reachable(world, side, target, lengths):
    """target (n, 3) moved up, not across, where the leg cannot reach it: a held foot keeps its place on the grass and the ankle rises as
    the foot rolls over heel or toes (the build then sets the lowest point on the grass). Too far ahead or behind even so, it comes nearer."""
    hip = world[:, I[side + "Hip"]]
    leg = REACH * (lengths[side + "Knee"] + lengths[side + "Ankle"])
    across = target[:, :2] - hip[:, :2]
    flat = np.linalg.norm(across, axis=1, keepdims=True)
    far = 0.8 * leg
    across = np.where(flat > far, across * far / np.maximum(flat, 1e-9), across)
    out = target.copy()
    out[:, :2] = hip[:, :2] + across
    out[:, 2] = np.maximum(target[:, 2], hip[:, 2] - np.sqrt(np.maximum(leg ** 2 - (across ** 2).sum(axis=1), 0)))
    return out


def _lock_intervals(xy, a, b, out):
    """Splits a piece of ground contact so that the foot has to be displaced at most MAX_SLIP per sub-piece."""
    if b - a < MIN_CONTACT:
        return
    mid = (a + b) // 2
    if np.linalg.norm(xy[a:b] - xy[mid], axis=1).max() <= MAX_SLIP:
        out.append((a, b, mid))
        return
    _lock_intervals(xy, a, mid - 1, out)
    _lock_intervals(xy, mid + 1, b, out)


def body_pace(positions, fps):
    """Speed (m/s) as in tools/pose_fit.heading_speed: measured over ±0.4 s and smoothed afterwards."""
    span = max(1, round(0.4 * fps))
    T = len(positions)
    out, smooth = np.zeros(T), 0.0
    for t in range(T):
        a, b = max(0, t - span), min(T - 1, t + span)
        v = np.linalg.norm(positions[b] - positions[a]) / max((b - a) / fps, 1e-9) if b > a else 0.0
        smooth += (min(v, 12.0) - smooth) * 0.3
        out[t] = smooth
    return out


def step_plan(natural, fps, still):
    """Steps when standing and creeping: where the prior shows no gait (still), the feet are fixed.
    If the body moves more than STEP_REACH from a foot, the figure lifts it and sets it down next to the
    spot where it belongs, slightly ahead in the direction of movement; only one foot at a time.

    natural: {side: (n, 2)} position of the ankles without holding. Returns: {side: (n, 2) position, (n,) lift}."""
    n = len(still)
    took = max(2, round(STEP_TAKES * fps))
    out = {side: (natural[side].copy(), np.zeros(n)) for side in "lr"}
    for a, b in segments(still, 2):
        plant = {side: natural[side][a].copy() for side in "lr"}
        swing = None                                     # (side, start, end, from, to)
        for t in range(a, b):
            if swing is None:
                error = {side: np.linalg.norm(natural[side][t] - plant[side]) for side in "lr"}
                side = max(error, key=error.get)
                if error[side] > STEP_REACH and t + 2 < b:
                    end = min(t + took, b - 1)
                    ahead = natural[side][min(end + took // 2, b - 1)]
                    swing = (side, t, end, plant[side].copy(), ahead.copy())
            for side in "lr":
                if swing is not None and swing[0] == side:
                    _, t0, t1, frm, to = swing
                    u = (t - t0) / max(t1 - t0, 1)
                    w = u * u * (3 - 2 * u)
                    out[side][0][t] = frm * (1 - w) + to * w
                    out[side][1][t] = STEP_LIFT * math.sin(math.pi * u)
                    if t >= t1:
                        plant[side] = to
                        swing = None
                else:
                    out[side][0][t] = plant[side]
    return out


def reach_leg(world, side, target, lengths):
    """Two-bone solve of one leg towards `target` (n, 3): new knee and ankle (n, 3) each, in the frame of `world` (n, 20, 3).

    The thigh and shin keep their lengths; a target out of reach gets the nearest reachable point on the line from the hip. The knee lies in
    front of the line hip-ankle (it bends only backwards), turned to the side as the pose's knee was, at most 45°, as far as the pose's knee
    shows a turn: within POLE_NOISE of the line hip-ankle the turn read is noise, from POLE_SURE on it counts fully."""
    hip, knee, ankle = I[side + "Hip"], I[side + "Knee"], I[side + "Ankle"]
    l1, l2 = lengths[side + "Knee"], lengths[side + "Ankle"]
    d = target - world[:, hip]
    dist = np.linalg.norm(d, axis=1, keepdims=True)
    original = world[:, ankle] - world[:, hip]
    original_norm = np.linalg.norm(original, axis=1, keepdims=True)
    fallback = np.where(original_norm > 1e-9, original / np.maximum(original_norm, 1e-9), np.array([0.0, 0.0, -1.0]))
    d = np.where(dist > 1e-9, d, fallback)
    dist = np.linalg.norm(d, axis=1, keepdims=True)
    dn = d / np.maximum(dist, 1e-9)
    reach = np.clip(dist, abs(l1 - l2) + 1e-3, l1 + l2 - 1e-3)
    along = (l1 ** 2 - l2 ** 2 + reach ** 2) / (2 * reach)
    side_len = np.sqrt(np.maximum(l1 ** 2 - along ** 2, 0))
    across = world[:, I["lHip"]] - world[:, I["rHip"]]
    across = unit(across - dot(across, dn) * dn)
    front = -np.cross(across, dn)
    pole = world[:, knee] - world[:, hip]
    original_pole = pole - dot(pole, fallback) * fallback
    off = np.linalg.norm(original_pole, axis=1, keepdims=True)
    pole = pole - dot(pole, dn) * dn
    turn = np.where(off > POLE_NOISE, np.arctan2(dot(pole, across), dot(pole, front)), 0.0)
    turn = np.clip(turn, -45 * DEG, 45 * DEG) * np.clip((off - POLE_NOISE) / (POLE_SURE - POLE_NOISE), 0, 1)
    pole = np.cos(turn) * front + np.sin(turn) * across
    return world[:, hip] + dn * along + pole * side_len, world[:, hip] + dn * reach


def plant_feet(joints, positions, fps, lengths, skip=None):
    """Holds standing feet in their place on the grass and positions the leg to fit (knee recomputed).

    Where the prior currently shows no gait (standing, creeping below 0.5 m/s), the figure takes individual
    steps (step_plan) instead of gliding over the grass with held feet or overstretching the leg.

    joints: (T, 20, 3) relative to the ground position, positions: (T, 2); skip: frames in which
    nothing is held (player on the ground). Returns: new joints and the
    mean slipping of standing feet before and after (m/s) plus the number of frames with ground contact."""
    out = joints.copy()
    before, after, count = 0.0, 0.0, 0
    for a, b in segments(~np.isnan(joints[:, 0, 0]) & ~np.isnan(positions[:, 0]), 4):
        world = joints[a:b].copy()
        world[:, :, :2] += positions[a:b, None]
        n = b - a
        still = body_pace(positions[a:b], fps) < STILL_PACE
        if skip is not None:
            still &= ~skip[a:b]
        offsets, lift, stands = {}, {}, {}
        for side in "lr":
            ankle = I[side + "Ankle"]
            stand = stance(world, positions[a:b], fps, side)
            if skip is not None:
                stand &= ~skip[a:b]
            intervals = []
            for s0, s1 in segments(stand & ~still, MIN_CONTACT):
                _lock_intervals(world[:, ankle, :2], s0, s1, intervals)
            offset = np.full((n, 2), np.nan)
            for s0, s1, mid in intervals:
                offset[s0:s1] = world[mid, ankle, :2] - world[s0:s1, ankle, :2]
            offsets[side], lift[side], stands[side] = offset, np.zeros(n), stand
        plan = step_plan({side: world[:, I[side + "Ankle"], :2] for side in "lr"}, fps, still)
        for side in "lr":
            ankle = I[side + "Ankle"]
            offset = offsets[side]
            offset[still] = plan[side][0][still] - world[still, ankle, :2]
            lift[side][still] = plan[side][1][still]
            stands[side] = (stands[side] & ~still) | (still & (plan[side][1] == 0))
            known = np.flatnonzero(~np.isnan(offset[:, 0]))
            if not len(known):          # never ground contact in this piece: the leg stays as it is
                offset[:] = 0.0
                continue
            for i, j in zip(known[:-1], known[1:]):  # swing phase: smoothly from one correction to the next
                if j - i > 1:
                    w = (np.arange(i + 1, j) - i) / (j - i)
                    w = (w * w * (3 - 2 * w))[:, None]
                    offset[i + 1:j] = offset[i] * (1 - w) + offset[j] * w
            first, last = known[0], known[-1]
            lead = np.clip((np.arange(first) - (first - FADE)) / FADE, 0, 1)[:, None]
            offset[:first] = offset[first] * lead
            tail = np.clip(((last + FADE) - np.arange(last + 1, n)) / FADE, 0, 1)[:, None]
            offset[last + 1:] = offset[last] * tail

        for side in "lr":
            knee, ankle = I[side + "Knee"], I[side + "Ankle"]
            target = world[:, ankle].copy()
            target[:, :2] += offsets[side]
            target[:, 2] += lift[side]
            new_knee, new_ankle = reach_leg(world, side, reachable(world, side, target, lengths), lengths)
            moved = new_ankle - world[:, ankle]

            stand = stands[side]
            both = stand[1:] & stand[:-1]  # consecutive frames in which the foot is standing

            def slip(points):
                return float((np.linalg.norm(points[1:, :2] - points[:-1, :2], axis=1) * fps)[both].sum())
            before += slip(world[:, ankle])
            after += slip(new_ankle)
            count += int(both.sum())
            for name in (side + "Ankle", side + "Heel", side + "Toe"):
                out[a:b, I[name]] = joints[a:b, I[name]] + moved
            out[a:b, knee] = new_knee - np.column_stack([positions[a:b], np.zeros(n)])
        low = (out[a:b, :, 2] - CLEARANCE).min(axis=1)
        out[a:b, :, 2] -= np.minimum(low, 0)[:, None]  # a stretched leg must not push anything below the grass
        if skip is not None:   # frames in skip are left alone: the ground sequence is its own template
            out[a:b][skip[a:b]] = joints[a:b][skip[a:b]]
    return out, before, after, count
