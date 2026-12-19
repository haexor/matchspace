#!/usr/bin/env python3
"""Fits a skeleton to a player's 2D keypoints so that it matches the video from the camera's view (helper module).

What a camera measures is the position of the joints in the image. It does not measure the depth of the pose.
So for each player a motion is searched that

  1. lies on the detected keypoints in the image (weighted by their confidence),
  2. follows a natural motion in everything the image leaves open: standing, walking or
     running to match the player's speed and direction (tools/motion_clips.py), in time with the
     steps visible in the video,
  3. has fixed bone lengths, keeps to simple joint limits and changes smoothly over time.

Where a player is occluded or joints are not detected, the natural motion keeps running
in time. Gaps are bridged this way from both sides, instead of joining joints with straight
lines.

Axes: x, y horizontal (pitch), z up. Joints: the first 16 of synth_poses.NAMES (without heels
and toes, which the image does not provide).
"""
import math
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).parent))
import motion_clips  # noqa: E402
import pose_limits  # noqa: E402
import frame_camera  # noqa: E402
import scene_util  # noqa: E402
import veo_camera  # noqa: E402
from synth_poses import I, NAMES  # noqa: E402

FIT = NAMES[:16]
# COCO point per joint (head centre and nose handled separately)
COCO = {"lShoulder": 5, "rShoulder": 6, "lElbow": 7, "rElbow": 8, "lWrist": 9, "rWrist": 10,
        "lHip": 11, "rHip": 12, "lKnee": 13, "rKnee": 14, "lAnkle": 15, "rAnkle": 16}
JOINT_WEIGHT = {"head": 0.8, "nose": 0.4, "lWrist": 0.7, "rWrist": 0.7, "lElbow": 0.9, "rElbow": 0.9}
MIN_CONF = 0.3          # below this a keypoint counts as not detected
REF_HEIGHT = 0.9        # height above the grass around which the camera image is linearised
DROOP = pose_limits.SHOULDER_DROOP
PHASES = 32             # sample points of the step phase when searching for the cadence
ITERATIONS = 400
DEPTH_STIFFNESS = 4.0   # weight with which the depth of the pose is tied to the natural motion
SMOOTHNESS = 150.0      # weight with which the deviation from the natural motion must change smoothly over time


def linearize(cam, lens, pos, frames=None):
    """Local mapping pitch -> image per time step: pixel = ref + A · (point - (pos, REF_HEIGHT)).

    lens: (T,) lens number or NaN; pos: (T, 2); frames: (T,) video frame per time step, needed for a moving broadcast camera
    (tools/frame_camera.py). Returns: ref (T, 2), A (T, 2, 3); NaN without a lens."""
    T = len(pos)
    ref, A = np.full((T, 2), np.nan), np.full((T, 2, 3), np.nan)
    frames = np.zeros(T, int) if frames is None else np.asarray(frames)
    step = 0.3
    for li, name in enumerate(frame_camera.lens_names(cam)):
        idx = np.flatnonzero((lens == li) & ~np.isnan(pos[:, 0]))
        for view, part in frame_camera.groups(cam, frames[idx]) if len(idx) else ():
            m = idx[part]
            base = np.column_stack([pos[m], np.full(len(m), REF_HEIGHT)])
            ref[m] = veo_camera.project(view, name, base)
            for axis in range(3):
                e = np.zeros(3)
                e[axis] = step
                A[m, :, axis] = (veo_camera.project(view, name, base + e) - veo_camera.project(view, name, base - e)) / (2 * step)
    return ref, A


