"""Smooth correction of a player's motion so that no two body parts that may not touch lie in each other (feature 026, research R4-R6).

The frames with an overlap above the touching tolerance are found with the player's body model (tools/body_model.py) and widened by
MARGIN on each side into windows, merged where they meet and widened over a short stand of a foot. Each window is one sparse
least-squares problem (tools/collision_terms.py) over the corrections of the limb joints near an overlap (trunk and head stay), solved by
Levenberg-Marquardt with a banded direct solve; a standing foot has one horizontal shift for its whole stand. Frames outside the windows
stay exactly as they were; inside, the correction starts gently before an overlap and ends gently after it (FR-008), so frames close to
an overlap may move a little too (research R4).

Afterwards the corrected poses go through the joint limits and the player's bone lengths (tools/pose_limits.py: directions_of,
limit_directions, build), and standing feet are planted again where the solve put them (two-bone knee). Only the difference the limits
make against the poses without correction is taken over, so frames without correction stay bit for bit. If that brings an overlap back,
the window is solved again with more clearance for those pairs (at most ROUNDS times); what is left is reported, never hidden.
Tests: tests/test_collision_solver.py.
"""
import time

import numpy as np
from scipy.linalg import LinAlgError, cho_solve_banded, cholesky_banded, solve as dense_solve

import body_model
import foot_planting
import joint_angles
import joint_ranges
import pose_limits
import range_projection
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
_EXTENSION = next(e["max"] for e in pose_limits.TABLE["joints"] if (e["joint"], e["direction"]) == ("knee", "extension"))   # degrees
LIMIT_ANGLE = 3 * pose_limits.DEG   # a joint limit intervenes when it turns a bone further than this (as pose_limits counts)
WEIGHTS = {
    "overlap": 100.0,   # per m of overlap: far above everything else, the overlap goes
    "close": closeness_weights(trunk=1.0, middle=0.3, ends=0.2),   # per m of correction: the limbs give way before trunk and head
    "speed": 10.0,      # per m of change from one frame to the next
    "jerk": 100.0,      # per m of second difference: the correction rises and falls in a smooth curve over 10-20 frames
    "stand": 2.0,       # per m of correction of a standing foot: it moves only where the swinging leg cannot give way
    "foot": 10.0,       # per m: heel and toe move with the ankle
    "bone": 10.0,       # per m of bone length change: restored exactly afterwards, this keeps the solve close to it
    "limit": 30.0,      # per m outside the joint limits: the solve stays inside them, the hard limits afterwards change little
}


def windows(over, present, stands, margin):
    """Windows [a, b) of frames to correct: frames `over` widened by `margin` frames, merged, clipped to the runs in which the player is
    present, and widened over a stand of a foot that reaches at most `margin` frames past them (a longer stand stays cut: the foot then
    stays where it stands). Returns (a, b, pinned_start, pinned_end): an end is pinned (its
    correction is zero) unless it is the start or end of the player's run."""
    out = []
    for a0, b0 in segments(present, 1):
        wide = np.zeros(b0 - a0, bool)
        for t in np.flatnonzero(over[a0:b0]):
            wide[max(0, t - margin):t + margin + 1] = True
        for side in stands:
            for s, e in segments(stands[side][a0:b0], 1):
                if wide[s:e].any() and (~wide[s:e]).sum() <= margin:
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


def two_bone(hip, knee, target, thigh, shin):
    """Knee and ankle (n, 3) of a leg whose ankle goes to `target`, with the thigh and shin lengths (n,), the knee in the plane of hip,
    target and the given knee. A target out of reach gets the nearest reachable point on the line from the hip."""
    d = target - hip
    dist = np.linalg.norm(d, axis=-1, keepdims=True)
    dn = d / np.maximum(dist, 1e-9)
    thigh, shin = thigh[:, None], shin[:, None]
    reach = np.clip(dist, np.abs(thigh - shin) + 1e-4, thigh + shin - 1e-4)
    along = (thigh ** 2 - shin ** 2 + reach ** 2) / (2 * reach)
    pole = knee - hip
    pole = pole - np.sum(pole * dn, axis=-1, keepdims=True) * dn
    pole = pole / np.maximum(np.linalg.norm(pole, axis=-1, keepdims=True), 1e-9)
    return hip + dn * along + pole * np.sqrt(np.maximum(thigh ** 2 - along ** 2, 0)), hip + dn * reach


