"""Walking and running shaped into the published human ranges where the video does not show the detail (feature 027 US3, research R8).

The video gives the path, the speed and the timing of the legs; at a body height of a few dozen pixels it does not give how far a knee
bends, how the arms swing or where the head points. There the pose falls back to what a person does at that speed (research R5, the
ranges of tools/gait_nature.py). Per moving frame, with the weight `1 - detail` (how well the frame shows the limbs, `detail()`):

- stance knee: the knee of a leg in stance is brought into the band's stance range;
- swing knee: a leg in swing bends at least to the band's swing range, rising and falling with the swing;
- leg plane: the leg swings in the trunk's forward plane, the thigh at most LEG_OUT to the side, the knee bending about the trunk's left
  axis (seen from above the read plane wobbled);
- arms: the upper arm swings opposite to the thigh of its side, the elbow bends by the band (not while a hand is above its shoulder);
- facing: at jogging pace and faster the body faces at most FACE_OFF away from where it goes;
- trunk lean: brought into the band's lean range along the travel;
- head: in line with the trunk, a little forward.

The step phase comes from the thigh: moving forward against the trunk it swings, moving back it stands. Timing, path and the place of the
feet stay as they are (the planting of tools/foot_planting.py runs afterwards). Frames on the ground, near the ball (kick, control) and
below walking pace are left alone. Tests: tests/test_gait_shape.py.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import foot_planting  # noqa: E402
import gait_measure as gm  # noqa: E402
import gait_nature as gn  # noqa: E402
from scene_util import convolve_same, segments  # noqa: E402
from synth_poses import I  # noqa: E402

DEG = np.pi / 180
BLIND_PX, FULL_PX = 80.0, 160.0   # body height in the image: below BLIND_PX the limbs are not readable, from FULL_PX they are
TRUST_FULL = 0.3        # quality of a body-model reading (tools/motion_smoothing.quality) from which it counts as fully read
ACTION_BALL = gn.ACTION_BALL   # m: this near the ball the limbs may do something else than walking
EASE = 7                # frames over which the weight fades in and out
MIN_SWING, MAX_SWING = 0.12, 0.8   # s: a forward swing of the thigh shorter or longer than this is no step
# Elbow bend by band, degrees (walking about 20-30, running 70-110: Hinrichs 1990; Pontzer et al. 2009)
ELBOW = {"walk": 25.0, "jog": 75.0, "run": 90.0, "sprint": 95.0}
# Shoulder swing per thigh swing (walking about ±15-20° against ±20-25° of the thigh, running more: Collins et al. 2009, Hinrichs 1990)
ARM_GAIN = {"walk": 0.7, "jog": 0.9, "run": 1.0, "sprint": 1.1}
ARM_OUT = 8.0           # degrees the upper arm stands out from the trunk while swinging
HEAD_FORWARD = 8.0      # degrees the head leans forward of the trunk while moving
# degrees a moving thigh stands at most out to the side or in across the body: the feet of walking and running land a few centimetres
# either side of the line of travel (step width about 0.05-0.15 m: Donelan et al. 2001; Arellano and Kram 2011)
LEG_OUT = 10.0
KNEE_TURN = 1000.0      # degrees per second the shaped knee may change (foot_pose.TURN; the motion check's "Bone spin" flags 2000°/s)
# degrees the hips may face away from the travel at jogging pace and faster: people run facing where they go (sideways shuffles and
# backpedalling are walking pace); a body read at a few dozen pixels faced 50° off its path and its legs swung across it (027 US3)
FACE_OFF = 20.0
FACE_PACE = (1.6, 2.4)  # m/s over which that limit fades in, around the walk/jog border of 2.0 m/s (028 T017a)
BODY_TURN = 540.0       # degrees per second the facing turn may change: 3/4 of the motion check's "Body turn" (720°/s), since the later
                        # build steps (smoothing, planting) add some turn of their own (028: a limit of 720 left 161 frames just above it)
UPPER = ("neck", "head", "nose", "lShoulder", "rShoulder", "lElbow", "rElbow", "lWrist", "rWrist")


def _unit(v):
    with np.errstate(invalid="ignore", divide="ignore"):
        return v / np.linalg.norm(v, axis=-1, keepdims=True)


def _dot(a, b):
    return (a * b).sum(axis=-1, keepdims=True)


def _turn(v, axis, angle):
    c, s = np.cos(angle), np.sin(angle)
    return v * c + np.cross(axis, v) * s + axis * _dot(axis, v) * (1 - c)


def _blend(a, b, w):
    """Unit directions between a and b (n, 3) by the weight w (n, 1); NaN rows of b keep a."""
    out = _unit((1 - w) * a + w * np.where(np.isfinite(b), b, a))
    return np.where(np.isfinite(out), out, a)


def detail(total, height_px=None, observed=None, trust=None):
    """How well each frame (total,) shows the limbs, 0..1: from the body height in the image times the share of detected keypoints
    (the 2D fit), or from the quality of a body-model reading, whichever is higher. Without either: 0."""
    out = np.zeros(total)
    if height_px is not None:
        size = np.clip((np.nan_to_num(height_px) - BLIND_PX) / (FULL_PX - BLIND_PX), 0, 1)
        out = np.maximum(out, size * (np.nan_to_num(observed) if observed is not None else 1.0))
    if trust is not None:
        out = np.maximum(out, np.clip(np.nan_to_num(trust) / TRUST_FULL, 0, 1))
    return out


def frames(d):
    """Trunk up, left and forward (T, 3) from bone directions (T, 20, 3)."""
    up = d[:, I["neck"]]
    left = _unit(d[:, I["lHip"]] - d[:, I["rHip"]])
    left = _unit(left - _dot(left, up) * up)
    return up, left, np.cross(left, up)


def thigh_swing(d, up, fwd, side):
    """Signed thigh angle against the trunk (T,) radians, + forward."""
    t = d[:, I[side + "Knee"]]
    return np.arctan2(_dot(t, fwd)[:, 0], -_dot(t, up)[:, 0])


def bend(a, b):
    """Angle (T,) radians between two directions (T, 3)."""
    return np.arccos(np.clip(_dot(_unit(a), _unit(b))[:, 0], -1, 1))


def swings(theta, fps):
    """Frames (a, b) in which the thigh swings forward: one swing phase each."""
    rate = np.gradient(convolve_same(np.nan_to_num(theta), np.ones(3) / 3))
    out = []
    for a, b in segments(rate > 0, 1):
        if MIN_SWING * fps <= b - a <= MAX_SWING * fps:
            out.append((a, b))
    return out


def knee_rate(target, step):
    """Knee bends (T,) radians lowered where they rise faster than `step` per frame from a neighbour: a folded swing knee straightens
    towards the stance's bend before touchdown and folds after toe-off, instead of turning the shank over in one frame (028 R3). Only
    lowers, so a stance range already met stays; NaN stays."""
    out = np.array(target, float)
    for order in (range(1, len(out)), range(len(out) - 2, -1, -1)):
        for i in order:
            j = i - 1 if order.step == 1 else i + 1
            if np.isfinite(out[i]) and np.isfinite(out[j]) and out[i] > out[j] + step:
                out[i] = out[j] + step
    return out


def weight(det, pace, skip, ball_near):
    """Weight (T,) of the shaping: 1 - detail where moving at walking pace or faster, not on the ground, not at the ball; eased."""
    w = (1 - det) * (np.nan_to_num(pace) >= gm.MOVING) * ~skip * ~ball_near
    return np.minimum(w, convolve_same(w, np.ones(EASE) / EASE))


def _bands(pace):
    return np.array([gm.band4_of(p) if np.isfinite(p) and p >= gm.MOVING else None for p in pace], dtype=object)


def _per_band(bands, table, default=np.nan):
    return np.array([table[b] if b is not None else default for b in bands], float)


def _range(bands, measure, end):
    return _per_band(bands, {b: gn.RANGES[measure][b][end] for b in gn.BANDS})


def _knee_axis(d, side, back):
    """Flexion axis (T, 3) of the knee, turned so that turning the shank about it by a positive angle bends the knee (shank goes back),
    and the signed bend (T,) radians: negative where the knee is overstretched."""
    thigh, shank = d[:, I[side + "Knee"]], d[:, I[side + "Ankle"]]
    flex = _unit(np.cross(thigh, back))
    axis = _unit(np.cross(thigh, shank))
    old = bend(thigh, shank)
    straight = (old < 3 * DEG)[:, None] | ~np.isfinite(axis)
    sign = np.where(_dot(axis, flex) < 0, -1.0, 1.0)
    axis = np.where(straight, flex, axis * sign)
    return axis, old * np.where(straight[:, 0], 1.0, sign[:, 0])


def knee_flexion(d, side, back):
    """Signed knee bend (T,) radians: positive bent, negative overstretched."""
    return _knee_axis(d, side, back)[1]


def _set_knee(d, side, new, back):
    """Shank (and foot) turned about the knee so that the knee bends by `new` (T,) radians (signed, see knee_flexion)."""
    axis, old = _knee_axis(d, side, back)
    change = (np.nan_to_num(new) - np.nan_to_num(old))[:, None]
    change = np.where(np.isfinite(new)[:, None], change, 0.0)
    for name in ("Ankle", "Heel", "Toe"):
        v = d[:, I[side + name]]
        d[:, I[side + name]] = np.where(np.abs(change) > 1e-9, _unit(_turn(v, np.nan_to_num(axis), change)), v)


def _turn_onto(v, a, b):
    """Directions v (T, 3) turned by the rotation that takes a onto b (T, 3), rows where a and b agree unchanged."""
    axis = _unit(np.cross(a, b))
    angle = bend(a, b)[:, None]
    ok = np.isfinite(axis).all(axis=1, keepdims=True) & (angle > 1e-9)
    return np.where(ok, _unit(_turn(v, np.nan_to_num(axis), np.nan_to_num(angle))), v)


def leg_plane(d, side, left, fwd, w):
    """The leg of `side` swung in the trunk's forward plane, weighted by w (T,): the thigh stands at most LEG_OUT out to the side or in,
    the knee bends about the trunk's left axis by the bend it has, the foot turns with the shank. At a few dozen pixels the video gives
    neither the thigh's sideways angle nor the plane the knee bends in, and the read plane wobbles from frame to frame: seen from above the
    shanks swung sideways and turned (027 US3, the owner on clip 11). Returns how many frames changed by more than 1°."""
    sign = 1.0 if side == "l" else -1.0
    thigh, shank = d[:, I[side + "Knee"]], d[:, I[side + "Ankle"]]
    flexion = knee_flexion(d, side, -fwd)
    old_hinge, _ = _knee_axis(d, side, -fwd)
    out = sign * _dot(thigh, left)
    lim = np.sin(LEG_OUT * DEG)
    rest = _unit(thigh - _dot(thigh, left) * left)
    capped = np.clip(out, -lim, lim)
    t_new = _unit(sign * capped * left + np.sqrt(1 - capped ** 2) * rest)
    t_new = np.where(np.isfinite(t_new), t_new, thigh)
    hinge = _unit(np.cross(t_new, -fwd))
    s_target = _unit(_turn(t_new, np.nan_to_num(hinge), np.nan_to_num(flexion)[:, None]))
    s_target = np.where(np.isfinite(s_target) & np.isfinite(flexion)[:, None], s_target, shank)
    wa = np.asarray(w, float)[:, None]
    thigh_out = np.where(wa > 0, _blend(thigh, t_new, wa), thigh)
    target_hinge = _unit(np.cross(t_new, s_target))
    hinge_out = _blend(old_hinge, target_hinge, wa)
    shank_out = _unit(_turn(thigh_out, np.nan_to_num(hinge_out), np.nan_to_num(flexion)[:, None]))
    shank_out = np.where((wa > 0) & np.isfinite(flexion)[:, None], shank_out, shank)
    for name in ("Heel", "Toe"):
        d[:, I[side + name]] = _turn_onto(d[:, I[side + name]], shank, shank_out)
    changed = (bend(thigh, thigh_out) > DEG) | (bend(shank, shank_out) > DEG)
    d[:, I[side + "Knee"]], d[:, I[side + "Ankle"]] = thigh_out, shank_out
    return int(changed.sum())


def _travel(pos):
    """Horizontal unit direction (T, 3) the ground position moves in, over 5 frames, within valid position runs only."""
    travel = np.full((len(pos), 3), np.nan)
    valid = np.isfinite(pos).all(axis=1)
    kernel = np.ones(5) / 5
    for a, b in segments(valid, 1):
        if b - a < 2:
            continue
        run = pos[a:b]
        padded = np.pad(run, ((2, 2), (0, 0)), mode="edge")
        smooth = np.column_stack([convolve_same(padded[:, k], kernel)[2:-2] for k in range(2)])
        direction = np.gradient(smooth, axis=0)
        travel[a:b] = _unit(np.column_stack([direction, np.zeros(b - a)]))
    return travel


def face_travel(d, pos, w, pace, fps):
    """The whole body turned about the vertical so that at jogging pace and faster its hips face at most FACE_OFF away from the travel,
    by the weight w (T,). The limit fades in over FACE_PACE (pace (T,) m/s) instead of switching at the walk/jog border, and the turn
    changes at most BODY_TURN per second, so a body read facing away turns round over time (028 T017a: the merged scenes turned hips and
    shoulders 80–180° in one frame where the pace crossed 2.0 m/s). Returns the frames turned by more than 1°."""
    T = len(d)
    travel = _travel(pos)
    _, _, fwd = frames(d)
    flat = _unit(fwd * np.array([1.0, 1.0, 0.0]))
    off = np.arctan2(flat[:, 0] * travel[:, 1] - flat[:, 1] * travel[:, 0], _dot(flat, travel)[:, 0])
    lim = FACE_OFF * DEG
    fade = np.clip((np.nan_to_num(pace) - FACE_PACE[0]) / (FACE_PACE[1] - FACE_PACE[0]), 0, 1)
    excess = np.where(np.isfinite(off), off - np.clip(off, -lim, lim), 0.0)
    excess = np.unwrap(excess)
    excess = convolve_same(excess, np.ones(5) / 5)
    # the turned heading, not only the turn, changes at most BODY_TURN per second, or as fast as the read heading where that is faster
    # (the motion check's "Body turn" measures the result: a turn at the limit on top of a read turn would pass it)
    yaw = np.arctan2(flat[:, 1], flat[:, 0])
    ok = np.isfinite(yaw)
    yaw = np.unwrap(np.interp(np.arange(T), np.flatnonzero(ok), yaw[ok])) if ok.any() else np.zeros(T)
    allow = np.maximum(BODY_TURN * DEG / fps, np.abs(np.diff(yaw, prepend=yaw[:1])))
    editable = np.asarray(w, float) > 0
    target = yaw + np.asarray(w, float) * fade * excess
    change = (turn_rate(target, allow, fixed=~editable) - yaw)[:, None]
    z = np.tile([0.0, 0.0, 1.0], (T, 1))
    turn = np.abs(change) > 1e-9
    for k in range(d.shape[1]):
        v = d[:, k]
        d[:, k] = np.where(turn & np.isfinite(v), _turn(np.nan_to_num(v), z, change), v)
    return int((np.abs(change[:, 0]) > DEG).sum())


def turn_rate(angle, step, fixed=None):
    """Angles (T,) radians changed by at most `step` per frame, following the input as closely as that allows (forward, then backward,
    so that a turn starts before the frame that asks for it as much as it ends after it). `step` is a number or (T,): the change allowed
    from frame i − 1 to frame i. `fixed` frames stay at their input angle and anchor adjacent editable frames."""
    out = np.array(angle, float)
    step = np.broadcast_to(np.asarray(step, float), out.shape)
    fixed = np.zeros(out.shape, bool) if fixed is None else np.broadcast_to(np.asarray(fixed, bool), out.shape)
    for order in (range(1, len(out)), range(len(out) - 2, -1, -1)):
        for i in order:
            if fixed[i]:
                out[i] = angle[i]
                continue
            j, k = (i - 1, i) if order.step == 1 else (i + 1, i + 1)
            out[i] = np.clip(out[i], out[j] - step[k], out[j] + step[k])
    return out


def _lean(d, pos, w, bands, fps):
    """Upper body turned about the hips so that the lean along the travel is in the band's range, by the weight."""
    travel = _travel(pos)
    up = d[:, I["neck"]]
    lean = np.arctan2(_dot(up, travel)[:, 0], up[:, 2])
    lo, hi = _range(bands, "trunkLean", 0) * DEG, _range(bands, "trunkLean", 1) * DEG
    target = np.clip(lean, lo, hi)
    change = (w * np.nan_to_num(target - lean))[:, None]
    axis = _unit(np.cross(np.array([0.0, 0.0, 1.0]), travel))
    ok = np.isfinite(axis).all(axis=1, keepdims=True) & (np.abs(change) > 1e-9)
    for name in UPPER:
        v = d[:, I[name]]
        d[:, I[name]] = np.where(ok, _unit(_turn(v, np.nan_to_num(axis), change)), v)
    return int((np.abs(change[:, 0]) > 1 * DEG).sum())