def targets(kp):
    """COCO points (T, 17, 3) -> target points (T, 16, 2) and weights (T, 16) for the joints in FIT."""
    T = len(kp)
    xy, w = np.zeros((T, 16, 2)), np.zeros((T, 16))
    conf = np.nan_to_num(kp[:, :, 2])
    pts = np.nan_to_num(kp[:, :, :2])
    for name, c in COCO.items():
        j = I[name]
        xy[:, j], w[:, j] = pts[:, c], np.where(conf[:, c] >= MIN_CONF, conf[:, c], 0.0) * JOINT_WEIGHT.get(name, 1.0)
    # Head centre: between the ears; otherwise the mean of the detected points on the face
    ears = (conf[:, 3] >= MIN_CONF) & (conf[:, 4] >= MIN_CONF)
    face = np.where(conf[:, :5] >= MIN_CONF, conf[:, :5], 0.0)
    centre = (pts[:, :5] * face[:, :, None]).sum(axis=1) / np.maximum(face.sum(axis=1, keepdims=True), 1e-9)
    xy[:, I["head"]] = np.where(ears[:, None], (pts[:, 3] + pts[:, 4]) / 2, centre)
    w[:, I["head"]] = np.where(ears, (conf[:, 3] + conf[:, 4]) / 2, np.where(face.sum(axis=1) > 0, 0.5 * face.max(axis=1), 0.0)) * JOINT_WEIGHT["head"]
    xy[:, I["nose"]], w[:, I["nose"]] = pts[:, 0], np.where(ears & (conf[:, 0] >= MIN_CONF), conf[:, 0], 0.0) * JOINT_WEIGHT["nose"]
    return xy, w


def heading_speed(positions, ball, fps):
    """Heading (rad), smoothed speed (m/s) and velocity per frame; when standing, the heading points towards the ball."""
    T = len(positions)
    heading, speed, velocity = np.zeros(T), np.zeros(T), np.zeros((T, 2))
    span = max(1, round(0.4 * fps))   # the measured path jitters; measured over a shorter span a standing player "runs"
    h, smooth = None, 0.0
    for t in range(T):
        if np.isnan(positions[t, 0]):
            h, smooth = None, 0.0
            continue
        a, b = positions[max(0, t - span)], positions[min(T - 1, t + span)]
        v = np.zeros(2)
        if not np.isnan(a[0]) and not np.isnan(b[0]):
            v = (b - a) / ((min(T - 1, t + span) - max(0, t - span)) / fps)
        s = float(np.linalg.norm(v))
        if s > 12:
            v, s = np.zeros(2), 0.0
        smooth += (s - smooth) * 0.3
        target = None
        if s > 0.8:
            target = math.atan2(v[1], v[0])
        elif ball is not None and not np.isnan(ball[t, 0]) and np.linalg.norm(ball[t] - positions[t]) > 0.5:
            target = math.atan2(ball[t, 1] - positions[t, 1], ball[t, 0] - positions[t, 0])
        if h is None:
            h = target or 0.0
        elif target is not None:
            diff = target - h
            h += math.atan2(math.sin(diff), math.cos(diff)) * 0.2
        heading[t], speed[t], velocity[t] = h, smooth, v
    return heading, speed, velocity


def _turn(d, angle):
    """Rotates directions (T, ..., 3) about the vertical axis per time step."""
    c, s = np.cos(angle), np.sin(angle)
    shape = (-1,) + (1,) * (d.ndim - 2)
    c, s = c.reshape(shape), s.reshape(shape)
    return np.stack([d[..., 0] * c - d[..., 1] * s, d[..., 0] * s + d[..., 1] * c, d[..., 2]], axis=-1)