def planted(out, solved, base, stands):
    """Standing feet where the solve put them (the limits may have moved them a little): the ankle back to its solved place, heel and
    toe at their place against it as before the correction, the knee by a two-bone solve in its plane with the frame's own thigh and shin
    lengths. All arrays per frame: out, solved, base (N, 20, 3), stands per foot (N,)."""
    out = out.copy()
    for side, stand in stands.items():
        f = np.flatnonzero(stand)
        if not len(f):
            continue
        hip, knee, ankle = (I[side + n] for n in ("Hip", "Knee", "Ankle"))
        thigh = np.linalg.norm(base[f, knee] - base[f, hip], axis=-1)
        shin = np.linalg.norm(base[f, ankle] - base[f, knee], axis=-1)
        out[f, knee], out[f, ankle] = two_bone(out[f, hip], out[f, knee], solved[f, ankle], thigh, shin)
        for joint in (I[side + "Heel"], I[side + "Toe"]):
            out[f, joint] = out[f, ankle] + base[f, joint] - base[f, ankle]
        out[f] = in_range(out[f], base[f], side)
    return out


def in_range(joints, base, side):
    """A replanted leg (feature 028 T016) within the range table, the ankle where it is: a knee overstretched beyond the table bends as
    far forwards instead (mirrored to the front of the hip–ankle line, the hips' forward part only, so its lengths and the ankle stay),
    and heel and toe of a foot beyond the table turn into it (as tools/range_projection.py turns them). Frames within the table stay
    exactly as they were. joints, base (n, 20, 3)."""
    out = joints.copy()
    hip, knee, ankle, heel, toe = (I[side + n] for n in ("Hip", "Knee", "Ankle", "Heel", "Toe"))
    over = np.nan_to_num(np.asarray(joint_angles.angles(out)[f"knee.extension.{side}"], float)) > _EXTENSION
    if over.any():
        f = np.flatnonzero(over)
        left = out[f, I["lHip"]] - out[f, I["rHip"]]
        up = _unit(out[f, I["neck"]] - out[f, I["pelvis"]])
        line = _unit(out[f, ankle] - out[f, hip])
        # Match joint_angles._leg: its sagittal axis is the hips-left axis
        # projected square to the thigh. For the hip–ankle line, line × left
        # gives the corresponding forward normal, including oblique legs.
        fwd = np.cross(line, left)
        fallback = np.cross(_unit(left), up)
        fwd = np.where(np.linalg.norm(fwd, axis=-1, keepdims=True) > 1e-9, fwd, fallback)
        fwd = _unit(fwd - np.sum(fwd * line, axis=-1, keepdims=True) * line)
        perp = out[f, knee] - out[f, hip]
        perp = perp - np.sum(perp * line, axis=-1, keepdims=True) * line
        out[f, knee] = out[f, knee] - 2 * np.minimum(np.sum(perp * fwd, axis=-1, keepdims=True), 0) * fwd
    turn = np.zeros(len(out), bool)
    for key, excess in joint_ranges.excess(joint_angles.angles(out), pose_limits.TABLE).items():
        if key.startswith("ankle.") and key.endswith("." + side):
            turn |= np.nan_to_num(np.asarray(excess, float)) > 0
    if turn.any():
        f = np.flatnonzero(turn)
        # Project only the ankle against the leg that planted() keeps. A full
        # projection may change the thigh and shank before limiting the foot;
        # copying that foot back would use a discarded reference leg.
        kept = pose_limits.directions_of(out[f])
        up = kept[:, I["neck"]]
        left = _unit(kept[:, I["lHip"]] - kept[:, I["rHip"]])
        fwd = np.cross(left, up)
        range_projection._foot(kept, side, 1.0 if side == "l" else -1.0,
                               kept[:, knee], kept[:, ankle], up, left, fwd,
                               range_projection._entries(pose_limits.TABLE))
        heel_len = np.linalg.norm(base[f, heel] - base[f, ankle], axis=-1, keepdims=True)
        toe_len = np.linalg.norm(base[f, toe] - base[f, heel], axis=-1, keepdims=True)
        out[f, heel] = out[f, ankle] + kept[:, heel] * heel_len
        out[f, toe] = out[f, heel] + kept[:, toe] * toe_len
    return out


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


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


