#!/usr/bin/env python3
"""Keeps poses within the range a human body allows (helper module).

A pose read from the video can show things that do not exist: knees that buckle
forwards, a trunk in the horizontal, arms that jump by 90° in one frame.
This module lets nothing like that through, whatever the measurement delivers:

  1. Joint limits per frame: trunk lean, hip, knee (bends only backwards, at most
     150°), shoulder girdle, upper arm, elbow, head.
  2. Fixed bone lengths per player.
  3. Time: each bone turns at most as fast as a human can, plus smoothing.
     Jumps from frame to frame disappear.
  4. Ground: no body part lies below the grass, the lowest point stands on it. That a foot that
     is planted stays in its place (no sliding) is handled by tools/foot_planting.py.

The limits are deliberately generous (athletes, slide tackles, shots). For players on the ground
(fouled, fallen, sitting) the limit on trunk lean is dropped; the body then lies
on the grass with its thickness. Whether a player is on the ground is not decided by this
module but by the measurement (tools/veo_scene.py: height and shape of the detected box).

Skeletons: H36M (17 joints, intermediate format) and MatchSpace (20 joints, synth_poses.NAMES).
Axes: x, y horizontal, z up; positions relative to the pelvis.
"""
import math
from pathlib import Path
import sys

import numpy as np
from scipy.signal import butter, filtfilt

sys.path.insert(0, str(Path(__file__).parent))
import joint_ranges  # noqa: E402
import motion_smoothing  # noqa: E402
import range_projection  # noqa: E402
from scene_util import convolve_same, segments, unit  # noqa: E402
from synth_poses import I, NAMES, ORDER, PARENT  # noqa: E402

# H36M: 0 pelvis, 1-3 right leg, 4-6 left leg, 7 spine, 8 chest, 9 neck/nose, 10 top of head,
# 11-13 left arm, 14-16 right arm
H_PARENT = [0, 0, 1, 2, 0, 4, 5, 0, 7, 8, 9, 8, 11, 12, 8, 14, 15]
# Highest turning speed per bone (rad/s) and cut-off frequency of the smoothing (Hz), by the joint at the end
SPEED = {"neck": (6, 3), "head": (10, 4), "nose": (10, 4), "Shoulder": (8, 3), "Elbow": (18, 5), "Wrist": (25, 6),
         "Hip": (6, 3), "Knee": (15, 5), "Ankle": (25, 6), "Heel": (30, 6), "Toe": (30, 6)}
DEG = math.pi / 180
# Trunk, pelvis and shoulders with a quality per frame (body-model readings): smoothing by trust instead of the fixed filter above
# (tools/motion_smoothing.py): highest turning speed (rad/s, the human limit instead of the calm 6-8), jerk of the motion model,
# measurement noise of a fully trusted reading (rad), single-frame jump threshold (rad). Research: specs/018-natural-motion/research.md R3.
# Jerk chosen on the demo scene (specs/018-natural-motion/checks.md): 2-6 Hz kept about 0.8, jitter above 6 Hz below 0.3 degrees.
BY_QUALITY = {"neck": (15, 1000.0, 0.035, 15 * math.pi / 180), "Hip": (15, 1000.0, 0.035, 15 * math.pi / 180),
              "Shoulder": (20, 1500.0, 0.045, 20 * math.pi / 180)}