def phase_path(cost, steps, present):
    """Best sequence of phase indices (T,) for the observation costs (T, PHASES): from frame to frame the phase should advance by the cadence
    (steps, in indices per frame). Each run of present frames is solved on its own and traced back from its own best end."""
    T = len(cost)
    offsets = np.arange(PHASES)[None, :] - np.arange(PHASES)[:, None]     # [from, to]
    total_cost = cost[0].copy() if present[0] else np.zeros(PHASES)
    back = np.zeros((T, PHASES), int)
    ends = {}                                                             # last frame of a run -> its best phase
    for t in range(1, T):
        if not present[t] or not present[t - 1]:
            if present[t - 1]:
                ends[t - 1] = int(total_cost.argmin())
            total_cost = cost[t].copy() if present[t] else np.zeros(PHASES)
            continue
        delta = (offsets - steps[t] + PHASES / 2) % PHASES - PHASES / 2
        trans = (delta / (0.35 * abs(steps[t]) + 0.25)) ** 2
        through = total_cost[:, None] + trans
        back[t] = through.argmin(axis=0)
        total_cost = through.min(axis=0) + cost[t]
    if present[T - 1]:
        ends[T - 1] = int(total_cost.argmin())
    path = np.zeros(T, int)
    k = 0
    for t in range(T - 1, -1, -1):
        k = ends.get(t, k)
        path[t] = k
        if t and present[t] and present[t - 1]:
            k = back[t, k]
    return path


def natural_motion(positions, ball, fps, lengths, xy=None, weight=None, A=None, start_phase=0.0):
    """Natural motion along a player's path as bone directions (T, 20, 3); NaN without a position.

    With keypoints (xy, weight from targets(), A from linearize()) two things are read from the image:
    whether the player is running backwards (the left and right sides of the body appear swapped) and
    which step phase they are in. The phase runs at the step frequency that matches the speed and
    is locked onto the image wherever legs are visible; it keeps running through gaps.
    Returns: directions, mask "running backwards"."""
    clips = motion_clips.load()
    T = len(positions)
    present = ~np.isnan(positions[:, 0])
    heading, speed, _ = heading_speed(positions, ball, fps)
    backwards = np.zeros(T, bool)
    seen = xy is not None and weight is not None and np.isfinite(A).any()
    if seen:
        # Backwards? The line from the right to the left shoulder (and hip) in the image against the expectation when
        # facing the running direction. Usable only if the player is not exactly sideways to the camera.
        Ah = np.nan_to_num(A[:, :, :2])
        left = np.column_stack([-np.sin(heading), np.cos(heading)])
        expect = np.einsum("tij,tj->ti", Ah, left)                      # image vector per metre to the left
        size = np.linalg.norm(expect, axis=1)
        widest = np.maximum(np.linalg.norm(Ah[:, :, 0], axis=1), np.linalg.norm(Ah[:, :, 1], axis=1))
        evidence, trust = np.zeros(T), np.zeros(T)
        for a, b, half in (("lShoulder", "rShoulder", lengths["lShoulder"]), ("lHip", "rHip", lengths["lHip"])):
            w = np.minimum(weight[:, I[a]], weight[:, I[b]]) * (size > 0.7 * widest)
            seen_width = ((xy[:, I[a]] - xy[:, I[b]]) * expect).sum(axis=1) / np.maximum(2 * half * size ** 2, 1e-6)
            evidence += w * np.clip(seen_width, -1, 1)
            trust += w
        # Only believe what is clear over two seconds and lasts at least one second:
        # seen from the side, left/right in the image is chance.
        half = int(fps)
        kernel = np.ones(2 * half + 1)
        total = scene_util.convolve_same(trust, kernel)
        backwards = (total > 0.4 * len(kernel)) & (scene_util.convolve_same(evidence, kernel) / np.maximum(total, 1e-9) < -0.4)
        for a, b in scene_util.segments(backwards, 1):
            if b - a < fps:
                backwards[a:b] = False
    # Turn between forwards and backwards over just under half a second, not within one frame
    turn = scene_util.convolve_same(backwards.astype(float), np.hanning(max(3, int(0.45 * fps) | 1)) / np.hanning(max(3, int(0.45 * fps) | 1)).sum())
    facing = heading + math.pi * turn
    advance = 2 * math.pi * clips.cadence(speed) / fps * np.where(backwards, -1.0, 1.0) * (speed > motion_clips.STANDING)

    phase = np.zeros(T)
    if seen:
        grid = np.arange(PHASES) * 2 * math.pi / PHASES
        d = clips.directions(np.broadcast_to(grid, (T, PHASES)), np.broadcast_to(speed[:, None], (T, PHASES)))
        d = _turn(d, facing)
        joints = pose_limits.build(d.reshape(T * PHASES, 20, 3), lengths).reshape(T, PHASES, 20, 3)
        pred = np.einsum("tij,tkmj->tkmi", np.nan_to_num(A), joints)          # (T, PHASES, 20, 2), without the fixed part
        scale = np.maximum(np.linalg.norm(np.nan_to_num(A[:, :, 2]), axis=1), 1e-6)  # pixels per metre of height
        hips = [I["lHip"], I["rHip"]]
        use = [I[n] for n in ("lKnee", "rKnee", "lAnkle", "rAnkle")]
        hip_w = np.minimum(weight[:, hips[0]], weight[:, hips[1]])
        rel_obs = xy[:, use] - xy[:, hips].mean(axis=1, keepdims=True)
        rel_pred = pred[:, :, use] - pred[:, :, hips].mean(axis=2, keepdims=True)
        err = np.linalg.norm(rel_pred - rel_obs[:, None], axis=3) / scale[:, None, None]
        w = weight[:, use] * (hip_w > 0)[:, None] * (speed > motion_clips.STANDING)[:, None]
        cost = (np.minimum(err, 0.35) ** 2 * w[:, None]).sum(axis=2) * 40
        # The detection often confuses left and right for players this small: also allow the swapped reading
        swap = [1, 0, 3, 2]
        err_swapped = np.linalg.norm(rel_pred - rel_obs[:, None][:, :, swap], axis=3) / scale[:, None, None]
        cost = np.minimum(cost, (np.minimum(err_swapped, 0.35) ** 2 * w[:, None][:, :, swap]).sum(axis=2) * 40 + 0.02)
        # best sequence of phases: each step should follow the step frequency
        phase = grid[phase_path(cost, advance * PHASES / (2 * math.pi), present)]
        # The sample points are coarse: unwrap the phase along time and smooth it
        for a, b in scene_util.segments(present, 2):
            un = np.unwrap(phase[a:b])
            if b - a >= 7:
                kernel = np.array([1, 2, 3, 2, 1]) / 9
                un[2:-2] = np.convolve(un, kernel, "valid")
            phase[a:b] = un
    else:
        p = start_phase
        for t in range(T):
            p += advance[t]
            phase[t] = p
    d = _turn(clips.directions(phase, speed), facing)
    d = follow_through(d, heading, speed, fps, present)
    d[~present] = np.nan
    return d, backwards


