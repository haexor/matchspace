#!/usr/bin/env python3
"""Raw body-model readings of a scene for the liveliness measurement (helper module).

The pose step (tools/scene_poses.py) keeps, per player, what the body model read before any smoothing or limit: bone directions in
world axes, the player's height in the image, how much of the box another player covers, and the pelvis relative to the middle of
the ankles, and the ground point its feet give (the player's place on the pitch as read). The scene output writes them to `motion/raw.npz` (local, next to the poses); tools/motion_report.py compares them with the
motion the viewer plays. File layout: specs/018-natural-motion/data-model.md. Tests: tests/test_motion_raw.py.
"""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import body_pose  # noqa: E402
import overlap  # noqa: E402
import pose_limits  # noqa: E402

FILE = "motion/raw.npz"


def coverage(body: dict) -> np.ndarray:
    """Per row of the body readings: the largest share of its box covered by the box of another person in the same frame and lens."""
    out = np.zeros(len(body["player"]))
    by_frame = {}
    for r, (f, lens) in enumerate(zip(body["frame"], body["lens"])):
        by_frame.setdefault((int(f), int(lens)), []).append(r)
    for rows in by_frame.values():
        for r in rows:
            out[r] = max((overlap.covered_share(body["box"][r], body["box"][o]) for o in rows if o != r), default=0.0)
    return out


def readings(body: dict, entity_id: str, total: int, cam, rays, names: list, covered: np.ndarray, lens_names=("left", "right")) -> dict:
    """Raw reading of one player: directions (total, 20, 3), height_px (total,), occluded (total,), pelvis_offset (total, 3); NaN where not read."""
    joints = body_pose.world_joints(body, entity_id, total, cam, rays, names, lens_names)
    height = np.full(total, np.nan)
    occluded = np.full(total, np.nan)
    ids = list(body["ids"])
    for r in np.flatnonzero(np.array([ids[p] for p in body["player"]]) == entity_id) if len(body["player"]) else []:
        f = int(body["frame"][r])
        if 0 <= f < total:
            height[f] = float(body["box"][r][3] - body["box"][r][1])
            occluded[f] = float(covered[r])
    ankles = (joints[:, names.index("lAnkle")] + joints[:, names.index("rAnkle")]) / 2
    return {"directions": pose_limits.directions_of(joints), "height_px": height, "occluded": occluded,
            "pelvis_offset": joints[:, names.index("pelvis")] - ankles}


def write(out_dir, ids: list, raw: dict, total: int, bones: list, fps: float, start: float) -> None:
    """motion/raw.npz for the player slots `ids` (in the order of the pose slots); players without a reading are NaN throughout."""
    P, B = len(ids), len(bones)
    directions = np.full((total, P, B, 3), np.nan, np.float32)
    height = np.full((total, P), np.nan, np.float32)
    occluded = np.full((total, P), np.nan, np.float32)
    offset = np.full((total, P, 3), np.nan, np.float32)
    ground = np.full((total, P, 2), np.nan, np.float32)
    for p, pid in enumerate(ids):
        if pid in raw:
            directions[:, p] = raw[pid]["directions"]
            height[:, p] = raw[pid]["height_px"]
            occluded[:, p] = raw[pid]["occluded"]
            offset[:, p] = raw[pid]["pelvis_offset"]
            if "ground" in raw[pid]:
                ground[:, p] = raw[pid]["ground"]
    path = Path(out_dir) / FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write.save_npz(path, ids=np.array(ids), directions=directions, bones=np.array(bones), height_px=height, occluded=occluded,
                          pelvis_offset=offset, ground=ground, fps=np.float32(fps), start=np.float64(start))


def merge(out_dir, merged: list) -> None:
    """Applies the joined tracks of tools/scene_fill.py ((kept id, absorbed id, frames)): the absorbed player's readings fill the
    frames of the kept one that have none; the absorbed id stays in the file (the scene no longer has it, the report skips it)."""
    path = Path(out_dir) / FILE
    if not merged or not path.exists():
        return
    data = dict(np.load(path))
    ids = list(data["ids"])
    for kept, absorbed, _ in merged:
        if kept not in ids or absorbed not in ids:
            continue
        k, a = ids.index(kept), ids.index(absorbed)
        empty = np.isnan(data["directions"][:, k, 1, 0])   # no neck direction: not read
        for key in ("directions", "height_px", "occluded", "pelvis_offset", "ground"):
            if key in data:
                data[key][empty, k] = data[key][empty, a]
    atomic_write.save_npz(path, **data)


def load(scene) -> dict | None:
    """Content of motion/raw.npz of a scene folder, or None."""
    path = Path(scene) / FILE
    return dict(np.load(path)) if path.exists() else None
