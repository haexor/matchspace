#!/usr/bin/env python3
"""Movement of a player who goes down, lies on the ground and gets up again.

From a single viewpoint and at about 55 pixels of body height, the joints of a player lying
down cannot be read off individually: what came out were twisted, impossible poses. What can be
measured reliably, however, is how high the body still rises (height of the box relative to body height) and
when it is lying. From this a sequence of fixed, possible poses is built here:

    falling:    upright -> bent forward -> on hands and knees -> face down
    lying:      face down -> on the side, legs drawn up
    getting up: on the side -> sitting, propped on the hands -> sitting -> kneeling/crouching -> bent forward -> upright

Which pose applies is determined by the measured height; the poses are blended into each other. The fall
goes in the running direction. This is a plausible depiction, not a joint-accurate measurement.

Coordinates of the templates: x forward (falling direction, towards the head when lying), y left, z up.
"""
import math

import numpy as np

import pose_limits
from pose_limits import I, NAMES, unit

UPRIGHT = 1.0   # height as a share of body height from which the measured pose applies


def _template(up, left, limbs, planted=()):
    """Builds bone directions (20, 3) from the torso axis, left vector and the directions of the limbs.

    limbs: lKnee, lAnkle, rKnee, rAnkle, lElbow, lWrist, rElbow, rWrist, head. planted: sides ("l", "r")
    whose foot stands flat on the grass; otherwise the foot sticks out at a right angle from the lower leg."""
    up, left = unit(np.array(up, float)), np.array(left, float)
    left = unit(left - (left @ up) * up)
    chest = np.cross(left, up)
    d = np.zeros((20, 3))
    d[I["neck"]] = up
    d[I["lHip"]], d[I["rHip"]] = left, -left
    d[I["lShoulder"]], d[I["rShoulder"]] = left, -left
    for name, v in limbs.items():
        d[I[name]] = unit(np.array(v, float))
    d[I["nose"]] = unit(0.95 * chest - 0.3 * d[I["head"]])
    for side in "lr":
        shank = d[I[side + "Ankle"]]
        ahead = np.array([1.0, 0, 0]) if side in planted else chest
        toe = unit(ahead - (ahead @ shank) * shank) if side not in planted else np.array([1.0, 0, 0])
        d[I[side + "Toe"]] = toe
        d[I[side + "Heel"]] = unit(-0.65 * toe + 0.76 * (np.array([0, 0, -1.0]) if side in planted else shank))
    return pose_limits.limit_directions(d[None], math.pi)[0]


Y = np.array([0, 1.0, 0])
BENT = _template((0.5, 0, 0.87), Y, {
    "head": (0.64, 0, 0.77), "lKnee": (0.17, 0.09, -0.98), "lAnkle": (-0.17, 0, -0.98), "rKnee": (0.17, -0.09, -0.98), "rAnkle": (-0.17, 0, -0.98),
    "lElbow": (0.25, 0.15, -0.96), "lWrist": (0.5, 0, -0.87), "rElbow": (0.25, -0.15, -0.96), "rWrist": (0.5, 0, -0.87)}, planted="lr")
CROUCH = _template((0.42, 0, 0.91), Y, {
    "head": (0.5, 0, 0.87), "lKnee": (0.97, 0.17, -0.17), "lAnkle": (-0.26, 0, -0.97), "rKnee": (0.17, -0.1, -0.98), "rAnkle": (-0.98, 0, -0.17),
    "lElbow": (0.34, 0.2, -0.92), "lWrist": (0.64, 0, -0.77), "rElbow": (0.34, -0.2, -0.92), "rWrist": (0.64, 0, -0.77)}, planted="l")
SIT = _template((0.09, 0, 1.0), Y, {
    "head": (0.17, 0, 0.98), "lKnee": (0.77, 0.17, 0.62), "lAnkle": (0.5, 0, -0.87), "rKnee": (0.77, -0.17, 0.62), "rAnkle": (0.5, 0, -0.87),
    "lElbow": (-0.34, 0.26, -0.9), "lWrist": (-0.17, 0.1, -0.98), "rElbow": (-0.34, -0.26, -0.9), "rWrist": (-0.17, -0.1, -0.98)}, planted="lr")
PROPPED = _template((-0.6, 0, 0.8), Y, {   # sitting, upper body leaning back, propped on the hands
    "head": (-0.35, 0, 0.94), "lKnee": (0.94, 0.15, 0.3), "lAnkle": (0.9, 0.05, -0.43), "rKnee": (0.97, -0.12, 0.2), "rAnkle": (0.92, -0.05, -0.38),
    "lElbow": (-0.45, 0.35, -0.82), "lWrist": (-0.3, 0.15, -0.94), "rElbow": (-0.45, -0.35, -0.82), "rWrist": (-0.3, -0.15, -0.94)}, planted="lr")
