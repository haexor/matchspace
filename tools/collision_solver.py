"""Smooth correction of a player's motion so that no two body parts that may not touch lie in each other (feature 026, research R4-R6).

The frames with an overlap above the touching tolerance are found with the player's body model (tools/body_model.py) and widened by
MARGIN on each side into windows, merged where they meet and widened further so that no stand of a foot is cut. Each window is one sparse
least-squares problem (tools/collision_terms.py) over the corrections of every joint but the pelvis, solved with
scipy.optimize.least_squares (trust-region reflective). Frames outside the windows stay exactly as they were; inside, the correction
starts gently before an overlap and ends gently after it (FR-008), so frames close to an overlap may move a little too.

Afterwards the corrected poses go through the joint limits and the player's bone lengths (tools/pose_limits.py: directions_of,
limit_directions, build). Only the difference this makes against the poses without correction is taken over, so frames without
correction stay bit for bit. If that brings an overlap back, the window is solved again with more clearance for those pairs (at most
ROUNDS times); what is left is reported, never hidden.
Tests: tests/test_collision_solver.py.
"""
import time

import numpy as np
from scipy.linalg import solveh_banded

import body_model
import foot_planting
import pose_limits
from collision_terms import Window, closeness_weights, movable, segment_rows
from scene_util import segments
from synth_poses import I, NAMES, PARENT

TOLERANCE = 0.01        # m: overlaps up to this count as touching (tools/self_collision.py)
TARGET = 0.004          # m: the solve aims at most this deep, so that what the penalty leaves stays under the tolerance
NEAR = 0.05             # m: segment pairs that come this close to touching in a window are part of its problem
MARGIN = 1.0            # s: a window reaches this far before and after its overlaps, room for the correction to start and end gently
ITERATIONS = 20         # Levenberg-Marquardt steps per solve at most
SETTLED = 0.002         # m: a solve stops once no row lies more than this beyond its target and a step gains less than 1 %
ROUNDS = 3              # solves per window: the limits may bring an overlap back, then it is solved again with more clearance
LIMIT_ANGLE = 3 * pose_limits.DEG   # a joint limit intervenes when it turns a bone further than this (as pose_limits counts)
WEIGHTS = {
    "overlap": 100.0,   # per m of overlap: far above everything else, the overlap goes
    "bone": 10.0,       # per m of bone length change: restored exactly afterwards, this keeps the solve close to it
    "close": closeness_weights(trunk=1.0, middle=0.3, ends=0.2),   # per m of correction: the limbs give way before trunk and head
    "speed": 10.0,      # per m of change from one frame to the next
    "jerk": 100.0,      # per m of second difference: the correction rises and falls in a smooth curve over 10-20 frames
    "stand": 10.0,      # per m: a standing foot moves only as a whole for the whole stand, and not up or down
    "foot": 10.0,       # per m: heel and toe move with the ankle
    "limit": 30.0,      # per m outside the joint limits: the solve stays inside them, the hard limits afterwards change little
}


def windows(over, present, stands, margin):
    """Windows [a, b) of frames to correct: frames `over` widened by `margin` frames, merged, clipped to the runs in which the player is
    present, and widened so that they do not cut a stand of a foot. Returns (a, b, pinned_start, pinned_end): an end is pinned (its
    correction is zero) unless it is the start or end of the player's run."""
    out = []
    for a0, b0 in segments(present, 1):
        wide = np.zeros(b0 - a0, bool)
        for t in np.flatnonzero(over[a0:b0]):
            wide[max(0, t - margin):t + margin + 1] = True
        for side in stands:
            for s, e in segments(stands[side][a0:b0], 1):
                if wide[s:e].any():
                    wide[s:e] = True
        for a, b in segments(wide, 1):
            out.append((a0 + a, a0 + b, a0 + a > a0, a0 + b < b0))
    return out


def player_lengths(joints):
    """The player's bone lengths (median over the frames)."""
    return {n: float(np.nanmedian(np.linalg.norm(joints[:, I[n]] - joints[:, I[PARENT[n]]], axis=-1))) for n in NAMES if n != "pelvis"}


def leans(joints):
    """Trunk lean from the vertical per frame (rad)."""
    up = joints[:, I["neck"]] - joints[:, I["pelvis"]]
    return np.arccos(np.clip(up[:, 2] / np.maximum(np.linalg.norm(up, axis=-1), 1e-9), -1, 1))


def limited(joints, lengths, lean):
    """The poses through the joint limits (caps only, as at the end of the scene build) and built with the bone lengths, the pelvis where
    it was. lean: the trunk lean allowed per frame."""
    d = pose_limits.limit_directions(pose_limits.directions_of(joints), lean, np.ones(len(joints)))
    built = pose_limits.build(d, lengths)
    return built - built[:, :1] + joints[:, :1]


def limit_hits(joints, lean):
    """How many bones the joint limits would turn by more than LIMIT_ANGLE."""
    d = pose_limits.directions_of(joints)
    after = pose_limits.limit_directions(d, lean, np.ones(len(joints)))
    cos = np.clip(np.sum(d * after, axis=-1), -1, 1)
    return int((np.arccos(cos)[:, 1:] > LIMIT_ANGLE).sum())


def stands_of(joints, pos, fps, present):
    """Frames in which each foot stands (foot_planting.contacts on the ankle over the grass)."""
    world = joints.copy()
    world[:, :, :2] += pos[:, None, :]
    out = {side: np.zeros(len(joints), bool) for side in "lr"}
    for a, b in segments(present, 2):
        for side in "lr":
            out[side][a:b] = foot_planting.contacts(world[a:b, I[side + "Ankle"]], pos[a:b], fps)
    return out