MAX_LEAN = 35 * DEG
SHOULDER_DROOP = 18 * DEG   # shoulder joints lie slightly below the base of the neck
DROOP_RANGE = (SHOULDER_DROOP - 25 * DEG, SHOULDER_DROOP + 12 * DEG)   # shoulders raised (shrug) up to 25°, lowered up to 12° from the rest
# The skeleton keeps the base of the neck -> shoulder joint length fixed, so raising a shoulder widens the shoulders (a real shrug narrows them
# slightly): against the rest droop (frames without a reading hang at it) the shoulder width may change by at most this share, so that
# the drawn shoulder line stays a bone of fixed length within the 3 % of tools/check_motion.py whatever the player's mix of frames.
SHRUG_WIDTH = 0.012   # both ends together stay below 2.5 %, whichever the player usually uses
TABLE = joint_ranges.load()
SPINE_TWIST = next(e["max"] for e in TABLE["joints"] if (e["joint"], e["direction"]) == ("spine", "rotation")) * DEG
MAX_PELVIS_TILT = 20 * DEG  # the hip line may tilt this far against the plane square to the trunk (standing on one leg, hip drop in a feint: 5-15°)
# Body proportions as a share of the "chain" leg (hip-knee-ankle) plus trunk (hip line to shoulder line). The chain is what
# can be measured most reliably from the detected keypoints; the shares are measured on the keypoints of all
# players in a scene (spread between players about 0.01) and fit common body proportions
# (hip joint at a little over half the body height).
CHAIN_SHARE = 0.775       # chain as a share of body height (shoulder height minus ankle height)
SHARE = {"thigh": 0.311, "shank": 0.305, "torso": 0.387, "upperArm": 0.200, "foreArm": 0.170,
         "shoulderWidth": 0.225, "hipWidth": 0.155, "head": 0.151}   # head: head centre above the shoulder line


def dot(a, b):
    return (a * b).sum(axis=-1, keepdims=True)


def clamp_cone(d, axis, limit):
    """Rotates directions d towards the axis until the angle is at most limit."""
    c = np.clip(dot(d, axis), -1, 1)
    angle = np.arccos(c)
    perp = unit(d - c * axis)
    capped = np.minimum(angle, limit)
    return np.cos(capped) * axis + np.sin(capped) * perp


def rotate_to(v, a, b):
    """Rotates vectors v (..., 3) with the shortest rotation that takes the unit direction a to b."""
    axis = np.cross(a, b)
    sin = np.linalg.norm(axis, axis=-1, keepdims=True)
    k = axis / np.maximum(sin, 1e-9)
    cos = dot(a, b)
    turned = v * cos + np.cross(k, v) * sin + k * dot(k, v) * (1 - cos)
    return np.where(sin > 1e-6, turned, v)


def limit_leg(t, sk, left, up, fwd, out):
    """Thigh t and shank sk (n, 3) within the limits of hip and knee.

    Thigh: forwards up to 120°, backwards 30°, spreading out 50°, towards the middle 20° (out points away
    from the body). Knee: bends only backwards (0 to 150°); the bending plane may rotate by ±35°."""
    beta = np.clip(np.arcsin(np.clip(dot(t, out), -1, 1)), -20 * DEG, 50 * DEG)
    alpha = np.clip(np.arctan2(dot(t, fwd), -dot(t, up)), -30 * DEG, 120 * DEG)
    t2 = np.cos(beta) * (np.sin(alpha) * fwd - np.cos(alpha) * up) + np.sin(beta) * out
    a = unit(left - dot(left, t2) * t2)
    n = np.cross(a, t2)
    perp = sk - dot(sk, t2) * t2
    flex = np.minimum(np.arctan2(np.linalg.norm(perp, axis=1, keepdims=True), dot(sk, t2)), 150 * DEG)
    twist = np.clip(np.arctan2(dot(perp, a), dot(perp, n)), -35 * DEG, 35 * DEG)
    return t2, np.cos(flex) * t2 + np.sin(flex) * (np.cos(twist) * n + np.sin(twist) * a)


def limit_arm(u, w, out, chest, up):
    """Upper arm u and forearm w (n, 3): not across the body, not high behind the back, elbow at most 150°."""
    uo, uf, uu = dot(u, out), dot(u, chest), dot(u, up)
    uo = np.where((uo < -0.5) & (uf < 0.5), -0.5, uo)
    uu = np.where((uf < 0) & (uu > 0.2), 0.2, uu)
    uf = np.maximum(uf, -0.87)
    u2 = unit(uo * out + uf * chest + uu * up)
    return u2, clamp_cone(w, u2, 150 * DEG)


