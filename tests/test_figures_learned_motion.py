import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import body_pose as bp
from figures import learned_motion as lm


class InputTest(unittest.TestCase):
    def test_gaps_are_blended_but_not_trusted(self):
        points = np.random.default_rng(1).uniform(100, 200, (10, 70, 2))
        points[:, bp.NOSE] = np.arange(10)[:, None]
        points[4:6] = np.nan
        occluded = np.zeros(10)
        occluded[4:6], occluded[8] = np.nan, 0.6
        coco, trust, box = lm.model_input(points, occluded)
        self.assertEqual(coco.shape, (10, 17, 2))
        np.testing.assert_allclose(coco[:, 0], np.arange(10)[:, None] * [1, 1])
        np.testing.assert_allclose(trust[[0, 4, 5, 8]], [0.95, 0, 0, 0.5])
        self.assertTrue((box[:, :2] < box[:, 2:]).all())

    def test_turns_between_two_frames(self):
        quarter = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.0]])
        half = lm.turn_at(np.stack([np.eye(3), quarter]), np.array([0.5])).as_rotvec()
        np.testing.assert_allclose(half, [[0, 0, np.pi / 4]], atol=1e-9)


if __name__ == "__main__":
    unittest.main()
