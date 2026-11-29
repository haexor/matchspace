"""scene_positions.load_game maps the scene start to the vendor's clock with the alignment's time offset."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import scene_positions

BASE_FPS = 25
SCALE = 0.01


def write_base(folder: Path, frames: int) -> dict:
    """A base match with one player whose x position (in raw units) equals the frame number, and a ball."""
    meta = {"fps": BASE_FPS, "frames": frames,
            "periods": [{"id": 1, "startFrame": 0, "endFrame": frames - 1, "videoStartS": 100.0, "clockStartS": 0}],
            "entities": [{"id": "own-7", "kind": "player", "team": "own", "number": 7}, {"id": "ball", "kind": "ball"}],
            "tracks": {"file": "tracks.bin", "scale": SCALE, "missing": -32768}}
    raw = np.zeros((frames, 2, 3), "<i2")
    raw[:, 0, 0] = np.arange(frames)
    (folder / "meta.json").write_text(json.dumps(meta))
    raw.tofile(folder / "tracks.bin")
    return meta


def run_at(folder: Path, start: float, offset: float):
    return SimpleNamespace(n=50, fps=BASE_FPS, det_path=str(folder / "scene.det.json"), start=start, no_veo=False,
                           align={"timeOffsetS": offset})


class OffsetTest(unittest.TestCase):
    def load(self, offset):
        with tempfile.TemporaryDirectory() as tmp:
            base_dir, out_dir = Path(tmp) / "base", Path(tmp) / "out"
            base_dir.mkdir()
            write_base(base_dir, 400)
            observed = SimpleNamespace(where=None, obs={}, keepers=set())
            return scene_positions.load_game(run_at(Path(tmp), 100.0, offset), observed, base_dir, out_dir)

    def test_without_an_offset_the_scene_starts_at_the_period_start(self):
        game = self.load(0.0)
        self.assertAlmostEqual(game.xy[0, 0, 0], 0 * SCALE)

    def test_vendor_time_is_video_time_plus_the_offset(self):
        game = self.load(1.0)       # one second later on the vendor's clock = 25 frames further
        self.assertAlmostEqual(game.xy[0, 0, 0], 25 * SCALE)
        self.assertAlmostEqual(game.clock_start, 1.0)


if __name__ == "__main__":
    unittest.main()
