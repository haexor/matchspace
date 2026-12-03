"""Feet pass of the pose step (stage 5 of tools/veo_scene.py; 023 US2, research R4).

After the pose pass has fixed every player's directions and path (tools/scene_poses.py), this pass sets the feet:
- standing and slow frames: foot_planting.plant_feet holds standing feet and takes single steps, as before;
- moving frames (tools/footfalls.py): the feet stand on footprints for the duty factor of the pace and swing from one to the next; the
  legs reach them with foot_planting.reach_leg, and the upper body rises and falls with the steps (bounce). Its directions stay.
Then the final limits (keeping the height of the moving body, so a runner's flight stays in the air), the arms out of the own trunk and,
for players without body-model readings, heel and toe from the image.

Tests: tests/test_scene_feet.py.
"""
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d

sys.path.insert(0, str(Path(__file__).parent))
import foot_fit  # noqa: E402
import foot_planting  # noqa: E402
import footfalls  # noqa: E402
import pose_limits  # noqa: E402
import pose_selfcontact  # noqa: E402
from pose_limits import CLEARANCE, I  # noqa: E402
from scene_util import segments  # noqa: E402

EDGE = 5                # frames over which the footfall motion fades in and out at the ends of a moving stretch
BASE_SMOOTH = 0.5       # s: the pelvis height the bounce rides on is the stored one, smoothed this much (sigma)
HELD = 0.03             # m: a lowering from this much counts as a bounce held back by reach
KNEE_LEAD = 0.2         # m: the leg solve's knee hint lies this far towards the toes from the middle of the leg
LEGS = [I[s + n] for s in "lr" for n in ("Knee", "Ankle", "Heel", "Toe")]
UPPER = [j for j in range(len(CLEARANCE)) if j not in LEGS]


@dataclass
class Player:
    """What the feet pass needs of one player from the pose pass."""
    slot: int
    entity: int
    id: str
    pos: np.ndarray             # (T, 2) final path
    measured: np.ndarray        # (T, 2) path at the end of the pose pass: everything read from the video (for the path bound, SC-007)
    d: np.ndarray               # (T, 20, 3) bone directions
    lengths: dict
    down: np.ndarray            # (T,) on the ground (falling, lying, getting up)
    allowed: object             # lean limit per frame or one value
    freedom: object             # pelvis tilt and shrug where the body model read the player (pose_limits.fade) or None
    seen: np.ndarray            # (T,) the pose is read from the video
    read_by_model: bool         # the body model read this player somewhere (then heel and toe are not set from the image)
    foot_image: tuple = None    # (foot points, lens) at the output pace for tools/foot_fit.py, or None


def _edges(a, b, present):
    """Weight (b - a,) of the footfall motion: fades over EDGE frames where the stretch borders frames of the same appearance."""
    n = b - a
    t = np.arange(n, dtype=float)
    w = np.ones(n)
    if a > 0 and present[a - 1]:
        w = np.minimum(w, (t + 1) / (EDGE + 1))
    if b < len(present) and present[b]:
        w = np.minimum(w, (n - t) / (EDGE + 1))
    return w * w * (3 - 2 * w)


def carry(stored, planted, pos, pace, fps, lengths, seen=None):
    """Footfall motion of one moving stretch. stored: (n, 20, 3) joints of the pose pass, planted: the same after plant_feet (both
    grounded, relative to pos (n, 2)). Returns the joints (n, 20, 3) relative to pos, the plan and counters."""
    n = len(pos)
    lift3 = np.column_stack([pos, np.zeros(n)])[:, None]
    size = footfalls.leg_size(lengths)
    plan = footfalls.schedule(stored + lift3, pos, pace, fps, seen, size=size)
    world = planted + lift3
    feet, stance = footfalls.foot_paths(plan, world, pace, lengths)
    pelvis = world[:, I["pelvis"], 2]
    rise = gaussian_filter1d(pelvis, BASE_SMOOTH * fps, mode="nearest") + footfalls.bounce(plan.phase, pace, plan.duty, size) - pelvis
    hips = {s: world[:, I[s + "Hip"]] + np.column_stack([np.zeros((n, 2)), rise]) for s in "lr"}
    feet, rolled = footfalls.pivot_to_reach(feet, stance, hips, lengths)
    half = int(round(fps * np.sqrt(size) / float(np.median(footfalls.table(footfalls.equal_pace(pace, size), footfalls.RATE)))))
    drop = footfalls.reach_drop(hips, {s: feet[s][0] for s in "lr"}, lengths, half, stance)
    rise = rise - drop
    new = world.copy()
    new[:, UPPER, 2] += rise[:, None]
    for s in "lr":
        ankle, heel, toe = feet[s]
        toward = toe[:, :2] - heel[:, :2]           # the knee points over the toes
        toward /= np.maximum(np.linalg.norm(toward, axis=1, keepdims=True), 1e-9)
        new[:, I[s + "Knee"]] = (new[:, I[s + "Hip"]] + ankle) / 2 + KNEE_LEAD * np.column_stack([toward, np.zeros(n)])
        knee, reached = foot_planting.reach_leg(new, s, ankle, lengths)
        miss = reached - ankle                    # out of reach: the foot follows the ankle
        new[:, I[s + "Knee"]], new[:, I[s + "Ankle"]] = knee, reached
        new[:, I[s + "Heel"]], new[:, I[s + "Toe"]] = heel + miss, toe + miss
    new -= lift3
    counts = Counter(footfalls=len(plan.falls), anchored=sum(f.anchored for f in plan.falls), read=sum(f.read for f in plan.falls),
                     held=int((drop > HELD).sum()), rolled=rolled, frames=n)
    return new, plan, counts


