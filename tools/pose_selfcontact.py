"""Arms and hands not through the player's own trunk or head (helper module for tools/scene_poses.py).

Poses read from the video know the trunk only as a line: hands in front of the belly, behind the back or at the hip often lie inside it. The
avatar then shows the forearm straight through the shirt (spikes, dark flames at the hem and hip). Here the trunk is placed as an elliptic cylinder around the line
pelvis–neck (dimensions from the avatar mesh), each arm gets its thickness, and elbow and wrist are rotated outwards until nothing lies
inside the trunk any more. The head is a sphere around the middle of the ears: a hand on the head or behind it touches it, a forearm
does not pass through it. Bone lengths stay, only the direction changes, and only as much as necessary.

Axes as in tools/pose_limits.py: poses (T, 20, 3) in the order synth_poses.NAMES, z up.

tools/scene_poses.py applies it when building a scene. For a finished scene that was built without this step (without recomputing the poses):
    .venv/bin/python tools/pose_selfcontact.py SCENE_DIR OUTPUT_DIR
"""
import argparse
import json
import shutil
from pathlib import Path

import numpy as np

import atomic_write
from scene_util import unit
from synth_poses import I, NAMES

TORSO_REF = 0.57              # m: pelvis to neck on the avatar mesh; the dimensions below apply to it and are scaled with the player's trunk length
HALF_WIDTH = 0.135            # m: half trunk width (waist, chest)
HIP_HALF_WIDTH = 0.18         # m: half width in the hip area (thighs stick out sideways)
HIP_ZONE = 0.12               # m: up to this height above the pelvis the hip width applies
HALF_DEPTH = 0.10             # m: half trunk depth
CENTRE = 0.01                 # m: the centre of the trunk lies this far in front of the line pelvis–neck
TOP = 0.42                    # m: above this it is the shoulder, the arm attaches there
UPPER_RADIUS = 0.05           # m: thickness of upper arm including sleeve
FORE_RADIUS = 0.04            # m: thickness of forearm and hand
HAND = 0.5                    # hand length as a share of the forearm: the hand extends beyond the wrist
UPPER = (0.35, 0.65, 1.0)     # sample points along the upper arm (share of the length from the shoulder)
FORE = (0.25, 0.5, 0.75, 1.0, 1.0 + HAND)
HEAD_RADIUS = 0.095          # m: skull around the middle of the ears (half head width of a youth, hair not counted)
PASSES = 6
MAX_STEP = 0.15               # m: a joint moves at most this far per pass


def frame(p):
    """Trunk axes per frame: (up, left, forward, scale) from pelvis, neck and hip line; p: (T, 20, 3)."""
    up = unit(p[:, I["neck"]] - p[:, I["pelvis"]])
    left = p[:, I["lHip"]] - p[:, I["rHip"]]
    left = unit(left - (left * up).sum(-1, keepdims=True) * up)
    fwd = np.cross(left, up)
    scale = np.linalg.norm(p[:, I["neck"]] - p[:, I["pelvis"]], axis=-1) / TORSO_REF
    return up, left, fwd, scale


def locate(points, p, axes):
    """Points (T, 3) in the trunk system: (left, forward − centre, height) in metres of the avatar mesh (divided by the trunk scale)."""
    up, left, fwd, scale = axes
    r = points - p[:, I["pelvis"]]
    return np.stack([(r * left).sum(-1), (r * fwd).sum(-1), (r * up).sum(-1)], axis=-1) / scale[:, None] - np.array([0, CENTRE, 0])


def inside(local, radius):
    """Penetration depth into the trunk (m, 0 = outside) and direction outwards (left, forward) per point; local: (T, 3) from `locate`."""
    lat, dep, h = local[:, 0], local[:, 1], local[:, 2]
    a = np.where(h < HIP_ZONE, HIP_HALF_WIDTH, HALF_WIDTH) + radius
    b = HALF_DEPTH + radius
    q = (lat / a) ** 2 + (dep / b) ** 2
    active = (h >= 0.0) & (h <= TOP) & (q < 1.0)
    radial = np.hypot(lat, dep)
    # Point on the centre line: direction undefined, push towards the side of the greater width
    out = np.stack([np.where(radial > 1e-6, lat, 1.0), np.where(radial > 1e-6, dep, 0.0)], axis=-1)
    out = out / np.maximum(np.linalg.norm(out, axis=-1, keepdims=True), 1e-9)
    depth = np.where(active, radial * (1.0 / np.sqrt(np.maximum(q, 1e-9)) - 1.0), 0.0)
    return depth, out


def inside_head(points, p, radius):
    """Penetration depth into the head sphere (m, 0 = outside) and unit direction outwards per point; points: (T, 3), p: (T, 20, 3)."""
    r = points - p[:, I["head"]]
    dist = np.linalg.norm(r, axis=-1)
    depth = np.maximum(0.0, HEAD_RADIUS + radius - dist)
    out = r / np.maximum(dist, 1e-9)[:, None]
    return np.nan_to_num(depth), np.nan_to_num(out)


def penetration(p):
    """Greatest penetration depth into the trunk per frame and arm: (T, 2) in m (left, right). NaN frames give 0."""
    axes = frame(p)
    depth = np.zeros((len(p), 2))
    for k, side in enumerate("lr"):
        s, e, w = (p[:, I[side + n]] for n in ("Shoulder", "Elbow", "Wrist"))
        for t in UPPER:
            q = s + t * (e - s)
            depth[:, k] = np.maximum(depth[:, k], inside(locate(q, p, axes), UPPER_RADIUS)[0] * axes[3])
            depth[:, k] = np.maximum(depth[:, k], inside_head(q, p, UPPER_RADIUS)[0])
        for t in FORE:
            q = e + t * (w - e)
            depth[:, k] = np.maximum(depth[:, k], inside(locate(q, p, axes), FORE_RADIUS)[0] * axes[3])
            depth[:, k] = np.maximum(depth[:, k], inside_head(q, p, FORE_RADIUS)[0])
    return np.nan_to_num(depth)