def limit_directions(d, max_lean=MAX_LEAN, freedom=None):
    """Joint limits for bone directions of the 20-joint skeleton (T, 20, 3); NaN rows are kept.

    freedom (T,) in [0, 1]: how far the frame may keep what only a body-model reading resolves (tools/scene_poses.py: 1 where the player
    was read, fading to 0 at the borders): the hip line's own tilt against the trunk up to MAX_PELVIS_TILT (hip drop) and the shoulders'
    droop as read (shrug). Elsewhere (default) the pelvis stays square to the trunk and the shoulders hang at SHOULDER_DROOP: keypoint fits
    and running patterns are not precise enough for these details and nothing is invented. The legs are limited in the trunk's frame.

    The joints' own ranges (hip, knee, ankle, shoulder turn, elbow, spine's bend, neck) come from the shared table
    (web/app/lib/scene/joint-ranges.json) through tools/range_projection.py; the trunk's lean, the pelvis, the shoulder girdle and the arm
    not reaching through the trunk stay here.

    Last step before building the figure: smoothing over time can violate limits again
    (thigh and trunk are each smoothed on their own). max_lean: number or per frame (T,)."""
    out = d.copy()
    ok = ~np.isnan(d[:, I["neck"], 0])
    if not ok.any():
        return out
    x = unit(d[ok])
    lean = np.broadcast_to(np.asarray(max_lean, float), (len(d),))[ok][:, None]
    free = np.zeros((int(ok.sum()), 1)) if freedom is None else np.clip(np.asarray(freedom, float), 0, 1)[ok][:, None]
    up = x[:, I["neck"]]
    target = clamp_cone(up, np.broadcast_to([0, 0, 1.0], up.shape), lean)
    x = rotate_to(x, up[:, None], target[:, None])
    up = target
    hips = unit(x[:, I["lHip"]] - x[:, I["rHip"]])
    left = unit(hips - dot(hips, up) * up)
    fwd = np.cross(left, up)
    tilt = free * np.clip(np.arcsin(np.clip(dot(hips, up), -1, 1)), -MAX_PELVIS_TILT, MAX_PELVIS_TILT)   # pelvis tilt of its own, within the human range
    line = np.cos(tilt) * left + np.sin(tilt) * up
    x[:, I["lHip"]], x[:, I["rHip"]] = line, -line
    line = unit(x[:, I["lShoulder"]] - x[:, I["rShoulder"]])
    twist = np.clip(np.arctan2(dot(line, fwd), dot(line, left)), -SPINE_TWIST, SPINE_TWIST)
    tilt = np.clip(np.arcsin(np.clip(dot(line, up), -1, 1)), -20 * DEG, 20 * DEG)
    line = np.cos(tilt) * (np.cos(twist) * left + np.sin(twist) * fwd) + np.sin(tilt) * up
    flat = unit(line - dot(line, up) * up)
    chest = np.cross(flat, up)
    chest_up = unit(up - dot(up, line) * line)   # up of the shoulder girdle: square to the shoulder line
    read = {side: np.clip(np.arcsin(np.clip(-dot(unit(x[:, I[side + "Shoulder"]]), chest_up), -1, 1)), *DROOP_RANGE) for side in "lr"}
    lowest = math.acos(min(1.0, math.cos(SHOULDER_DROOP) * (1 + SHRUG_WIDTH)))
    highest = math.acos(math.cos(SHOULDER_DROOP) * (1 - SHRUG_WIDTH))
    for side, sign in (("l", 1.0), ("r", -1.0)):
        # how far the shoulder joint hangs below the base of the neck, as read (a shrug raises it), within the human range and the fixed length
        droop = free * np.clip(read[side], lowest, highest) + (1 - free) * SHOULDER_DROOP
        below = chest_up   # the droop is measured against the chest's up, as the viewer's clavicle lift does
        x[:, I[side + "Shoulder"]] = unit(np.cos(droop) * sign * line - np.sin(droop) * below)
        elbow, wrist = I[side + "Elbow"], I[side + "Wrist"]
        x[:, elbow], x[:, wrist] = limit_arm(x[:, elbow], x[:, wrist], sign * flat, chest, up)
    full = np.zeros((len(x), 20, 3))
    full[:, 1:] = x[:, 1:]
    full = range_projection.project(full, TABLE)       # legs, feet, arms' turn, elbow, spine's bend and head: the range table
    out[ok] = full
    return out


def caps_only(freedom):
    """Freedom for the limiter passes after the first: the blend is applied once, later passes only enforce the caps.

    freedom (T,) in [0, 1] or None: 1 where the first pass kept a reading (its pelvis tilt and shoulder droop stay, capped), 0 where it
    did not (pelvis square to the trunk, shoulders at rest)."""
    return None if freedom is None else (np.asarray(freedom, float) > 0).astype(float)