ALL_FOURS = _template((0.97, 0, 0.24), Y, {
    "head": (0.87, 0, 0.5), "lKnee": (0.1, 0.1, -0.99), "lAnkle": (-0.98, 0, -0.17), "rKnee": (0.1, -0.1, -0.99), "rAnkle": (-0.98, 0, -0.17),
    "lElbow": (0.1, 0.1, -0.99), "lWrist": (0.05, 0, -1.0), "rElbow": (0.1, -0.1, -0.99), "rWrist": (0.05, 0, -1.0)})
PRONE = _template((1.0, 0, 0.03), Y, {
    "head": (0.98, 0, 0.2), "lKnee": (-1.0, 0.09, 0), "lAnkle": (-1.0, 0, 0.03), "rKnee": (-1.0, -0.09, 0), "rAnkle": (-1.0, 0, 0.03),
    "lElbow": (0.34, 0.94, 0), "lWrist": (0.94, -0.34, 0), "rElbow": (0.34, -0.94, 0), "rWrist": (0.94, 0.34, 0)})
SIDE = _template((1.0, 0, 0.03), (0, 0, -1.0), {   # on the left side, face towards -y
    "head": (1.0, -0.1, 0.05), "lKnee": (-0.5, -0.87, 0), "lAnkle": (-0.94, 0.34, 0), "rKnee": (-0.64, -0.77, 0.05), "rAnkle": (-0.9, 0.42, 0.05),
    "lElbow": (0.3, -0.95, -0.05), "lWrist": (0.9, -0.4, 0), "rElbow": (-0.3, -0.9, 0.3), "rWrist": (0.5, -0.8, -0.3)})

# Chains of (height of the pose as a share of body height, pose)
FALL = ((0.93, BENT), (0.58, ALL_FOURS), (0.21, PRONE))               # from top to bottom
RISE = ((0.33, SIDE), (0.52, PROPPED), (0.63, SIT), (0.83, CROUCH), (0.93, BENT))      # from bottom to top
TOP = 0.93                            # above this it passes into the measured pose
EDGE = 0.3                            # s: transition at the start and end of the ground phase
ROLL_AFTER, ROLL_TAKES = 0.2, 0.7     # s: this long after the impact the roll onto the side begins, this long it takes
FALL_TAKES, RISE_TAKES = 0.5, 0.8     # s: at the latest this shortly before lying he falls, this long before the end he gets up
RISE_RATE = 0.9                       # share of body height per second by which a player can straighten up at most
SIT_UP, SIT_FRAMES, MIN_LIE = 0.45, 4, 0.3   # from this height, this many measured frames in a row, at the earliest this long after the impact: he is sitting


def smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def mix(a, b, w):
    """Blends bone directions (..., 20, 3); w between 0 (a) and 1 (b)."""
    w = np.asarray(w, float)[..., None, None]
    out = unit((1 - w) * a + w * b)
    out[..., I["pelvis"], :] = 0
    return out


def turn(d, yaw):
    """Rotates bone directions (20, 3) about the vertical axis."""
    c, s = math.cos(yaw), math.sin(yaw)
    return d @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1.0]])


def _along(chain, h):
    """Pose for height h on a chain of (height, pose); outside the chain the end applies."""
    heights = [k[0] for k in chain]
    order = np.argsort(heights)
    heights, poses = [heights[i] for i in order], [chain[i][1] for i in order]
    if h <= heights[0]:
        return poses[0]
    if h >= heights[-1]:
        return poses[-1]
    k = int(np.searchsorted(heights, h)) - 1
    return mix(poses[k], poses[k + 1], smoothstep((h - heights[k]) / (heights[k + 1] - heights[k])))


def facing(d):
    """Facing direction of a pose (20, 3) as an angle about the vertical axis."""
    left = d[I["lHip"]] - d[I["rHip"]]
    return math.atan2(-left[0], left[1])