def _banded(a):
    """Upper banded storage of a symmetric sparse matrix (scipy.linalg.solveh_banded)."""
    a = a.tocoo()
    upper = a.row <= a.col
    width = int((a.col - a.row)[upper].max()) if upper.any() else 0
    out = np.zeros((width + 1, a.shape[0]))
    np.add.at(out, (width + a.row[upper] - a.col[upper], a.col[upper]), a.data[upper])
    return out


def solve(window, x0, iterations=ITERATIONS):
    """Levenberg-Marquardt on the window's problem. The unknowns of a frame couple only with those of the next two frames, so the
    normal equations are banded and solved directly (an iterative inner solver needed hundreds of steps per solve: the overlap weighs
    far more than the closeness)."""
    x = x0.copy()
    r = window.residuals(x)
    cost, damping = r @ r, 1e-6
    for _ in range(iterations):
        jac = window.jacobian(x)
        gradient = jac.T @ r
        band = _banded(jac.T @ jac)
        while True:
            damped = band.copy()
            damped[-1] += damping
            step = solveh_banded(damped, -gradient, check_finite=False)
            moved = window.residuals(x + step)
            if moved @ moved < cost:
                break
            damping *= 10
            if damping > 1e6:
                return x
        x = x + step
        excess = moved[:len(window.f)].max(initial=0.0) / window.w["overlap"]
        done = (excess < SETTLED and cost - moved @ moved < 0.01 * cost) or np.abs(step).max() < 1e-5
        r, cost, damping = moved, moved @ moved, max(damping / 10, 1e-9)
        if done:
            break
    return x


def correct_window(model, base, k, pairs, span, stands, lengths, weights=WEIGHTS):
    """Corrected joints of one window (n, 20, 3) and the depths of its part pairs after it (n, len(pairs))."""
    n, (pin_start, pin_end) = len(base), span
    lo, hi = int(pin_start), n - int(pin_end)
    lean = np.maximum(leans(base), pose_limits.MAX_LEAN) + 1e-3
    plain = limited(base, lengths, lean)
    part = body_model.place(model, base[:1], k).part
    keys, extra = set(), {}
    out = base
    for _ in range(ROUNDS):
        keys |= set(zip(*segment_rows(model, out, k, pairs, NEAR)))       # the pairs near now (the limits may bring new ones)
        rows = tuple(np.array(r, int) for r in zip(*sorted(keys)))
        moving = movable(model, set(part[rows[1]]) | set(part[rows[2]]))
        target = TARGET - np.array([extra.get(key, 0.0) for key in zip(*rows)])
        window = Window(model, base, k, lo, hi, moving, stands, weights, rows, target, lambda j, f: limited(j, lengths, lean[f]))
        if hi > lo:
            out = base + limited(window.joints(solve(window, (out - base)[lo:hi, moving].ravel())), lengths, lean) - plain
            out[:lo], out[hi:] = base[:lo], base[hi:]
        depth = body_model.depths(body_model.place(model, out, k), pairs)
        if not (depth > TOLERANCE).any():
            break
        left = window.depths((out - base)[lo:hi, moving].ravel()) - TOLERANCE
        for key, over in zip(zip(*rows), left):
            if over > 0:
                extra[key] = extra.get(key, 0.0) + over + TARGET / 2
    return out, depth


def correct(model, joints, pos, fps, tolerance=TOLERANCE, weights=WEIGHTS):
    """The player's joints (T, 20, 3; NaN where absent) corrected, with the numbers of the correction: windows, frames corrected, limit
    hits before and after in the windows, and what is left over the tolerance (frames, pair, deepest). pos (T, 2): the player's ground
    position (for the stands of the feet)."""
    start = time.perf_counter()
    joints = np.asarray(joints, float)
    present = ~np.isnan(joints).any(axis=(1, 2))
    out = joints.copy()
    pairs = body_model.forbidden(model)
    names = [p["name"] for p in model["parts"]]
    info = {"windows": 0, "frames": 0, "limitsHit": [0, 0], "left": [], "seconds": 0.0}
    if not present.any():
        return out, info
    k = body_model.scale(model, joints[present][:1])     # as the measure and the viewer: fitted to the first pose
    depth = np.full((len(joints), len(pairs)), -np.inf)
    depth[present] = body_model.depths(body_model.place(model, joints[present], k), pairs)
    over = depth.max(axis=1) > tolerance
    if not over.any():
        info["seconds"] = round(time.perf_counter() - start, 3)
        return out, info
    lengths = player_lengths(joints[present])
    pos = np.zeros((len(joints), 2)) if pos is None else np.nan_to_num(np.asarray(pos, float))
    stands = stands_of(np.nan_to_num(joints), pos, fps, present)
    for a, b, pin_start, pin_end in windows(over, present, stands, int(round(MARGIN * fps))):
        base = joints[a:b]
        lean = np.maximum(leans(base), pose_limits.MAX_LEAN) + 1e-3
        fixed, left = correct_window(model, base, k, pairs, (pin_start, pin_end), {s: v[a:b] for s, v in stands.items()}, lengths, weights)
        out[a:b] = fixed
        depth[a:b] = left
        info["windows"] += 1
        info["frames"] += b - a
        info["limitsHit"][0] += limit_hits(base, lean)
        info["limitsHit"][1] += limit_hits(fixed, lean)
    for p, (a, b) in enumerate(pairs):
        frames = np.flatnonzero(depth[:, p] > tolerance)
        if len(frames):
            info["left"].append({"pair": f"{names[a]}/{names[b]}", "frames": int(len(frames)), "deepest": round(float(depth[frames, p].max()), 4)})
    info["seconds"] = round(time.perf_counter() - start, 3)
    return out, info