def limit_joints(p, max_lean=MAX_LEAN):
    """Joint limits per frame for H36M poses (T, 17, 3). Returns: poses, counters of the interventions.

    max_lean: largest trunk lean from the vertical, a number or per frame (T, 1); for
    players on the ground π (no limit)."""
    lengths = np.linalg.norm(p - p[:, H_PARENT], axis=2, keepdims=True)
    stats = {}

    def changed(name, before, after):
        stats[name] = stats.get(name, 0) + int((np.arccos(np.clip(dot(unit(before), unit(after)), -1, 1)) > 3 * DEG).sum())

    # Trunk: at most MAX_LEAN from the vertical. The whole body is rotated along.
    up = unit(p[:, 8] - p[:, 0])
    z = np.broadcast_to([0, 0, 1.0], up.shape)
    target = clamp_cone(up, z, max_lean)
    changed("Trunk lean", up, target)
    axis = np.cross(up, target)
    s = np.linalg.norm(axis, axis=1, keepdims=True)
    k = axis / np.maximum(s, 1e-9)
    c = dot(up, target)
    p = np.where(s[:, None] > 1e-6,
                 p * c[:, None] + np.cross(k[:, None], p) * s[:, None] + k[:, None] * (k[:, None] * p).sum(-1, keepdims=True) * (1 - c[:, None]), p)

    up = unit(p[:, 8] - p[:, 0])
    left = p[:, 4] - p[:, 1]
    left = unit(left - dot(left, up) * up)
    fwd = np.cross(left, up)
    d = {j: unit(p[:, j] - p[:, H_PARENT[j]]) for j in range(1, 17)}

    # Pelvis: hip line across the trunk
    d[4], d[1] = left, -left
    # Spine: runs almost straight from the pelvis to the chest
    d[7] = clamp_cone(d[7], up, 20 * DEG)
    d[8] = clamp_cone(d[8], up, 20 * DEG)

    for hip, knee, ankle, out in ((4, 5, 6, left), (1, 2, 3, -left)):
        t2, s2 = limit_leg(d[knee], d[ankle], left, up, fwd, out)
        changed("Hip", d[knee], t2)
        changed("Knee", d[ankle], s2)
        d[knee], d[ankle] = t2, s2

    # Shoulder girdle: rotated at most 45° and tilted 20° against the pelvis
    line = unit(p[:, 11] - p[:, 14])
    twist = np.clip(np.arctan2(dot(line, fwd), dot(line, left)), -45 * DEG, 45 * DEG)
    tilt = np.clip(np.arcsin(np.clip(dot(line, up), -1, 1)), -20 * DEG, 20 * DEG)
    line2 = np.cos(tilt) * (np.cos(twist) * left + np.sin(twist) * fwd) + np.sin(tilt) * up
    changed("Shoulder girdle", line, line2)
    d[11], d[14] = line2, -line2
    flat = unit(line2 - dot(line2, up) * up)   # shoulder line without tilt: at right angles to trunk and chest
    chest = np.cross(flat, up)  # forwards out of the chest

    for elbow, wrist, out in ((12, 13, flat), (15, 16, -flat)):
        u2, w2 = limit_arm(d[elbow], d[wrist], out, chest, up)
        changed("Upper arm", d[elbow], u2)
        changed("Elbow", d[wrist], w2)
        d[elbow], d[wrist] = u2, w2

    # Neck and head: at most 45° from the trunk
    d9 = clamp_cone(d[9], up, 45 * DEG)
    d10 = clamp_cone(d[10], up, 45 * DEG)
    changed("Head", d[10], d10)
    d[9], d[10] = d9, d10

    out = np.zeros_like(p)
    for j in range(1, 17):
        out[:, j] = out[:, H_PARENT[j]] + d[j] * lengths[:, j]
    return out, stats