def keep_arms_out(p, passes=PASSES):
    """Poses (T, 20, 3) with arms outside the trunk; NaN frames are kept. Does not modify p, returns a copy."""
    out = p.copy()
    ok = ~np.isnan(p[:, I["neck"], 0])
    if not ok.any():
        return out
    x = out[ok]
    for _ in range(passes):
        axes = frame(x)
        up, left, fwd, scale = axes
        moved = False
        for side in "lr":
            s, e, w = (x[:, I[side + n]].copy() for n in ("Shoulder", "Elbow", "Wrist"))
            upper, fore = np.linalg.norm(e - s, axis=-1, keepdims=True), np.linalg.norm(w - e, axis=-1, keepdims=True)
            push_e, push_w = np.zeros_like(e), np.zeros_like(w)
            for t in UPPER:
                q = s + t * (e - s)
                depth, out_dir = inside(locate(q, x, axes), UPPER_RADIUS)
                step = (out_dir[:, :1] * left + out_dir[:, 1:] * fwd) * (depth * scale)[:, None] / t
                push_e = np.where(np.linalg.norm(step, axis=-1, keepdims=True) > np.linalg.norm(push_e, axis=-1, keepdims=True), step, push_e)
                depth, out_dir = inside_head(q, x, UPPER_RADIUS)
                step = out_dir * depth[:, None] / t
                push_e = np.where(np.linalg.norm(step, axis=-1, keepdims=True) > np.linalg.norm(push_e, axis=-1, keepdims=True), step, push_e)
            for t in FORE:
                q = e + t * (w - e)
                depth, out_dir = inside(locate(q, x, axes), FORE_RADIUS)
                step = (out_dir[:, :1] * left + out_dir[:, 1:] * fwd) * (depth * scale)[:, None] / t
                push_w = np.where(np.linalg.norm(step, axis=-1, keepdims=True) > np.linalg.norm(push_w, axis=-1, keepdims=True), step, push_w)
                depth, out_dir = inside_head(q, x, FORE_RADIUS)
                step = out_dir * depth[:, None] / t
                push_w = np.where(np.linalg.norm(step, axis=-1, keepdims=True) > np.linalg.norm(push_w, axis=-1, keepdims=True), step, push_w)
            if not (np.linalg.norm(push_e, axis=-1).any() or np.linalg.norm(push_w, axis=-1).any()):
                continue
            moved = True
            cap = lambda v: v * np.minimum(1.0, MAX_STEP / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9))   # noqa: E731
            e2 = s + unit(e + cap(push_e) - s) * upper
            w2 = e2 + unit(w + cap(push_w) - e2) * fore
            x[:, I[side + "Elbow"]], x[:, I[side + "Wrist"]] = e2, w2
        if not moved:
            break
    out[ok] = x
    return out


def fix_scene(scene, out):
    """Rework the pose files of a finished scene (viewer format) with `keep_arms_out`; the rest of the scene is copied. Returns: (frames before, after) with an arm in the trunk."""
    scene, out = Path(scene), Path(out)
    meta = json.loads((scene / "meta.json").read_text())
    poses = meta["poses"]
    shutil.copytree(scene, out, dirs_exist_ok=True)
    players = sum(1 for e in meta["entities"] if e["kind"] == "player")
    before = after = 0
    for k in range(poses["chunks"]):
        path = out / poses["path"].format(chunk=f"{k:03d}")
        raw = np.fromfile(path, "<i2").reshape(-1, players, len(NAMES), 3)
        arr = np.where(raw == poses["missing"], np.nan, raw * poses["scale"])
        frames = min(len(arr), meta["frames"] - k * poses["chunkFrames"])
        fixed = arr.copy()
        for p in range(players):
            poses_for_player = arr[:frames, p]
            torso = np.linalg.norm(poses_for_player[:, I["neck"]] - poses_for_player[:, I["pelvis"]], axis=1)
            # Completed scenes do not store scene_poses' down mask. Low pelvis or wrists at floor height identify the ground poses.
            grounded = ((poses_for_player[:, I["pelvis"], 2] < torso)
                        | (poses_for_player[:, I["lWrist"], 2] < 0.12)
                        | (poses_for_player[:, I["rWrist"], 2] < 0.12))
            editable = ~grounded
            fixed_player = poses_for_player.copy()
            fixed_player[editable] = keep_arms_out(poses_for_player[editable])
            fixed[:frames, p] = fixed_player
            before += int((penetration(arr[:frames, p]) > 0.03).any(axis=1).sum())
            after += int((penetration(fixed[:frames, p]) > 0.03).any(axis=1).sum())
        values = np.where(np.isnan(fixed), poses["missing"], np.clip(np.round(np.nan_to_num(fixed) / poses["scale"]), -32767, 32767)).astype("<i2")
        atomic_write.atomic_write(path, values.tofile)
    return before, after


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene")
    ap.add_argument("output")
    a = ap.parse_args()
    before, after = fix_scene(a.scene, a.output)
    print(f"Player frames with an arm more than 3 cm inside the trunk or head: {before} -> {after}  ({a.output})")
