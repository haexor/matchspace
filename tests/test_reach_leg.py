"""foot_planting.reach_leg: the two-bone leg solve shared by planted feet and footfalls (023 T004)."""
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import foot_planting as fp
from synth_poses import I

LENGTHS = {"lKnee": 0.42, "lAnkle": 0.4, "rKnee": 0.42, "rAnkle": 0.4}


def standing():
    """One frame: hips 0.9 m high, the left knee a little in front (x forward, y left, z up)."""
    w = np.zeros((1, 20, 3))
    w[0, I["lHip"]] = (0.0, 0.1, 0.9)
    w[0, I["rHip"]] = (0.0, -0.1, 0.9)
    w[0, I["lKnee"]] = (0.05, 0.1, 0.48)
    w[0, I["lAnkle"]] = (0.0, 0.1, 0.08)
    return w


class ReachLegTest(unittest.TestCase):
    def test_reaches_a_target_in_range_with_the_bone_lengths_kept(self):
        w = standing()
        target = np.array([[0.15, 0.1, 0.15]])          # 0.77 m from the hip, the leg is 0.82 m
        knee, ankle = fp.reach_leg(w, "l", target, LENGTHS)
        np.testing.assert_allclose(ankle, target, atol=1e-6)
        self.assertAlmostEqual(float(np.linalg.norm(knee[0] - w[0, I["lHip"]])), 0.42, places=6)
        self.assertAlmostEqual(float(np.linalg.norm(ankle[0] - knee[0])), 0.4, places=6)

    def test_bends_the_knee_forwards(self):
        knee, _ = fp.reach_leg(standing(), "l", np.array([[0.0, 0.1, 0.25]]), LENGTHS)
        self.assertGreater(knee[0, 0], 0.1)                     # in front of the hip-ankle line

    def test_a_target_out_of_reach_gives_the_nearest_point_on_the_line(self):
        w = standing()
        _, ankle = fp.reach_leg(w, "l", np.array([[0.0, 0.1, -1.0]]), LENGTHS)
        self.assertAlmostEqual(float(np.linalg.norm(ankle[0] - w[0, I["lHip"]])), 0.82 - 1e-3, places=6)
        self.assertAlmostEqual(float(ankle[0, 0]), 0.0, places=6)

    def test_a_target_at_the_hip_does_not_fail(self):
        w = standing()
        knee, ankle = fp.reach_leg(w, "l", w[:, I["lHip"]].copy(), LENGTHS)
        self.assertTrue(np.isfinite(knee).all() and np.isfinite(ankle).all())


def turned_knee(off, turn):
    """standing() with the left knee `off` (m) beside the hip-ankle line, turned `turn`° from straight ahead towards the left."""
    w = standing()
    a = np.radians(turn)
    w[0, I["lKnee"]] = (off * np.cos(a), 0.1 + off * np.sin(a), 0.48)
    return w


def knee_turn(knee):
    """Degrees the solved knee lies to the left of straight ahead, seen along the hip-ankle line of standing()'s left leg."""
    return float(np.degrees(np.arctan2(knee[0, 1] - 0.1, knee[0, 0])))


class ReachLegTurnTest(unittest.TestCase):
    """027 US3: the knee keeps its sideways turn only where the pose shows it; a nearly straight knee's turn is noise."""

    def test_a_nearly_straight_knee_bends_straight_ahead(self):
        knee, _ = fp.reach_leg(turned_knee(0.015, 60.0), "l", np.array([[0.0, 0.1, 0.25]]), LENGTHS)
        self.assertLess(abs(knee_turn(knee)), 5.0)

    def test_a_clearly_bent_knee_keeps_its_turn(self):
        knee, _ = fp.reach_leg(turned_knee(0.12, 30.0), "l", np.array([[0.0, 0.1, 0.25]]), LENGTHS)
        self.assertAlmostEqual(knee_turn(knee), 30.0, delta=1.0)


if __name__ == "__main__":
    unittest.main()
