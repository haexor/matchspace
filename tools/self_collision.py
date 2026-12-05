"""Self-collision of the players of a scene: per player and pair of body parts that may not touch, the frames in which they overlap by
more than the touching tolerance and the deepest overlap (feature 026, research R9, contract specs/026-body-collision/contracts/self-collision.md).

Each player gets the body model of the preset their figure wears (tools/body_model.py), placed on their joints as the viewer fits the
figure. The same measure runs in tools/check_motion.py (rule "Body part in body part"), in tools/body_collision.py --measure and, with the
same formulas, in the viewer's figure check (web/app/lib/scene/self-collision.ts).
Tests: tests/test_self_collision.py.
"""
import json
from pathlib import Path

import numpy as np

import body_model
from synth_poses import NAMES

TOLERANCE = 0.01          # m: overlaps up to this count as touching (skin gives way; the volumes are approximations)
LISTING = Path(__file__).resolve().parent.parent / "web" / "models" / "player" / "presets.json"


def listing(path=None):
    """The presets listing (web/models/player/presets.json unless another is given)."""
    return json.loads(Path(path or LISTING).read_text())


def measure_joints(meta, players, joints, present, presets, tolerance=TOLERANCE):
    """The measure for the players (entities) with their joints (T, P, 20, 3) and presence (T, P). Returns (report, deepest overlap per
    frame and player (T, P; NaN where not measured), the pair of that overlap per frame and player (T, P; '' where none))."""
    T, P = present.shape
    deepest = np.full((T, P), np.nan)
    pair_of = np.full((T, P), "", dtype=object)
    report = {"tolerance": tolerance, "players": [], "total": {"overlapping": 0, "measured": 0}, "skipped": []}
    for p, entity in enumerate(players):
        preset = body_model.preset_of(meta, entity, presets)
        model = body_model.load(presets, preset)
        if model is None:
            report["skipped"].append({"id": entity["id"], "preset": preset, "reason": "no body model"})
            continue
        here = np.flatnonzero(present[:, p])
        entry = {"id": entity["id"], "preset": preset, "frames": int(len(here)), "pairs": []}
        report["players"].append(entry)
        if not len(here):
            continue
        j = joints[here, p]
        pairs = body_model.forbidden(model)
        placed = body_model.place(model, j, body_model.scale(model, j))
        depth = body_model.depths(placed, pairs)
        worst = depth.argmax(axis=1)
        deepest[here, p] = depth.max(axis=1)
        over = deepest[here, p] > tolerance
        pair_of[here[over], p] = [f"{placed.names[pairs[w][0]]}/{placed.names[pairs[w][1]]}" for w in worst[over]]
        for k, (a, b) in enumerate(pairs):
            frames = int((depth[:, k] > tolerance).sum())
            if frames:
                entry["pairs"].append({"pair": f"{placed.names[a]}/{placed.names[b]}", "frames": frames, "deepest": round(float(depth[:, k].max()), 4)})
        entry["pairs"].sort(key=lambda e: -e["frames"])
        report["total"]["overlapping"] += int(over.sum())
        report["total"]["measured"] += int(len(here))
    return report, deepest, pair_of


def load_poses(scene_dir):
    """meta, the players (entities), their joints (T, P, 20, 3) and presence (T, P) from a scene's pose chunks."""
    scene_dir = Path(scene_dir)
    meta = json.loads((scene_dir / "meta.json").read_text())
    poses = meta["poses"]
    players = [e for e in meta["entities"] if e["kind"] == "player"]
    chunks = []
    for k in range(poses["chunks"]):
        raw = np.fromfile(scene_dir / poses["path"].format(chunk=f"{k:03d}"), "<i2").reshape(-1, len(players), len(NAMES), 3)
        chunks.append(raw)
    raw = np.concatenate(chunks)[: meta["frames"]]
    present = (raw != poses["missing"]).all(axis=(2, 3))
    return meta, players, raw.astype(float) * poses["scale"], present


def measure(scene_dir, presets):
    """The measure of a built scene with the presets listing."""
    meta, players, joints, present = load_poses(scene_dir)
    return measure_joints(meta, players, joints, present, presets)[0]
