import math
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import pose_fit as pf
from synth_poses import I
from tests.test_motion_signals import standing

FPS, T = 25, 100


def upright():
    d = standing(T)
    d[:, I["lHeel"]] = d[:, I["rHeel"]] = (-0.6, 0, -0.8)
    d[:, I["lToe"]] = d[:, I["rToe"]] = (1, 0, 0)
    return d


def lean(d, axis):
    return np.degrees(np.arcsin((d[:, I["neck"]] * axis).sum(-1)))


class FollowThroughTest(unittest.TestCase):
    present = np.ones(T, bool)

    def test_straight_run_at_constant_speed_is_unchanged(self):
        d = upright()
        out = pf.follow_through(d, np.zeros(T), np.full(T, 5.0), FPS, self.present)
        np.testing.assert_allclose(out, d, atol=1e-12)

    def test_leans_into_a_left_curve_up_to_the_cap(self):
        heading = np.arange(T) / FPS * 1.0                 # 1 rad/s at 5 m/s: 5 m/s² sideways, 27° wanted, 25° allowed
        out = pf.follow_through(upright(), heading, np.full(T, 5.0), FPS, self.present)
        left = np.stack([-np.sin(heading), np.cos(heading), np.zeros(T)], axis=1)
        self.assertAlmostEqual(float(lean(out, left)[50]), 25.0, delta=0.5)

    def test_a_gentle_curve_leans_by_the_balance_angle(self):
        heading = -np.arange(T) / FPS * 0.4                # to the right: 0.4 rad/s at 4 m/s = 1.6 m/s²
        out = pf.follow_through(upright(), heading, np.full(T, 4.0), FPS, self.present)
        left = np.stack([-np.sin(heading), np.cos(heading), np.zeros(T)], axis=1)
        self.assertAlmostEqual(float(lean(out, left)[50]), -math.degrees(math.atan(1.6 / 9.81)), delta=0.3)

    def test_leans_forwards_when_speeding_up(self):
        speed = np.clip(np.arange(T) / FPS * 2.0, 0, 6)     # 2 m/s² up to 6 m/s
        out = pf.follow_through(upright(), np.zeros(T), speed, FPS, self.present)
        fwd = np.tile([1.0, 0, 0], (T, 1))
        self.assertAlmostEqual(float(lean(out, fwd)[40]), math.degrees(math.atan(2 / 9.81)), delta=0.5)
        self.assertAlmostEqual(float(lean(out, fwd)[95]), 0.0, delta=0.5)

    def test_feet_stay_flat(self):
        out = pf.follow_through(upright(), np.arange(T) / FPS, np.full(T, 5.0), FPS, self.present)
        np.testing.assert_allclose(out[:, I["lToe"]], upright()[:, I["lToe"]])


if __name__ == "__main__":
    unittest.main()
