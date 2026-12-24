"""Conservative correction of one exported motion in pitch coordinates (metres, Z up)."""
import numpy as np

import collision_solver
import gait_measure
import joint_ranges
from scene_util import segments
from synth_poses import I

MAX_SHIFT = .05
PROTECT = 3
FEET = [I[s + part] for s in "lr" for part in ("Heel", "Toe")]


def flight_lift(stands: dict, speed: np.ndarray, allowed: np.ndarray, fps: float) -> np.ndarray:
    """Ballistic height between toe-off and touchdown, only across short running gaps."""
    lift = np.zeros(len(speed))
    left, right = stands["l"], stands["r"]
    for a, b in segments(~(left | right), 1):
        if not a or b == len(speed) or (b - a + 1) / fps > .2:
            continue
        if not allowed[a:b].all() or not (speed[a:b] > 3).all():
            continue
        if left[a - 1] == left[b] or right[a - 1] == right[b]:
            continue
        t = np.arange(1, b - a + 1) / fps
        lift[a:b] = 4.905 * t * ((b - a + 1) / fps - t)
    return lift


def support_pairs(world: np.ndarray, side: str, stand: np.ndarray, moving: np.ndarray):
    """Fixed start frames and pivot indices. Rolling may switch the pivot between pairs."""
    valid = np.zeros(len(world), bool)
    for a, b in segments(stand, 3):
        valid[a:b] = moving[a:b]
    t = np.flatnonzero(valid[1:] & valid[:-1])
    indices = np.array([I[side + "Heel"], I[side + "Toe"]])
    pivot = indices[np.argmin(world[t][:, indices, 2], axis=1)]
    keep = np.maximum(world[t, pivot, 2], world[t + 1, pivot, 2]) <= gait_measure.CONTACT
    return t[keep], pivot[keep]


def drift(world: np.ndarray, t: np.ndarray, pivot: np.ndarray) -> float:
    return float(np.linalg.norm(world[t + 1, pivot, :2] - world[t, pivot, :2], axis=1).sum())


def stabilize(world: np.ndarray, side: str, t: np.ndarray, pivot: np.ndarray, allowed: np.ndarray) -> None:
    """Anchor a whole run of contact pairs or leave it alone if any constraint regresses."""
    use = allowed[t] & allowed[t + 1]
    t, pivot = t[use], pivot[use]
    for group in np.split(np.arange(len(t)), np.flatnonzero(np.diff(t) > 1) + 1):
        if not len(group):
            continue
        rows, points = t[group], pivot[group]
        start, stop = rows[0], rows[-1] + 2
        base = world[start:stop]
        if joint_ranges.rule(base)[0].any():
            continue
        steps = world[rows + 1, points, :2] - world[rows, points, :2]
        offset = -np.vstack([np.zeros(2), np.cumsum(steps, axis=0)])
        offset -= np.median(offset, axis=0)
        offset *= MAX_SHIFT / np.maximum(MAX_SHIFT, np.linalg.norm(offset, axis=1, keepdims=True))
        # Taper near the boundaries so the correction does not snap into the swing.
        idx = np.arange(len(base))
        offset *= np.minimum(1., np.minimum(idx + 1, len(base) - idx) / 2)[:, None]
        goal = base.copy()
        goal[:, I[side + "Ankle"], :2] += offset
        solved = collision_solver.planted(base, goal, base, {side: np.ones(len(base), bool)})
        if not np.isfinite(solved).all() or joint_ranges.rule(solved)[0].any():
            continue
        if np.any(solved[:, FEET, 2] < np.minimum(base[:, FEET, 2], 0) - 1e-6):
            continue
        if drift(solved, rows - start, points) < drift(base, rows - start, points):
            base[:] = solved


def correct(world: np.ndarray, xy: np.ndarray, fps: float, span: slice, contacts: list) -> tuple[np.ndarray, dict]:
    present = np.isfinite(world).all(axis=(1, 2)) & np.isfinite(xy).all(axis=1)
    if not present[span].all():
        raise ValueError("Incomplete subject motion")
    pace, stands = gait_measure.stances(world, xy, present, fps, I)
    inside = np.zeros(len(world), bool)
    inside[span] = True
    allowed = inside.copy()
    for f in contacts:
        allowed[max(0, f - PROTECT):f + PROTECT + 1] = False
    result = world.copy()
    stable = allowed & ~joint_ranges.rule(world)[0]
    report = dict(pairs=0, driftBefore=0., driftAfter=0., supports={})
    for side in "lr":
        t, joint = support_pairs(world, side, stands[side], inside & (pace > 1))
        report["supports"][side] = np.column_stack([t, joint]).tolist()
        report["pairs"] += len(t)
        report["driftBefore"] += drift(world, t, joint)
        stabilize(result, side, t, joint, stable)
        report["driftAfter"] += drift(result, t, joint)
    # Apply once after all pose rebuilds. Preserve any height already present.
    lift = flight_lift(stands, pace, allowed, fps)
    low = result[:, FEET, 2].min(axis=1)
    extra = np.where(lift > 0, np.maximum(0, lift - np.maximum(0, low)), 0)
    result[:, :, 2] += extra[:, None]
    report["flights"] = [[a, b, float(extra[a:b].max())] for a, b in segments(extra > 0, 1)]
    for name, joints in (("Before", world), ("After", result)):
        report["violations" + name] = (np.flatnonzero(joint_ranges.rule(joints[span])[0]) + span.start).tolist()
        report["minFloor" + name] = float(joints[span, :, 2].min())
    return result, report
