"""scene_poses.relative_to_stored: joints relative to the rounded ground position keep their place on the pitch (027 US3)."""
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import scene_poses


class RelativeToStoredTest(unittest.TestCase):
    def test_a_standing_foot_stays_put_on_the_rounded_path(self):
        T = 50
        pos = np.column_stack([np.linspace(0, 1.234, T), np.linspace(2.0, 2.567, T)])
        world_foot = np.array([0.5, 2.3, 0.05])
        joints = np.zeros((T, 20, 3))
        joints[:, 3] = world_foot - np.column_stack([pos, np.zeros(T)])
        stored = np.round(pos / 0.01) * 0.01
        out = scene_poses.relative_to_stored(joints, pos, 0.01)
        shown = out[:, 3] + np.column_stack([stored, np.zeros(T)])
        np.testing.assert_allclose(shown, np.tile(world_foot, (T, 1)), atol=1e-12)
        np.testing.assert_allclose(out[:, :, 2], joints[:, :, 2])

    def test_absent_frames_stay_absent(self):
        pos = np.array([[0.004, 0.0], [np.nan, np.nan]])
        joints = np.zeros((2, 20, 3))
        joints[1] = np.nan
        out = scene_poses.relative_to_stored(joints, pos, 0.01)
        self.assertTrue(np.isnan(out[1]).all())
        self.assertAlmostEqual(out[0, 0, 0], 0.004)


if __name__ == "__main__":
    unittest.main()