def walk(joints, pos, fps, lengths, down=None, seen=None):
    """Feet of one player. joints: (T, 20, 3) grounded, relative to pos (T, 2); NaN where absent. down: frames on the ground (left as
    they are); seen: frames whose pose is read from the video. Returns joints, the weight (T,) of the footfall motion per frame,
    counters and the slip of plant_feet (before, after, frames)."""
    T = len(joints)
    down = np.zeros(T, bool) if down is None else down
    seen = np.zeros(T, bool) if seen is None else seen
    planted, before, after, count = foot_planting.plant_feet(joints, pos, fps, lengths, skip=down)
    out, weight, counts = planted.copy(), np.zeros(T), Counter()
    present = ~np.isnan(pos[:, 0]) & ~np.isnan(joints[:, 0, 0])
    pace = np.full(T, np.nan)
    for a, b in segments(present, 8):
        pace[a:b] = foot_planting.body_pace(pos[a:b], fps)
    for a, b in footfalls.moving_stretches(pace, present, fps, down):
        new, _, c = carry(joints[a:b], planted[a:b], pos[a:b], pace[a:b], fps, lengths, seen[a:b])
        w = _edges(a, b, present & ~down)
        out[a:b] = w[:, None, None] * new + (1 - w[:, None, None]) * planted[a:b]
        weight[a:b] = w
        counts.update(c)
    return out, weight, counts, (before, after, count)


def settle(joints, weight, lengths, allowed, freedom):
    """Final limits on the finished feet; the foot yields. Where the footfall motion holds (weight > 0) the body keeps its height (a
    runner's flight stays in the air) and is only lifted where something would go below the grass; elsewhere the lowest point rests on
    the grass as before."""
    d = pose_limits.limit_directions(pose_limits.directions_of(joints), allowed, pose_limits.caps_only(freedom))
    built = pose_limits.build(d, lengths)
    keep = weight > 0
    if keep.any():
        held = built + (joints[:, I["pelvis"], 2] - built[:, I["pelvis"], 2])[:, None, None] * np.array([0, 0, 1.0])
        low = (held[:, :, 2] - CLEARANCE).min(axis=1)
        held[:, :, 2] -= np.minimum(np.nan_to_num(low), 0)[:, None]
        built = np.where(keep[:, None, None], held, built)
    return built


def finish(p, fps, cam=None, rays=None, names=None):
    """Feet pass of one player (Player): walk, settle, arms out of the trunk, heel and toe from the image. Returns joints (T, 20, 3)
    grounded relative to p.pos, the weight of the footfall motion, counters (gait and slip) and the foot frames set from the image."""
    joints = pose_limits.build(p.d, p.lengths)
    out, weight, counts, (before, after, count) = walk(joints, p.pos, fps, p.lengths, p.down, p.seen)
    out = settle(out, weight, p.lengths, p.allowed, p.freedom)
    out = np.where(p.down[:, None, None], out, pose_selfcontact.keep_arms_out(out))   # on the ground: different position, stays
    fed = 0
    if p.foot_image is not None and not p.read_by_model and cam is not None:   # heel and toe from the image, not on footprints
        fitted, fed = foot_fit.apply(out, p.pos, p.foot_image[0], p.foot_image[1], cam, names, rays)
        out = np.where(weight[:, None, None] > 0, out, fitted)
    counts.update(slipBefore=before, slipAfter=after, slipFrames=count)
    return out, weight, counts, fed


def path_bound(p):
    """Largest and mean deviation (m) of the final path from the measured one, and the frame of the largest; None without overlap."""
    dev = np.linalg.norm(p.pos - p.measured, axis=1)
    ok = ~np.isnan(dev)
    if not ok.any():
        return None
    worst = int(np.nanargmax(dev))
    return {"largest": float(dev[worst]), "mean": float(dev[ok].mean()), "frame": worst, "frames": int(ok.sum())}


PATH_BOUND = (0.15, 0.05)   # m: largest per frame, mean (SC-007)


def gait_meta(gait, path, fps):
    """Counters of the feet pass for meta.motion.gait and the printed lines (contracts/cli.md), with a warning per player over the bound."""
    falls = int(gait.get("footfalls", 0))
    frames = sum(b["frames"] for b in path.values())
    meta = {"footfalls": falls, "anchored": round(gait.get("anchored", 0) / max(falls, 1), 3), "read": round(gait.get("read", 0) / max(falls, 1), 3),
            "bounceYield": int(gait.get("held", 0)), "movingFrames": int(gait.get("frames", 0)),
            "pathLargest": round(max((b["largest"] for b in path.values()), default=0.0), 3),
            "pathMean": round(sum(b["mean"] * b["frames"] for b in path.values()) / max(frames, 1), 3)}
    lines = [f"Gait: {falls} footfalls ({meta['anchored']:.0%} timed by the video, {meta['read']:.0%} placed on the read ankle), "
             f"bounce held back by reach in {meta['bounceYield']} frames",
             f"Path bound: largest deviation from the measured position {meta['pathLargest']:.2f} m, mean {meta['pathMean']:.3f} m "
             f"(bound {PATH_BOUND[0]} / {PATH_BOUND[1]})"]
    for pid, b in sorted(path.items(), key=lambda kv: -kv[1]["largest"]):
        if b["largest"] > PATH_BOUND[0]:
            lines.append(f"  warning: {pid} is {b['largest']:.2f} m from its measured position at {b['frame'] / fps:.2f} s of the scene")
    return meta, lines