def sequence(d, share, lying, floor, heading, fps):
    """Replaces the pose in the ground phases with the sequence falling, lying, getting up.

    d: (T, 20, 3) measured or natural pose (applies above the ground phases and at their edges),
    share: (T,) height of the body as a share of body height (NaN where unknown), lying: (T,) player is lying,
    floor: (T,) ground phase (includes lying together with falling and getting up), heading: (T, 2) running direction."""
    out = d.copy()
    edges = np.flatnonzero(np.diff(np.concatenate([[0], floor.astype(int), [0]])))
    for a, b in zip(edges[::2], edges[1::2]):
        core = np.flatnonzero(lying[a:b])
        if not len(core) or np.isnan(d[a:b, 1, 0]).all():
            continue
        c, e = a + core[0], a + core[-1] + 1
        h = share[a:b].copy()
        known = ~np.isnan(h)
        # Lying ends as soon as the body is back at sitting height for a few frames; individual later
        # "lying" findings of the box (occlusion, blur) would otherwise keep him on the ground while he is already getting up.
        up = np.flatnonzero(known & (h >= SIT_UP))
        for k in up[up >= c - a + int(MIN_LIE * fps)]:
            later = h[k:][known[k:]][:SIT_FRAMES]
            if len(later) >= SIT_FRAMES and (later >= SIT_UP).all():
                e = min(e, a + k)
                break
        h = np.interp(np.arange(b - a), np.flatnonzero(known), h[known]) if known.any() else np.full(b - a, 0.3)
        before = max(a, c - int(0.4 * fps))
        way = heading[before] if not np.isnan(heading[before, 0]) else np.array([1.0, 0.0])
        yaw_down = math.atan2(way[1], way[0])
        yaw_up = facing(d[b - 1]) if b < len(d) and not np.isnan(d[b - 1, 1, 0]) else yaw_down
        swing = (yaw_up - yaw_down + math.pi) % (2 * math.pi) - math.pi
        roll_end, last = None, 0.0
        for t in range(a, b):
            if np.isnan(d[t, 1, 0]):
                continue
            if t < c:      # falling: the height only decreases, and at the latest FALL_TAKES before lying it goes downwards
                height = min(h[:t - a + 1].min(), 0.21 + (c - t) / (FALL_TAKES * fps) * 0.8)
                pose, yaw = _along(FALL, height), yaw_down
            elif t < e:    # lying: first face down, then onto the side
                roll = smoothstep(((t - c) / fps - ROLL_AFTER) / ROLL_TAKES)
                pose, yaw, height = mix(PRONE, SIDE, roll), yaw_down, 0.0
                roll_end = pose
            else:          # getting up: the height only increases, at most with RISE_RATE, and RISE_TAKES before the end of the phase he is standing
                height = h[t - a:].min()
                if b < len(d):
                    height = max(height, 1.0 - (b - t) / (RISE_TAKES * fps) * 0.67)
                height = min(height, last + RISE_RATE / fps)
                rise = ((RISE[0][0], roll_end if roll_end is not None else SIDE),) + RISE[1:]
                pose = _along(rise, height)
                yaw = yaw_down + swing * smoothstep((t - e) / max(b - e, 1))
            last = height
            pose = turn(pose, yaw)
            # above the bent-forward pose and at the edges of the ground phase it passes into the measured one
            measured = smoothstep((height - TOP) / (UPRIGHT - TOP))
            if a > 0:
                measured = max(measured, 1 - smoothstep((t - a) / (EDGE * fps)))
            if b < len(d):
                measured = max(measured, 1 - smoothstep((b - 1 - t) / (EDGE * fps)))
            out[t] = mix(pose, d[t], measured) if measured > 0 else pose
    return out


if __name__ == "__main__":   # check image of the templates: each pose from the side and from the front
    import sys

    import cv2
    lengths = pose_limits.bone_lengths(1.55)
    names = ("BENT", "CROUCH", "SIT", "PROPPED", "ALL_FOURS", "PRONE", "SIDE")
    tiles = []
    for name in names:
        joints = pose_limits.build(globals()[name][None], lengths)[0]
        row = []
        for label, ax, sign in (("side", 0, 1), ("front", 1, -1), ("top", None, 1)):
            img = np.full((220, 260, 3), 40, np.uint8)
            def pt(k, ax=ax, sign=sign):
                u, v = (joints[k, 0], joints[k, 1]) if ax is None else (sign * joints[k, ax], joints[k, 2])
                return (int(130 + u * 110), int((110 if ax is None else 205) - v * 110))
            for child in pose_limits.ORDER:
                colour = (80, 200, 255) if child.startswith("l") else (255, 200, 80) if child.startswith("r") else (230, 230, 230)
                cv2.line(img, pt(I[pose_limits.PARENT[child]]), pt(I[child]), colour, 2, cv2.LINE_AA)
            cv2.circle(img, pt(I["head"]), 7, (200, 200, 200), -1)
            cv2.circle(img, pt(I["nose"]), 2, (0, 0, 255), -1)
            cv2.putText(img, f"{name} {label}", (4, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
            row.append(img)
        tiles.append(np.hstack(row))
        print(name, "height", round(float(joints[:, 2].max() + 0.1) / 1.55, 2), "lowest joint", NAMES[int(joints[:, 2].argmin())])
    cv2.imwrite(sys.argv[1], np.vstack(tiles))
