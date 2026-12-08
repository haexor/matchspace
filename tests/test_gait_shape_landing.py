"""gait_shape at touchdown (feature 028 T011, research R3): a shank read folded back through the whole swing must not turn over in one
frame when the stance range takes over at touchdown; the knee straightens at the end of the swing instead, as a runner's does."""
import unittest

import numpy as np

from tests.test_gait_shape import FPS, knee, walk
import gait_shape as gs
import foot_pose
import pose_limits
from synth_poses import I

TURN = 1000.0       # degrees per second: foot_pose.TURN, half the motion check's "Bone spin" (2000°/s)


class LandingTest(unittest.TestCase):
    def test_a_shank_folded_through_the_swing_lands_without_spinning(self):
        d, pos = walk(seconds=4.0, speed=3.0, crouch=110.0)     # knees read folded back 110° all the time
        out, _ = gs.shape(d, pos, FPS, np.zeros(len(d)))
        lengths = pose_limits.bone_lengths(1.75)
        placed = foot_pose.place(pose_limits.build(out, lengths), pos, lengths, FPS)
        for side in "lr":
            shank = placed[:, I[side + "Knee"]] - placed[:, I[side + "Ankle"]]
            shank /= np.maximum(np.linalg.norm(shank, axis=1, keepdims=True), 1e-12)
            rate = np.degrees(np.arccos(np.clip(np.sum(shank[1:] * shank[:-1], axis=1), -1, 1))) * FPS
            with self.subTest(side=side):
                self.assertLessEqual(np.nanmax(rate), TURN + 1e-6, np.round(rate, 1))

    def test_the_stance_knee_is_still_brought_into_its_range(self):
        d, pos = walk(seconds=4.0, speed=3.0, crouch=110.0)
        out, counts = gs.shape(d, pos, FPS, np.zeros(len(d)))
        self.assertGreater(counts["stance"], 0)
        for side in "lr":
            self.assertLess(np.nanmin(knee(out, side)[FPS:-FPS]), 60.0)   # jog stance range 25–50°


if __name__ == "__main__":
    unittest.main()