def bone_lengths(height):
    """Bone lengths of the 20-joint skeleton for a body height in metres."""
    chain = CHAIN_SHARE * height
    foot = height / 1.70
    shoulder = 0.5 * SHARE["shoulderWidth"] * chain / math.cos(SHOULDER_DROOP)   # base of neck -> shoulder joint
    drop = math.sin(SHOULDER_DROOP) * shoulder                                    # base of neck lies above the shoulder line
    hip = 0.5 * SHARE["hipWidth"] * chain
    return {"neck": SHARE["torso"] * chain + drop, "head": SHARE["head"] * chain - drop, "nose": 0.10 * foot,
            "lShoulder": shoulder, "rShoulder": shoulder, "lElbow": SHARE["upperArm"] * chain, "rElbow": SHARE["upperArm"] * chain,
            "lWrist": SHARE["foreArm"] * chain, "rWrist": SHARE["foreArm"] * chain, "lHip": hip, "rHip": hip,
            "lKnee": SHARE["thigh"] * chain, "rKnee": SHARE["thigh"] * chain, "lAnkle": SHARE["shank"] * chain, "rAnkle": SHARE["shank"] * chain,
            "lHeel": 0.092 * foot, "rHeel": 0.092 * foot, "lToe": 0.25 * foot, "rToe": 0.25 * foot}


def directions_from_h36m(p):
    """H36M poses (T, 17, 3) -> bone directions of the 20-joint skeleton (T, 20, 3); pelvis stays 0.

    Heels and toes are not measured by the 3D model. Upright, the feet point in the body's direction,
    with a raised foot the toe hangs downwards. On the ground they stand out at right angles from the
    shank, in the direction of the chest."""
    T = len(p)
    d = np.zeros((T, 20, 3))
    z = np.array([0, 0, 1.0])
    up = unit(p[:, 8] - p[:, 0])
    left = unit(p[:, 4] - p[:, 1])
    upright = up[:, 2:3] > 0.7
    chest = unit(np.cross(left, up))  # out of the chest
    fwd = np.where(upright, unit(np.cross(left, z)), chest)
    head_centre = (p[:, 9] + p[:, 10]) / 2
    d[:, I["neck"]] = up
    d[:, I["head"]] = unit(head_centre - p[:, 8])
    shoulders = unit(p[:, 11] - p[:, 14])
    face = np.where(upright, unit(np.cross(shoulders, z)), unit(np.cross(shoulders, up)))
    d[:, I["nose"]] = unit(face * 0.95 - np.where(upright, z, up) * 0.3)
    for side, sh, el, wr, hip, kn, an in (("l", 11, 12, 13, 4, 5, 6), ("r", 14, 15, 16, 1, 2, 3)):
        across = unit(p[:, sh] - p[:, 8])
        across = unit(across - dot(across, up) * up)
        d[:, I[side + "Shoulder"]] = unit(math.cos(SHOULDER_DROOP) * across - math.sin(SHOULDER_DROOP) * up)
        d[:, I[side + "Elbow"]] = unit(p[:, el] - p[:, sh])
        d[:, I[side + "Wrist"]] = unit(p[:, wr] - p[:, el])
        d[:, I[side + "Hip"]] = unit(p[:, hip] - p[:, 0])
        d[:, I[side + "Knee"]] = unit(p[:, kn] - p[:, hip])
        shank = unit(p[:, an] - p[:, kn])
        d[:, I[side + "Ankle"]] = shank
        # upright: the lower ankle stands, the higher foot hangs with its toe downwards
        lift = np.clip((p[:, an, 2] - np.minimum(p[:, 3, 2], p[:, 6, 2])) * 3.0, 0, 0.9)[:, None]
        toe_up = unit(np.cos(lift) * fwd - np.sin(lift) * z)
        sole_up = -unit(np.cross(np.cross(toe_up, z), toe_up))  # away from the sole, downwards
        # on the ground: foot at right angles to the shank
        toe_down = unit(chest - dot(chest, shank) * shank)
        toe = np.where(upright, toe_up, toe_down)
        sole = np.where(upright, sole_up, shank)
        d[:, I[side + "Heel"]] = unit(-0.65 * toe + 0.76 * sole)
        d[:, I[side + "Toe"]] = toe
    return d


BLEND_FRAMES = 7   # frames over which the smoothing by quality fades into the fixed filter where readings start or end