G = 9.81
CURVE_LEAN = math.radians(25)    # largest lean into a curve (sprinters reach about 20-25°)
SPEED_LEAN = math.radians(15)    # largest lean forwards when speeding up (backwards when slowing down)
LEAN_SMOOTH = 0.3                # s: the lean follows the path's turn and acceleration this calmly (the path jitters)


def follow_through(d, heading, speed, fps, present):
    """Running-pattern directions (T, 20, 3) leaning into curves and with the acceleration, from the path alone: the body leans so that
    its weight balances the push (tan(lean) = a / g; sideways a = v * turn rate, forwards the change of speed). The feet stay flat on the
    grass (heels and toes do not turn along). Nothing else is added: no feint is made up where nothing was measured."""
    from scipy.ndimage import gaussian_filter1d
    out = d.copy()
    sigma = LEAN_SMOOTH * fps
    feet = [I[n] for n in ("lHeel", "rHeel", "lToe", "rToe")]
    body = [i for i in range(d.shape[1]) if i not in feet]
    for a, b in scene_util.segments(present, 3):
        h = gaussian_filter1d(np.unwrap(heading[a:b]), sigma, mode="nearest")
        v = gaussian_filter1d(speed[a:b], sigma, mode="nearest")
        turn = np.gradient(h) * fps
        side = np.clip(np.arctan(v * turn / G), -CURVE_LEAN, CURVE_LEAN)              # positive: curve to the left, lean to the left
        ahead = np.clip(np.arctan(np.gradient(v) * fps / G), -SPEED_LEAN, SPEED_LEAN)
        fwd = np.stack([np.cos(h), np.sin(h), np.zeros_like(h)], axis=1)
        left = np.stack([-np.sin(h), np.cos(h), np.zeros_like(h)], axis=1)
        for k, (axis, angle) in enumerate(((fwd, -side), (left, ahead))):
            # Rodrigues: about `fwd` by -side tips the top to the left; about `left` by +ahead tips it forwards
            x = out[a:b][:, body]
            ax = axis[:, None, :]
            c, s_ = np.cos(angle)[:, None, None], np.sin(angle)[:, None, None]
            rotated = x * c + np.cross(ax, x) * s_ + ax * (ax * x).sum(-1, keepdims=True) * (1 - c)
            seg = out[a:b]
            seg[:, body] = rotated
            out[a:b] = seg
    return out