def _step(normal, gradient, free, damping):
    """The damped Gauss-Newton step: the free unknowns form a banded system, the few stand unknowns border it (Schur complement)."""
    a11 = normal[:free, :free]
    band = _banded(a11)
    band[-1] += damping
    factor = cholesky_banded(band, check_finite=False)
    border = normal[:free, free:].toarray()
    y = cho_solve_banded((factor, False), np.column_stack([-gradient[:free], border]), check_finite=False)
    if normal.shape[0] == free:
        return y[:, 0]
    schur = normal[free:, free:].toarray() + damping * np.eye(normal.shape[0] - free) - border.T @ y[:, 1:]
    tail = dense_solve(schur, -gradient[free:] - border.T @ y[:, 0], assume_a="pos")
    return np.r_[y[:, 0] - y[:, 1:] @ tail, tail]


def solve(window, z0, iterations=ITERATIONS):
    """Levenberg-Marquardt on the window's problem. The free unknowns of a frame couple only with those of the next two frames, so the
    normal equations are banded and solved directly (an iterative inner solver needed hundreds of steps per solve: the overlap weighs
    far more than the closeness); the unknowns of standing feet are solved apart."""
    z = z0.copy()
    r = window.residuals(z)
    cost, damping = r @ r, 1e-6
    for _ in range(iterations):
        jac = window.jacobian(z)
        gradient = jac.T @ r
        normal = (jac.T @ jac).tocsc()
        while True:
            try:
                step = _step(normal, gradient, window.free, damping)
                moved = window.residuals(z + step)
                if moved @ moved < cost:
                    break
            except LinAlgError:
                pass
            damping *= 10
            if damping > 1e6:
                return z
        z = z + step
        excess = moved[:len(window.f)].max(initial=0.0) / window.w["overlap"]
        done = (excess < SETTLED and cost - moved @ moved < 0.01 * cost) or np.abs(step).max() < 1e-5
        r, cost, damping = moved, moved @ moved, max(damping / 10, 1e-9)
        if done:
            break
    return z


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
        if not len(moving):
            depth = body_model.depths(body_model.place(model, out, k), pairs)
            return out, depth
        target = TARGET - np.array([extra.get(key, 0.0) for key in zip(*rows)])
        window = Window(model, base, k, lo, hi, moving, stands, weights, rows, target, lambda j, f: limited(j, lengths, lean[f]))
        if hi > lo:
            solved = window.joints(solve(window, window.unknowns_of(window.correction(out))))
            out = base.copy()
            corrected = base[lo:hi] + limited(solved[lo:hi], lengths, lean[lo:hi]) - plain[lo:hi]
            # standing feet planted last: limits after the planting would move them again (on the demo scene a largest frame change of
            # 22 cm instead of 8 cm); the few interventions of the limits this leaves are reported (limitsHit)
            out[lo:hi] = planted(corrected, solved[lo:hi], base[lo:hi], {side: stand[lo:hi] for side, stand in stands.items()})
        depth = body_model.depths(body_model.place(model, out, k), pairs)
        if not (depth > TOLERANCE).any():
            break
        for key, over in zip(zip(*rows), window.depths(window.unknowns_of(window.correction(out))) - TOLERANCE):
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
