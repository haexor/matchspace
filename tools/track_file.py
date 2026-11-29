"""Reads the paths file of a scene (tracks.bin): int16 triples (x, y, z) per frame and entity, in metres NaN where missing.

One reader for every tool that looks at a finished scene or at the base match: tools/game_analysis.py, tools/player_rating.py,
tools/scene_finder.py, tools/jersey_eval.py, tools/scene_overlay.py, tools/scene_positions.py, tools/veo_ball.py, tools/check_motion.py.
The file layout is described in meta.json under "tracks": file name, scale (m per unit) and the marker for a missing value.
Each coordinate is judged on its own: x and y are always missing together, z is also missing alone (players of own scenes have no height).
Tests: tests/test_track_file.py.
"""
from pathlib import Path

import numpy as np

BYTES_PER_FRAME = 2 * 3     # int16 times (x, y, z), per entity


def read_raw(folder, meta: dict, first: int = 0, count: int | None = None) -> np.ndarray:
    """Raw int16 values (count, entities, 3) of the frames first .. first + count (all frames from `first` on if count is None).
    Only this window is read. A file that ends before the window does is an error (ValueError)."""
    entities = len(meta["entities"])
    count = meta["frames"] - first if count is None else count
    want = count * entities * 3
    raw = np.fromfile(Path(folder) / meta["tracks"]["file"], "<i2", count=want, offset=first * entities * BYTES_PER_FRAME)
    if raw.size != want:
        raise ValueError(f"{meta['tracks']['file']} ends early: {raw.size // (entities * 3)} of {count} frames from frame {first} on")
    return raw.reshape(count, entities, 3)


def to_metres(raw: np.ndarray, meta: dict) -> np.ndarray:
    """Raw values in metres as float; NaN wherever the coordinate is the missing marker."""
    tracks = meta["tracks"]
    metres = raw.astype(float) * tracks["scale"]
    metres[raw == tracks["missing"]] = np.nan
    return metres


def read_tracks(folder, meta: dict, first: int = 0, count: int | None = None) -> np.ndarray:
    """Positions (count, entities, 3) float in metres of the frames first .. first + count; NaN where a coordinate is missing."""
    return to_metres(read_raw(folder, meta, first, count), meta)