def _unit(v):
    return v / torch.clamp(v.norm(dim=-1, keepdim=True), min=1e-8)


BONES = ["neck", "head", "hips", "shoulders", "lElbow", "rElbow", "lWrist", "rWrist", "lKnee", "rKnee", "lAnkle", "rAnkle"]
B = {n: i for i, n in enumerate(BONES)}


def _forward(d, length):
    """Bone directions (T, 12, 3) -> joints (T, 16, 3) relative to the pelvis, plus body axes."""
    up = d[:, B["neck"]]
    hl, sl = d[:, B["hips"]], d[:, B["shoulders"]]
    z = torch.tensor([0.0, 0.0, 1.0], dtype=d.dtype, device=d.device)
    L = length
    J = {"pelvis": torch.zeros_like(up)}
    J["neck"] = L["neck"] * up
    J["head"] = J["neck"] + L["head"] * d[:, B["head"]]
    face = _unit(torch.cross(sl, z.expand_as(sl), dim=-1))
    J["nose"] = J["head"] + L["nose"] * _unit(0.95 * face - 0.3 * z)
    for side, sign in (("l", 1.0), ("r", -1.0)):
        J[side + "Hip"] = sign * L["lHip"] * hl
        J[side + "Knee"] = J[side + "Hip"] + L["lKnee"] * d[:, B[side + "Knee"]]
        J[side + "Ankle"] = J[side + "Knee"] + L["lAnkle"] * d[:, B[side + "Ankle"]]
        J[side + "Shoulder"] = J["neck"] + L["lShoulder"] * _unit(sign * math.cos(DROOP) * sl - math.sin(DROOP) * up)
        J[side + "Elbow"] = J[side + "Shoulder"] + L["lElbow"] * d[:, B[side + "Elbow"]]
        J[side + "Wrist"] = J[side + "Elbow"] + L["lWrist"] * d[:, B[side + "Wrist"]]
    return torch.stack([J[n] for n in FIT], dim=1)


def _prior_bones(d20):
    """Prior (T, 20, 3) -> the 12 directions of the fit."""
    out = np.zeros((len(d20), 12, 3))
    out[:, B["neck"]], out[:, B["head"]] = d20[:, I["neck"]], d20[:, I["head"]]
    out[:, B["hips"]] = scene_util.unit(d20[:, I["lHip"]] - d20[:, I["rHip"]])
    out[:, B["shoulders"]] = scene_util.unit(d20[:, I["lShoulder"]] - d20[:, I["rShoulder"]])
    for n in BONES[4:]:
        out[:, B[n]] = d20[:, I[n]]
    return out


