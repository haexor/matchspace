import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import motion_smoothing as sm
import pose_limits as pl
from synth_poses import I
from tests.test_pose_limits_smoothing import dipping, lean


class SwapTest(unittest.TestCase):
    def test_a_mostly_covered_box_is_not_trusted(self):
        q = sm.quality([150, 150, 150], [0.0, 0.5, sm.SWAP_COVER], [1, 1, 1])
        self.assertGreater(q[1], 0)
        self.assertEqual(q[2], 0.0)

    def test_a_dip_read_while_covered_in_a_duel_gets_the_fixed_smoothing(self):
        d, _ = dipping()
        covered = np.zeros(len(d))
        covered[30:55] = 0.8                       # the duel: the other player covers most of the box
        q = sm.quality(np.full(len(d), 150.0), covered, np.ones(len(d)))
        np.testing.assert_allclose(lean(pl.smooth_directions(d, 25, q))[36:48], lean(pl._fixed_filter(d, 25))[36:48], atol=1e-9)
        self.assertEqual(I["neck"], 1)


if __name__ == "__main__":
    unittest.main()
