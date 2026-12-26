import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import body_pose as bp
from figures import best_views


def body(turn: float) -> np.ndarray:
    """MHR70 points of someone who looks along `turn` (radians, 0 = +x)."""
    points = np.zeros((70, 3))
    for side, y in (("L", 0.2), ("R", -0.2)):
        points[getattr(bp, f"{side}_SHOULDER")] = 0, y, 0.5
        points[getattr(bp, f"{side}_HIP")] = 0, y / 2, 0
    points[bp.NOSE] = 0.15, 0, 0.7
    points[[bp.L_EAR, bp.R_EAR]] = (0, 0.07, 0.7), (0, -0.07, 0.7)
    c, s = np.cos(turn), np.sin(turn)
    return points @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])


class BestViewsTest(unittest.TestCase):
    """The camera stands at -y; the player turns by a quarter every ten frames: front, their left side, back, their right side."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        (self.folder / "view").mkdir()
        turns = np.repeat(np.radians([-90, 180, 90, 0]), 10)
        points = np.full((40, 70, 2), 150.0)
        points[:, 0], points[:, 1] = (100, 60), (200, 340)
        self.obs = {"occluded": np.zeros(40), "rel": np.stack([body(t) for t in turns]), "k2": points, "C": np.full((40, 3), [0, -40, 8]), "track": np.zeros((40, 2)),
                    "view_scale": 1.0, "view_frame": np.arange(40)}
        noise = np.random.default_rng(0).integers(0, 255, (400, 300, 3), np.uint8)
        for f in range(40):
            picture = noise if f % 10 == 4 else cv2.GaussianBlur(noise, (0, 0), 3)
            cv2.imwrite(str(self.folder / "view" / f"{f:04d}.jpg"), picture)

    def best(self):
        np.savez(self.folder / "obs.npz", **self.obs)
        return best_views.best(self.folder)

    def test_every_side_comes_from_its_frames_and_the_sharp_picture_wins(self):
        self.assertEqual({view: crop.frame for view, crop in self.best().items()}, {"front": 4, "left": 14, "back": 24, "right": 34})

    def test_a_covered_or_unseen_side_is_left_out(self):
        self.obs["occluded"][10:20], self.obs["occluded"][20:30] = 0.2, np.nan
        self.assertEqual(sorted(self.best()), ["front", "right"])

    def test_the_crop_has_a_margin_and_an_overview_shows_it(self):
        crops = self.best()
        self.assertEqual(crops["front"].height, 280)
        self.assertEqual(crops["front"].picture.shape[:2], (340 + 35 - 10, 200 + 50 - 50))
        self.assertEqual(best_views.overview({"a": crops, "b": {}}).shape, (240, 1800, 3))
        self.assertEqual(crops["front"].note()["frame"], 4)


if __name__ == "__main__":
    unittest.main()
