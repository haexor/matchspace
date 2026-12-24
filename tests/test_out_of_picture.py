"""Tests for tools/out_of_picture.py."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import out_of_picture  # noqa: E402


class OutOfPictureTest(unittest.TestCase):
    """The picture shows x > 0; beside it is x = -1 (left), there is no right side."""
    @staticmethod
    def picture(frame, point):
        return (np.array([-1.0, point[1]]), np.array([np.nan, np.nan])) if point[0] > 0 else None

    def test_a_filled_start_waits_beside_the_picture_without_a_jump(self):
        fps, total = 25, 200
        xy = np.column_stack([np.full(total, 3.0), np.zeros(total)])
        filled = np.arange(total) < 150
        self.assertEqual(out_of_picture.keep_out_of_picture(xy, filled, self.picture, fps), [(0, 149)])
        self.assertLess((xy[:100, 0] > 0).sum(), 5)
        np.testing.assert_allclose(xy[150:], [[3.0, 0.0]] * 50)
        self.assertLessEqual(np.linalg.norm(np.diff(xy, axis=0), axis=1).max() * fps, out_of_picture.RETURN_SPEED + 1e-6)

    def test_someone_lost_in_the_middle_of_the_picture_stays(self):
        xy = np.column_stack([np.full(100, 40.0), np.zeros(100)])
        before = xy.copy()
        self.assertEqual(out_of_picture.keep_out_of_picture(xy, np.arange(100) >= 50, self.picture, 25), [])
        np.testing.assert_array_equal(xy, before)

    def test_a_gap_inside_the_track_is_not_moved(self):
        xy = np.column_stack([np.full(200, 3.0), np.zeros(200)])
        filled = (np.arange(200) >= 50) & (np.arange(200) < 150)
        self.assertEqual(out_of_picture.keep_out_of_picture(xy, filled, self.picture, 25), [])


if __name__ == "__main__":
    unittest.main()