def fade(read):
    """Weight (T,) of frames with a reading: 1 inside a stretch of readings, falling to 0 over BLEND_FRAMES towards its borders, 0 without."""
    read = np.asarray(read, float)
    return np.clip(convolve_same(read, np.ones(BLEND_FRAMES) / BLEND_FRAMES) * 2 - 1, 0, 1) * read


def smooth_directions(d, fps, quality=None):
    """Limits the turning speed per bone and smooths; d: (T, 20, 3), NaN = player not present.

    quality (T,) in [0, 1] (trust in each frame's body reading, tools/motion_smoothing.py; 0 = no reading): trunk, pelvis and shoulders are
    then smoothed by it where there are readings (quick movement of clear readings stays, poor ones are smoothed hard); frames without a
    reading (running patterns, falls, gaps) keep the fixed filter, faded over BLEND_FRAMES at the borders. Without quality every bone
    gets the fixed filter."""
    out = _fixed_filter(d, fps)
    if quality is None or not (np.asarray(quality) > 0).any():
        return out
    q = np.nan_to_num(np.asarray(quality, float))
    weight = fade(q > 0)
    present = ~np.isnan(d[:, 1, 0])
    for a, b in segments(present, 1):
        if not (q[a:b] > 0).any():
            continue
        for name in ORDER:
            key = name if name in SPEED else name[1:]
            if key not in BY_QUALITY:
                continue
            j = I[name]
            rate, jerk, sigma0, jump = BY_QUALITY[key]
            y = motion_smoothing.smooth_direction(d[a:b, j], np.maximum(q[a:b], motion_smoothing.FLOOR), fps, jerk, sigma0, jump)
            y = motion_smoothing.cap_rate(y, rate / fps)
            w = weight[a:b, None]
            out[a:b, j] = unit(w * y + (1 - w) * out[a:b, j])
    return out


def _fixed_filter(d, fps):
    """The fixed filter: rate limit and Butterworth per bone (SPEED)."""
    out = d.copy()
    present = ~np.isnan(d[:, 1, 0])
    for a, b in segments(present, 1):
        for name in ORDER:
            j = I[name]
            key = name if name in SPEED else name[1:]
            max_step, cutoff = SPEED[key][0] / fps, SPEED[key][1]
            x = d[a:b, j]
            passes = []
            for seq in (x, x[::-1]):
                y = seq.copy()
                for t in range(1, len(y)):
                    c = float(np.clip(y[t - 1] @ seq[t], -1, 1))
                    angle = math.acos(c)
                    if angle > max_step:
                        perp = unit(seq[t] - c * y[t - 1])
                        y[t] = math.cos(max_step) * y[t - 1] + math.sin(max_step) * perp
                    else:
                        y[t] = seq[t]
                passes.append(y)
            y = unit(passes[0] + passes[1][::-1])
            if b - a > 12:
                bb, aa = butter(2, min(0.99, cutoff / (fps / 2)))
                y = unit(filtfilt(bb, aa, y, axis=0))
            out[a:b, j] = y
    return out


# Distance of the joint centre from the grass when the body part rests on it (half the thickness); foot: sole.
CLEARANCE = np.array([{"pelvis": 0.11, "neck": 0.11, "head": 0.11, "nose": 0.03, "Shoulder": 0.07, "Elbow": 0.045, "Wrist": 0.04,
                       "Hip": 0.09, "Knee": 0.06, "Ankle": 0.07, "Heel": 0.0, "Toe": 0.0}[n if n in ("pelvis", "neck", "head", "nose") else n[1:]]
                      for n in NAMES])


def build(d, lengths):
    """Bone directions (T, 20, 3) and lengths -> joint positions relative to the ground point below the pelvis.

    The lowest point of the body rests on the grass: standing, the sole; on the ground, back,
    pelvis, knee or whatever else is at the bottom, each with half the thickness of the body part."""
    T = len(d)
    p = np.zeros((T, 20, 3))
    for name in ORDER:
        p[:, I[name]] = p[:, I[PARENT[name]]] + d[:, I[name]] * lengths[name]
    p[:, :, 2] -= (p[:, :, 2] - CLEARANCE).min(axis=1)[:, None]
    p[np.isnan(d[:, 1, 0])] = np.nan
    return p


