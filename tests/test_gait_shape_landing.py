"""gait_shape at touchdown (feature 028 T011, research R3): a shank read folded back through the whole swing must not turn over in one
frame when the stance range takes over at touchdown; the knee straightens at the end of the swing instead, as a runner's does."""
import unittest

import numpy as np

from tests.test_gait_shape import FPS, knee, walk
import gait_shape as gs

TURN = 1000.0       # degrees per second: foot_pose.TURN, half the motion check's "Bone spin" (2000°/s)


class LandingTest(unittest.TestCase):
    def test_a_shank_folded_through_the_swing_lands_without_spinning(self):
        d, pos = walk(seconds=4.0, speed=3.0, crouch=110.0)     # knees read folded back 110° all the time
        out, _ = gs.shape(d, pos, FPS, np.zeros(len(d)))
        for side in "lr":
            k = knee(out, side)
            rate = np.abs(np.diff(k)) * FPS
            with self.subTest(side=side):
                self.assertLessEqual(np.nanmax(rate[FPS:-FPS]), TURN + 1e-6, np.round(k[FPS:2 * FPS]))

    def test_the_stance_knee_is_still_brought_into_its_range(self):
        d, pos = walk(seconds=4.0, speed=3.0, crouch=110.0)
        out, counts = gs.shape(d, pos, FPS, np.zeros(len(d)))
        self.assertGreater(counts["stance"], 0)
        for side in "lr":
            self.assertLess(np.nanmin(knee(out, side)[FPS:-FPS]), 60.0)   # jog stance range 25–50°


if __name__ == "__main__":
    unittest.main()
