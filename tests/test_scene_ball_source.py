"""scene_positions.load_game states where the ball path really comes from."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import scene_positions

FPS, FRAMES = 25, 50


def write_base(folder: Path) -> None:
    meta = {"fps": FPS, "frames": 400,
            "periods": [{"id": 1, "startFrame": 0, "endFrame": 399, "videoStartS": 100.0, "clockStartS": 0}],
            "entities": [{"id": "own-7", "kind": "player", "team": "own", "number": 7}, {"id": "ball", "kind": "ball"}],
            "tracks": {"file": "tracks.bin", "scale": 0.01, "missing": -32768}}
    (folder / "meta.json").write_text(json.dumps(meta))
    np.zeros((400, 2, 3), "<i2").tofile(folder / "tracks.bin")


class BallSourceTest(unittest.TestCase):
    def load(self, no_veo: bool, ball_file: bool):
        with tempfile.TemporaryDirectory() as tmp:
            base_dir = Path(tmp) / "base"
            base_dir.mkdir()
            write_base(base_dir)
            det = str(Path(tmp) / "scene.det.json")
            if ball_file:
                np.savez(f"{det}.ball.npz", pos=np.tile([[10.0, 5.0]], (FRAMES, 1)))
            run = SimpleNamespace(n=FRAMES, fps=FPS, det_path=det, start=100.0, no_veo=no_veo, align={"timeOffsetS": 0.0})
            observed = SimpleNamespace(where=[{}] * FRAMES, obs={}, keepers=set())
            return scene_positions.load_game(run, observed, base_dir, Path(tmp) / "out")

    def test_own_mode_without_a_ball_file_has_no_ball_path(self):
        game = self.load(no_veo=True, ball_file=False)
        self.assertEqual(game.ball_source, "none")
        self.assertTrue(np.isnan(game.xy[:, game.ball]).all())

    def test_third_party_mode_without_a_ball_file_uses_the_vendor_ball(self):
        self.assertEqual(self.load(no_veo=False, ball_file=False).ball_source, "Veo")

    def test_a_ball_file_from_the_video_is_the_video(self):
        for no_veo in (True, False):
            self.assertEqual(self.load(no_veo=no_veo, ball_file=True).ball_source, "Video")


if __name__ == "__main__":
    unittest.main()