def shape(d, pos, fps, det, skip=None, ball=None):
    """Bone directions (T, 20, 3) of one player with walking and running shaped where `det` (T,) is low; pos (T, 2) ground positions,
    skip (T,) frames to leave (on the ground), ball (T, 2) ball positions or None. Returns (directions, counts)."""
    d = np.array(d, float)
    T = len(d)
    present = np.isfinite(pos[:, 0]) & np.isfinite(d[:, I["neck"], 0])
    skip = np.zeros(T, bool) if skip is None else np.asarray(skip, bool)
    pace = np.full(T, np.nan)
    for a, b in segments(present, 8):
        pace[a:b] = foot_planting.body_pace(pos[a:b], fps)
    near = np.zeros(T, bool)
    if ball is not None:
        with np.errstate(invalid="ignore"):
            near = np.linalg.norm(ball - pos, axis=1) < ACTION_BALL
    w = weight(det, pace, skip | ~present, near)
    counts = {"frames": int((w > 0.05).sum()), "lean": 0, "stance": 0, "swing": 0, "arms": 0, "head": 0, "plane": 0, "face": 0}
    if not counts["frames"]:
        return d, counts
    bands = _bands(pace)
    counts["face"] = face_travel(d, pos, w, pace, fps)
    counts["lean"] = _lean(d, pos, w, bands, fps)
    up, left, fwd = frames(d)
    # A hand above its shoulder does something else than swing with the gait (an appeal, a header, celebrating): the arms stay as read
    raised = np.zeros(T, bool)
    for side in "lr":
        with np.errstate(invalid="ignore"):
            raised |= d[:, I[side + "Elbow"], 2] + d[:, I[side + "Wrist"], 2] > 0
    w_arms = np.minimum(w * ~raised, convolve_same(w * ~raised, np.ones(EASE) / EASE))
    for side in "lr":
        theta = thigh_swing(d, up, fwd, side)
        knee = knee_flexion(d, side, -fwd)
        target = knee.copy()
        in_swing = np.zeros(T, bool)
        peak = (_range(bands, "swingKnee", 0) + _range(bands, "swingKnee", 1)) / 2 * DEG
        lo, hi = _range(bands, "stanceKnee", 0) * DEG, _range(bands, "stanceKnee", 1) * DEG
        floor = np.nan_to_num(lo)       # a running leg leaves and meets the ground with the knee already bent
        for a, b in swings(theta, fps):
            u = (np.arange(a, b) - a + 0.5) / (b - a)
            profile = floor[a:b] + (np.nan_to_num(peak[a:b]) - floor[a:b]) * np.sin(np.pi * u)
            target[a:b] = np.maximum(knee[a:b], profile)
            in_swing[a:b] = True
        stance = ~in_swing & present
        target[stance] = np.clip(knee[stance], np.nan_to_num(lo[stance]), np.where(np.isfinite(hi[stance]), hi[stance], np.pi))
        target = knee_rate(target, KNEE_TURN * DEG / fps)     # no shank turning over at touchdown or toe-off (028 R3)
        new = knee + w * (target - knee)
        moved = np.abs(new - knee) > 1 * DEG
        counts["stance"] += int((moved & stance).sum())
        counts["swing"] += int((moved & in_swing).sum())
        _set_knee(d, side, new, -fwd)
        counts["plane"] += leg_plane(d, side, left, fwd, w)
        # Arm: opposite to the thigh of its side, about the thigh's mean over a second
        sign = 1.0 if side == "l" else -1.0
        mean = convolve_same(np.nan_to_num(theta), np.ones(int(fps)) / int(fps))
        alpha = -_per_band(bands, ARM_GAIN, 0.0) * np.nan_to_num(theta - mean)
        upper = _turn(-up, -left, alpha[:, None])
        upper = _unit(_turn(upper, fwd, sign * ARM_OUT * DEG * np.ones((T, 1))))   # outwards: fwd x down = left
        elbow = _per_band(bands, ELBOW, 0.0) * DEG
        fore = _unit(_turn(upper, -left, elbow[:, None]))
        wa = w_arms[:, None]
        for name, target_dir in ((side + "Elbow", upper), (side + "Wrist", fore)):
            d[:, I[name]] = np.where(wa > 0, _blend(d[:, I[name]], target_dir, wa), d[:, I[name]])
        counts["arms"] += int((w_arms > 0.05).sum())
    head = d[:, I["head"]]
    target = _unit(up + np.tan(HEAD_FORWARD * DEG) * fwd)
    new = np.where(w[:, None] > 0, _blend(head, target, w[:, None]), head)
    change = bend(head, new)
    # Nose: keeps the side the face looks to, its pitch is that of an upright body in tools/pose_limits.py (gaze a little below level)
    nose = d[:, I["nose"]]
    flat = np.array([1.0, 1.0, 0.0])
    face = _unit(nose * flat)
    face = np.where(np.isfinite(face), face, _unit(fwd * flat))
    gaze = _unit(face * 0.95 - np.array([0.0, 0.0, 0.3]))
    d[:, I["nose"]] = np.where(w[:, None] > 0, _blend(nose, gaze, w[:, None]), nose)
    d[:, I["head"]] = new
    counts["head"] = int((change > 1 * DEG).sum())
    return d, counts
