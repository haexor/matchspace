"""visible_faults.leg_sideways: legs that swing sideways seen from above (feature 027 US3, the owner on the US3 clips)."""
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
from tests.helpers import standing
import visible_faults as vf
from synth_poses import I

DEG = np.pi / 180


def bent_knee(turn=0.0, bend=60.0, frames=3):
    """Standing; the left shank bent back by `bend`° about a hinge turned by `turn`° from the trunk's left axis (front is −y)."""
    p = standing(frames)
    knee = p[0, I["lKnee"]]
    length = np.linalg.norm(p[0, I["lAnkle"]] - knee)
    back = np.array([np.sin(turn * DEG), np.cos(turn * DEG), 0.0])   # turn 0: straight back (+y)
    shank = np.cos(bend * DEG) * np.array([0, 0, -1.0]) + np.sin(bend * DEG) * back
    p[:, I["lAnkle"]] = knee + length * shank
    p[:, I["lHeel"]] = p[:, I["lAnkle"]] + (0, 0.05, -0.05)
    p[:, I["lToe"]] = p[:, I["lAnkle"]] + (0, -0.12, -0.05)
    return p


def thigh_out(angle, frames=3):
    """Standing; the whole left leg turned `angle`° out to the left about the hip."""
    p = standing(frames)
    hip = p[0, I["lHip"]]
    c, s = np.cos(angle * DEG), np.sin(angle * DEG)
    for name in ("lKnee", "lAnkle", "lHeel", "lToe"):
        v = p[:, I[name]] - hip
        p[:, I[name]] = hip + np.stack([c * v[:, 0] - s * v[:, 2], v[:, 1], s * v[:, 0] + c * v[:, 2]], axis=1)
    return p


class LegSidewaysTest(unittest.TestCase):
    def check(self, p, moving=True):
        return vf.leg_sideways(p, np.full(len(p), moving))

    def test_straight_legs_and_a_knee_bending_back_pass(self):
        for p in (standing(), bent_knee(turn=0.0), bent_knee(turn=20.0)):
            found, value, _ = self.check(p)
            self.assertFalse(found.any())

    def test_a_knee_bending_sideways_is_found(self):
        found, value, label = self.check(bent_knee(turn=50.0))
        self.assertTrue(found.all())
        np.testing.assert_allclose(value, 50.0 - vf.PLANE, atol=0.5)
        self.assertEqual(label[0], "l knee plane")

    def test_a_nearly_straight_knee_has_no_plane(self):
        found, _, _ = self.check(bent_knee(turn=80.0, bend=10.0))
        self.assertFalse(found.any())

    def test_a_thigh_far_out_is_found_one_a_little_out_not(self):
        found, value, label = self.check(thigh_out(35.0))
        self.assertTrue(found.all())
        np.testing.assert_allclose(value, 35.0 - vf.SPREAD, atol=0.5)
        self.assertEqual(label[0], "l thigh out")
        found, _, _ = self.check(thigh_out(10.0))
        self.assertFalse(found.any())

    def test_standing_still_counts_nothing(self):
        found, _, _ = self.check(bent_knee(turn=60.0), moving=False)
        self.assertFalse(found.any())


if __name__ == "__main__":
    unittest.main()