def to_h36m(joints):
    """Joints of the fit (T, 16, 3) relative to the pelvis -> H36M (T, 17, 3)."""
    p = np.zeros((len(joints), 17, 3))
    g = lambda n: joints[:, I[n]]  # noqa: E731
    p[:, 1], p[:, 2], p[:, 3] = g("rHip"), g("rKnee"), g("rAnkle")
    p[:, 4], p[:, 5], p[:, 6] = g("lHip"), g("lKnee"), g("lAnkle")
    p[:, 8], p[:, 7] = g("neck"), g("neck") / 2
    p[:, 9], p[:, 10] = g("neck") + 0.6 * (g("head") - g("neck")), g("neck") + 1.4 * (g("head") - g("neck"))
    p[:, 11], p[:, 12], p[:, 13] = g("lShoulder"), g("lElbow"), g("lWrist")
    p[:, 14], p[:, 15], p[:, 16] = g("rShoulder"), g("rElbow"), g("rWrist")
    return p


def fit(xy, weight, ref, A, positions, eye, lengths, prior, max_lean, device=None):
    """Searches for a player's motion.

    xy, weight: target points (T, 16, 2) in pixels and weights (T, 16) from targets(); ref, A from linearize();
    positions: (T, 2) ground position; eye: camera position (3); lengths: bone lengths (pose_limits.bone_lengths);
    prior: natural motion (T, 20, 3); max_lean: largest trunk lean per frame (T,) in rad.
    The body height stays fixed: a skeleton that is too large would have to "make itself small" in the image and would
    lean into the depth or bend its knees to do so.
    Returns: dict with h36m (T, 17, 3) relative to the pelvis, shift (T, 2) offset of the ground position,
    error (mean deviation in the image in pixels) and observed (T,) share of
    detected joints."""
    T = len(positions)
    present = ~np.isnan(positions[:, 0]) & ~np.isnan(prior[:, 1, 0])
    usable = present & np.isfinite(A).all(axis=(1, 2))
    w_np = weight * usable[:, None]
    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    f64 = dict(dtype=torch.float64, device=device)
    tt = lambda v: torch.tensor(np.nan_to_num(np.asarray(v, float)), **f64)  # noqa: E731
    p0 = tt(_prior_bones(np.nan_to_num(prior)))
    p0 = torch.where(p0.norm(dim=-1, keepdim=True) > 0.5, p0, torch.tensor([0.0, 0.0, 1.0], **f64))
    xy_t, w_t, ref_t, A_t = tt(xy), tt(w_np), tt(ref), tt(A)
    here = tt(present.astype(float))
    px = torch.clamp(A_t[:, :, 2].norm(dim=1), min=1.0) * (lengths["neck"] + lengths["lKnee"] + lengths["lAnkle"] + lengths["head"] + 0.2)
    clear = tt(pose_limits.CLEARANCE[:16])
    lean_cos = torch.cos(tt(max_lean))
    # Viewing direction of the camera on the ground: offset in depth is barely measurable and is kept small
    view = tt(positions - np.asarray(eye)[:2])
    view = view / torch.clamp(view.norm(dim=1, keepdim=True), min=1e-6)
    view3 = torch.cat([view, torch.zeros((T, 1), **f64)], dim=1)[:, None]
    length = {k: float(v) for k, v in lengths.items()}

    raw = p0.clone().requires_grad_(True)
    shift = torch.zeros((T, 2), **f64, requires_grad=True)
    lift = torch.zeros(T, **f64, requires_grad=True)   # height above standing on the grass (foot on its tip, jump, model error)
    opt = torch.optim.Adam([{"params": [raw], "lr": 0.02}, {"params": [shift, lift], "lr": 0.01}])
    seen = (w_t > 0).double()
    # per direction: is the joint at the end of the bone seen?
    end = {"neck": ["lShoulder", "rShoulder"], "head": ["head"], "hips": ["lHip", "rHip"], "shoulders": ["lShoulder", "rShoulder"]}
    stiff = torch.tensor([DEPTH_STIFFNESS * (3.0 if n in ("neck", "head") else 1.0) for n in BONES], **f64)
    bone_seen = torch.stack([torch.stack([seen[:, I[j]] for j in end.get(n, [n])], dim=1).min(dim=1).values for n in BONES], dim=1)

    def project(J, shift):
        low = (J[:, :, 2] - clear).min(dim=1).values
        X = J.clone()
        X[:, :, 2] = X[:, :, 2] - low[:, None] + lift[:, None] - REF_HEIGHT
        X[:, :, :2] = X[:, :, :2] + shift[:, None]
        return ref_t[:, None] + torch.einsum("tij,tkj->tki", A_t, X)

    # The detection often confuses left and right for players this small. For legs and arms the reading
    # (as detected or swapped) that fits the current pose better is therefore taken per frame.
    groups = [[I[n] for n in ("lKnee", "rKnee", "lAnkle", "rAnkle")], [I[n] for n in ("lElbow", "rElbow", "lWrist", "rWrist")]]
    mirror = list(range(16))
    for a, b in (("lKnee", "rKnee"), ("lAnkle", "rAnkle"), ("lElbow", "rElbow"), ("lWrist", "rWrist")):
        mirror[I[a]], mirror[I[b]] = I[b], I[a]
    xy_m, w_m = xy_t[:, mirror], w_t[:, mirror]
    xy_use, w_use = xy_t.clone(), w_t.clone()
    swapped = torch.zeros((T, len(groups)), dtype=torch.bool, device=device)

    def cost_of(J, shift, target, w):
        res = (project(J, shift) - target) / px[:, None, None]
        e = torch.sqrt((res ** 2).sum(dim=-1) + 1e-10)
        return torch.where(e < 0.04, 0.5 * e ** 2, 0.04 * (e - 0.02)) * w

    for it in range(ITERATIONS):
        opt.zero_grad()
        d = _unit(raw)
        J = _forward(d, length)
        if it % 25 == 0:
            with torch.no_grad():
                plain, flipped = cost_of(J, shift, xy_t, w_t), cost_of(J, shift, xy_m, w_m)
                for g, joints in enumerate(groups):
                    swapped[:, g] = flipped[:, joints].sum(dim=1) < 0.7 * plain[:, joints].sum(dim=1) - 1e-5
                    xy_use[:, joints] = torch.where(swapped[:, g, None, None], xy_m[:, joints], xy_t[:, joints])
                    w_use[:, joints] = torch.where(swapped[:, g, None], w_m[:, joints], w_t[:, joints])
        data = cost_of(J, shift, xy_use, w_use).sum() / T * 2000

        diff = d - p0
        # In the image the pose may follow the measurement. In depth it stays with the natural motion unless
        # the image clearly demands something else: otherwise every small deviation in the bone lengths would be
        # interpreted as a lean towards or away from the camera.
        deep_diff = (diff * view3).sum(dim=-1)
        prior_term = (((diff ** 2).sum(dim=-1) * (0.02 + 0.5 * (1 - bone_seen)) + stiff * deep_diff ** 2) * here[:, None]).sum() / T
        pair = (here[2:] * here[1:-1] * here[:-2])
        accel = diff[2:] - 2 * diff[1:-1] + diff[:-2]
        smooth = ((accel ** 2).sum(dim=-1) * pair[:, None]).sum() / T * SMOOTHNESS
        jerk = J[2:] - 2 * J[1:-1] + J[:-2]
        smooth = smooth + ((jerk ** 2).sum(dim=-1) * pair[:, None]).sum() / T * 3
        # The trunk never turns jerkily, even if the prior would
        trunk = d[:, :4]
        turn = trunk[2:] - 2 * trunk[1:-1] + trunk[:-2]
        smooth = smooth + ((turn ** 2).sum(dim=-1) * pair[:, None]).sum() / T * 60

        up, hl, sl = d[:, B["neck"]], d[:, B["hips"]], d[:, B["shoulders"]]
        fwd = _unit(torch.cross(hl, up, dim=-1))
        limits = (torch.relu(lean_cos - up[:, 2]) ** 2).sum() * 4
        limits = limits + ((hl * up).sum(-1) ** 2).sum() * 2
        limits = limits + (torch.relu((sl * up).sum(-1).abs() - math.sin(math.radians(20))) ** 2).sum() * 2
        limits = limits + (torch.relu(math.cos(math.radians(45)) - (hl * sl).sum(-1)) ** 2).sum() * 2
        limits = limits + (torch.relu(math.cos(math.radians(45)) - (d[:, B["head"]] * up).sum(-1)) ** 2).sum() * 2
        chest = _unit(torch.cross(sl, up, dim=-1))
        for side in "lr":
            thigh, shank = d[:, B[side + "Knee"]], d[:, B[side + "Ankle"]]
            ahead = _unit(fwd - (fwd * thigh).sum(-1, keepdim=True) * thigh)
            limits = limits + (torch.relu((shank * ahead).sum(-1) - 0.05) ** 2).sum() * 3      # knee bends only backwards
            limits = limits + (torch.relu(-(thigh * fwd).sum(-1) - 0.55) ** 2).sum() * 2        # thigh not far backwards
            out = hl if side == "l" else -hl
            spread = (thigh * out).sum(-1)
            limits = limits + (torch.relu(spread - 0.6) ** 2 + torch.relu(-0.3 - spread) ** 2).sum() * 3   # spreading, crossing
            hinge = _unit(out - (out * thigh).sum(-1, keepdim=True) * thigh)
            limits = limits + (torch.relu((shank * hinge).sum(-1).abs() - 0.3) ** 2).sum() * 3    # knee is a hinge
            upper, fore = d[:, B[side + "Elbow"]], d[:, B[side + "Wrist"]]
            behind = -((fore - (fore * upper).sum(-1, keepdim=True) * upper) * chest).sum(-1)
            limits = limits + (torch.relu(behind - 0.35) ** 2).sum() * 1                        # forearm does not fold backwards
            limits = limits + (torch.relu(-0.85 - (fore * upper).sum(-1)) ** 2).sum() * 2      # elbow at most about 150°
        # Legs hardly cross: the left foot stays left of the right (from the pelvis's point of view)
        for joint, slack in (("Knee", 0.04), ("Ankle", 0.08)):
            apart = ((J[:, I["l" + joint]] - J[:, I["r" + joint]]) * hl).sum(-1)
            limits = limits + (torch.relu(-slack - apart) ** 2).sum() * 150
        limits = limits / T

        deep = (shift * view).sum(-1)
        side_shift = shift - deep[:, None] * view
        root = ((deep ** 2) * 5 + (side_shift ** 2).sum(-1) * 0.5).sum() / T
        s_acc = shift[2:] - 2 * shift[1:-1] + shift[:-2]
        l_acc = lift[2:] - 2 * lift[1:-1] + lift[:-2]
        root = root + (s_acc ** 2).sum() / T * 1000 + (lift ** 2).sum() / T * 1500 + (l_acc ** 2).sum() / T * 2000
        loss = data + prior_term + smooth + limits + root
        loss.backward()
        opt.step()

    with torch.no_grad():
        d = _unit(raw)
        J = _forward(d, length)
        res = project(J, shift) - xy_use
        err = ((res ** 2).sum(-1).sqrt() * (w_use > 0)).sum() / torch.clamp((w_use > 0).sum(), min=1)
    joints = J.cpu().numpy()
    joints[~present] = np.nan
    body = [I[n] for n in COCO]
    return {"h36m": to_h36m(joints), "shift": shift.detach().cpu().numpy() * present[:, None], 
            "lift": lift.detach().cpu().numpy() * present,
            "swapped": swapped.cpu().numpy() & present[:, None], "error": float(err), "observed": (w_np[:, body] > 0).mean(axis=1)}
