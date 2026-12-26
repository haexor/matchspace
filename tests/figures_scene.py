"""A small synthetic scene in the viewer's format, and a two-lens camera, shared by the tests of tools/figures/."""
import json
from pathlib import Path

import numpy as np

from tests import helpers
import veo_camera
from synth_poses import NAMES

MISSING = -32768
FRAMES = 100


def write_scene(folder: Path, paths: dict[str, np.ndarray], teams: dict[str, str] | None = None, filled: dict | None = None, chunk: int = 60) -> dict:
    """Writes meta.json, tracks.bin and poses/ (two chunks) of standing players. paths: {entity: (frames, 2) metres, NaN where missing}. Returns the meta."""
    frames = len(next(iter(paths.values())))
    entities = [{"id": name, "kind": "ball"} if name == "ball" else {"id": name, "kind": "player", "team": (teams or {}).get(name, "own")} for name in paths]
    players = [e["id"] for e in entities if e["kind"] == "player"]
    meta = {"fps": 25, "frames": frames, "pitch": {"length": 100, "width": 60}, "entities": entities,
            "tracks": {"file": "tracks.bin", "scale": 0.01, "missing": MISSING}, "filled": filled or {},
            "poses": {"path": "poses/{chunk}.bin", "chunks": -(-frames // chunk), "chunkFrames": chunk, "scale": 0.001, "missing": MISSING,
                      "skeleton": {"joints": [{"name": n} for n in NAMES]}}}
    (folder / "poses").mkdir(parents=True)
    (folder / "meta.json").write_text(json.dumps(meta))
    tracks = np.full((frames, len(entities), 3), MISSING, "<i2")
    poses = np.full((frames, len(players), len(NAMES), 3), MISSING, "<i2")
    standing = np.round(helpers.standing(frames) * 1000)
    for k, (name, xy) in enumerate(paths.items()):
        seen = ~np.isnan(xy[:, 0])
        tracks[seen, k, :2], tracks[seen, k, 2] = np.round(xy[seen] * 100), 0
        if name in players:
            poses[seen, players.index(name)] = standing[seen]
    tracks.tofile(folder / "tracks.bin")
    for k in range(meta["poses"]["chunks"]):
        poses[k * chunk:(k + 1) * chunk].tofile(folder / f"poses/{k:03d}.bin")
    return meta


def line(start: tuple[float, float], end: tuple[float, float], frames: int = FRAMES) -> np.ndarray:
    return np.linspace(start, end, frames)


def camera() -> dict:
    """Two lenses without distortion at (0, -40, 8), turned 35 degrees to the left and right and tilted down."""
    lenses = {}
    for name, turn in zip(veo_camera.LENSES, (np.radians(35), np.radians(-35))):
        forward = np.array([-np.sin(turn), np.cos(turn), -0.2]) / np.sqrt(1.04)
        right = np.array([np.cos(turn), np.sin(turn), 0])
        to_lens = np.stack([right, np.cross(forward, right), forward])
        lenses[name] = {"R": to_lens.T.tolist(), "t": [0, 0, 0], "K": [1000, 1000, 1024, 512], "dist": [0] * 6, "map": [0, 1, 0, 1, 5000, 1]}
    return veo_camera.prepare({"position": [0, -40, 8], "rotation": [0, 0, 0], "lensSize": [2048, 1024], "lenses": lenses,
                               "pitch": {"length": 100, "width": 60}})
