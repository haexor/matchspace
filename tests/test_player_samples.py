"""Samples of every player from the video at regular times (tools/player_samples.py, owner request 2026-12-02)."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import player_samples as ps  # noqa: E402


class CropTest(unittest.TestCase):
    def test_cut_out_has_mask_as_alpha_and_padding(self):
        image = np.zeros((50, 40, 3), np.uint8)
        image[10:30, 15:25] = (0, 0, 200)
        mask = np.zeros((50, 40), bool)
        mask[10:30, 15:25] = True
        cut, box = ps.crop(image, mask, pad=2)
        self.assertEqual(box, [13, 8, 14, 24])
        self.assertEqual(cut.shape, (24, 14, 4))
        self.assertEqual(cut[0, 0, 3], 0)
        self.assertEqual(cut[12, 7, 3], 255)
        self.assertEqual(tuple(cut[12, 7, :3]), (0, 0, 200))

    def test_padding_stays_inside_the_picture(self):
        mask = np.zeros((20, 20), bool)
        mask[0:5, 17:20] = True
        _, box = ps.crop(np.zeros((20, 20, 3), np.uint8), mask, pad=4)
        self.assertEqual(box, [13, 0, 7, 9])

    def test_empty_mask_gives_none(self):
        self.assertIsNone(ps.crop(np.zeros((5, 5, 3), np.uint8), np.zeros((5, 5), bool)))


class MeasureTest(unittest.TestCase):
    def test_nothing_measurable_without_keypoints(self):
        image = np.full((60, 30, 3), 120, np.uint8)
        mask = np.ones((60, 30), bool)
        out = ps.measure(image, mask, np.zeros((17, 3)))
        self.assertEqual(out, {"faceSkin": None, "limbSkin": None, "shirt": None, "shorts": None, "socks": None})


if __name__ == "__main__":
    unittest.main()
