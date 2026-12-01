"""A keypoint just inside the region's right or bottom edge rounds onto the next pixel (tools/fidelity_measure.assign_masks)."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import fidelity_measure as fm  # noqa: E402


class EdgeKeypoint(unittest.TestCase):
    def test_keypoint_rounding_past_the_edge_is_left_out(self):
        mask = np.zeros((20, 30), bool)
        mask[5:15, 10:20] = True
        kp = np.zeros((17, 3))
        kp[:4] = [(12, 6, 0.9), (17, 8, 0.9), (14, 12, 0.9), (29.6, 19.7, 0.9)]   # the last one rounds to (30, 20): outside
        self.assertEqual(fm.assign_masks([mask], {"a": kp}), {"a": 0})


if __name__ == "__main__":
    unittest.main()
