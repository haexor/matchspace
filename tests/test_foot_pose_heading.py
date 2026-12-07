"""foot_pose.heading under a bent knee (027 US3): the foot points across the knee's hinge axis however far the knee bends, so the foot
of a running leg does not spin while the shank lies nearly level behind the thigh."""
import unittest

import numpy as np

from tests import helpers
import foot_pose
from synth_poses import I

DEG = np.pi / 180
FWD, DOWN, LEFT = np.array([0, -1.0, 0]), np.array([0, 0, -1.0]), np.array([1.0, 0, 0])


def leg(bends, thigh=30.0, wobble=0.0, turn=0.0):
    """Standing figure (front −y) whose left thigh swings `thigh`° forward and whose knee bends by each of `bends` (°, one per frame) in
    the forward plane; the shank tilts `wobble`° sideways, alternately per frame (noisy keypoints); the whole leg turned `turn`° about
    the vertical, outwards."""
    T = len(bends)
    j = helpers.standing(T)
    c, s = np.cos(turn * DEG), np.sin(turn * DEG)
    fwd = c * FWD + s * LEFT
    side = np.cross(DOWN, fwd) * -1.0                      # left of the turned forward
    a = thigh * DEG
    t = np.cos(a) * DOWN + np.sin(a) * fwd
    j[:, I["lKnee"]] = j[:, I["lHip"]] + 0.45 * t
    for k, b in enumerate(bends):
        sk = np.cos(a - b * DEG) * DOWN + np.sin(a - b * DEG) * fwd
        tilt = wobble * DEG * (-1) ** k
        sk = np.cos(tilt) * sk + np.sin(tilt) * side
        j[k, I["lAnkle"]] = j[k, I["lKnee"]] + 0.42 * sk / np.linalg.norm(sk)
    return j


def yaw(h):
    """Degrees the heading turns from the figure's forward (−y) towards its left (+x, outwards for the left foot)."""
    return np.degrees(np.arctan2(h[:, 0], -h[:, 1]))


class HingeHeadingTest(unittest.TestCase):
    def test_the_foot_points_forward_at_every_knee_bend(self):
        h = foot_pose.heading(leg(np.linspace(0, 150, 31)), "l")
        np.testing.assert_allclose(yaw(h), foot_pose.FOOT_OUT / DEG, atol=1.0)

    def test_a_wobbling_shank_does_not_spin_the_foot_of_a_deeply_bent_knee(self):
        for bend in (60.0, 100.0, 130.0):
            h = foot_pose.heading(leg(np.full(12, bend), wobble=5.0), "l")
            step = np.degrees(np.arccos(np.clip((h[1:] * h[:-1]).sum(-1), -1, 1)))
            self.assertLess(float(step.max()), 12.0, bend)

    def test_a_leg_turned_outwards_turns_the_foot_with_it(self):
        h = foot_pose.heading(leg(np.full(4, 60.0), turn=25.0), "l")
        np.testing.assert_allclose(yaw(h), 25.0 + foot_pose.FOOT_OUT / DEG, atol=1.0)

    def test_a_knee_bent_the_wrong_way_takes_the_trunk_forward(self):
        h = foot_pose.heading(leg(np.full(4, -40.0), turn=25.0), "l")
        np.testing.assert_allclose(yaw(h), foot_pose.FOOT_OUT / DEG, atol=1.0)


if __name__ == "__main__":
    unittest.main()