def limit_turn(d, fps, fastest=540 * DEG):
    """Limits how fast the body turns about the vertical axis (rad/s); d: (T, 20, 3), NaN = not present.

    Facing directions derived from a path jump when the player is almost standing. The rotation of the
    pelvis is limited forwards and backwards and the whole body is rotated along."""
    out = d.copy()
    for a, b in segments(~np.isnan(d[:, 1, 0]), 3):
        left = d[a:b, I["lHip"]] - d[a:b, I["rHip"]]
        yaw = np.unwrap(np.arctan2(left[:, 1], left[:, 0]))
        step = fastest / fps
        passes = []
        for seq in (yaw, yaw[::-1]):
            y = seq.copy()
            for t in range(1, len(y)):
                y[t] = y[t - 1] + min(max(seq[t] - y[t - 1], -step), step)
            passes.append(y)
        turn = (passes[0] + passes[1][::-1]) / 2 - yaw
        c, s = np.cos(turn)[:, None], np.sin(turn)[:, None]
        x, y = out[a:b, :, 0].copy(), out[a:b, :, 1].copy()
        out[a:b, :, 0], out[a:b, :, 1] = c * x - s * y, s * x + c * y
    return out


def directions_of(joints):
    """Bone directions (T, 20, 3) from joint positions (T, 20, 3); pelvis stays 0."""
    d = np.zeros_like(joints)
    for name in ORDER:
        d[:, I[name]] = unit(joints[:, I[name]] - joints[:, I[PARENT[name]]])
    d[np.isnan(joints[:, 1, 0])] = np.nan
    return d


def balance_depth(d, lengths, positions, eye, fps, skip=None, rounds=3):
    """Brings the figure into balance along the camera's viewing direction.

    How far a player leans towards or away from the camera, a camera cannot see. The
    lean in this direction is therefore chosen so that the player does not fall over: the centre of mass lies on
    average over the standing feet, shifted by what acceleration and cornering demand.
    To do so every joint is shifted along the viewing direction, the further the higher it is (shear): the
    feet stay where they are, and both on the ground; the ground point below the pelvis moves along.
    d: (T, 20, 3), positions: (T, 2), eye: camera position, skip: frames without intervention (player on the ground).
    Without a camera position (eye None: pose generated only from the path, nothing measured) the balance is
    corrected in every direction. Returns: new directions and new ground points."""
    import check_motion
    out, positions = d.copy(), positions.copy()
    ok = ~np.isnan(d[:, 1, 0]) & ~np.isnan(positions[:, 0])
    if ok.sum() < 8:
        return out, positions
    names = {n: i for i, n in enumerate(NAMES)}
    view = unit(np.nan_to_num(positions) - np.asarray(eye, float)[:2]) if eye is not None else None
    bb, aa = butter(2, min(0.99, 1.5 / (fps / 2)))
    for _ in range(rounds):
        joints = build(out, lengths)
        with np.errstate(invalid="ignore"):
            _, off = check_motion.balance(joints[:, None], names, np.where(ok[:, None], positions, np.nan)[:, None], fps)
        error = off[:, 0] if view is None else (off[:, 0] * view).sum(axis=1, keepdims=True) * view
        slope = -error / np.maximum(joints[:, I["pelvis"], 2:3], 0.4)                    # shift per metre of height (T, 2)
        slope = np.where(np.isnan(slope) | ~ok[:, None], 0.0, slope)
        slope *= np.minimum(1.0, 0.4 / np.maximum(np.linalg.norm(slope, axis=1, keepdims=True), 1e-9))
        if skip is not None:
            slope[skip] = 0.0
        if len(slope) > 12:
            slope = filtfilt(bb, aa, slope, axis=0)
        height = np.maximum(joints[:, :, 2] - 0.07, 0.0)                                 # from ankle height
        joints[:, :, :2] += height[:, :, None] * slope[:, None, :]
        feet = [I[n] for n in NAMES if n.endswith(("Heel", "Toe"))]
        fresh = directions_of(joints)
        fresh[:, feet] = out[:, feet]                                                    # feet stay flat
        out = np.where(ok[:, None, None], fresh, out)
        positions[ok] += (slope * height[:, I["pelvis"], None])[ok]                      # pelvis moves, feet stay in the pitch
    return out, positions
