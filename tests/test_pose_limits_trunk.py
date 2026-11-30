import math
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import pose_limits as pl
from synth_poses import I
from tests.test_motion_signals import standing, tilt_pelvis


def pelvis_tilt(d):
    """Hip line against the plane square to the trunk (deg)."""
    hips = d[:, I["lHip"]] - d[:, I["rHip"]]
    hips /= np.linalg.norm(hips, axis=1, keepdims=True)
    return np.degrees(np.arcsin((hips * d[:, I["neck"]]).sum(-1)))


def with_legs(d):
    d = d.copy()
    for s in "lr":
        d[:, I[s + "Knee"]] = d[:, I[s + "Ankle"]] = (0, 0, -1)
        d[:, I[s + "Heel"]], d[:, I[s + "Toe"]] = (0, -0.6, -0.8), (0, 1, 0)
        d[:, I[s + "Elbow"]] = d[:, I[s + "Wrist"]] = (0, 0, -1)
    d[:, I["head"]], d[:, I["nose"]] = (0, 0, 1), (0, 0.95, -0.3)
    return d


class PelvisTiltTest(unittest.TestCase):
    def test_a_hip_drop_within_the_human_range_is_kept(self):
        d = with_legs(tilt_pelvis(standing(3), np.array([0.0, 12.0, -8.0])))
        np.testing.assert_allclose(pelvis_tilt(pl.limit_directions(d, freedom=np.ones(len(d)))), [0, 12, -8], atol=1e-6)

    def test_a_tilt_beyond_the_range_is_capped(self):
        d = with_legs(tilt_pelvis(standing(2), np.array([30.0, -45.0])))
        np.testing.assert_allclose(pelvis_tilt(pl.limit_directions(d, freedom=np.ones(len(d)))), [20, -20], atol=1e-6)

    def test_hips_stay_opposite_unit_vectors(self):
        out = pl.limit_directions(with_legs(tilt_pelvis(standing(1), np.array([10.0]))), freedom=np.ones(1))
        np.testing.assert_allclose(out[:, I["lHip"]], -out[:, I["rHip"]])
        self.assertAlmostEqual(float(np.linalg.norm(out[0, I["lHip"]])), 1.0)

    def test_tilt_is_measured_against_a_leaning_trunk(self):
        d = with_legs(standing(1))
        r = math.radians(15)
        d[:, I["neck"]] = (math.sin(r), 0, math.cos(r))      # trunk leans sideways, hips stay level in the world
        tilt = pelvis_tilt(pl.limit_directions(d, freedom=np.ones(len(d))))
        self.assertAlmostEqual(abs(float(tilt[0])), 15.0, delta=0.5)   # level hips under a trunk leaning 15° = 15° against the trunk



def shoulders(d, droop_l, droop_r):
    """Shoulder joints hanging droop degrees below the base of the neck (upright trunk, shoulder line along x)."""
    d = d.copy()
    for side, sign, deg in (("l", -1.0, droop_l), ("r", 1.0, droop_r)):
        r = np.radians(deg)
        d[:, I[side + "Shoulder"]] = (sign * np.cos(r), 0, -np.sin(r))
    return d


def droop(d, side):
    return float(np.degrees(np.arcsin(-d[0, I[side + "Shoulder"], 2])))


class ShoulderLiftTest(unittest.TestCase):
    def test_a_shrug_is_kept_within_the_fixed_shoulder_width(self):
        d = shoulders(with_legs(standing(5)), 18.0, 18.0)
        d[4:] = shoulders(d[4:], 16.5, 16.5)                         # one frame with both shoulders raised by 1.5°
        out = pl.limit_directions(d, freedom=np.ones(len(d)))
        self.assertAlmostEqual(droop(out[4:], "l"), 16.5, places=4)
        width = np.abs(out[:, I["lShoulder"], 0] - out[:, I["rShoulder"], 0])
        self.assertLessEqual(width.max() / np.median(width) - 1, pl.SHRUG_WIDTH + 1e-9)

    def test_rest_droop_is_unchanged(self):
        out = pl.limit_directions(shoulders(with_legs(standing(1)), 18.0, 18.0), freedom=np.ones(1))
        self.assertAlmostEqual(droop(out, "l"), 18.0, places=4)

    def test_lift_and_drop_beyond_the_range_are_capped(self):
        d = shoulders(with_legs(standing(5)), 18.0, 18.0)
        d[3:4] = shoulders(d[3:4], -30.0, -30.0)
        d[4:] = shoulders(d[4:], 50.0, 50.0)
        out = pl.limit_directions(d, freedom=np.ones(len(d)))
        width = np.abs(out[:, I["lShoulder"], 0] - out[:, I["rShoulder"], 0])
        self.assertAlmostEqual(width[3] / width[0] - 1, pl.SHRUG_WIDTH, places=6)
        self.assertAlmostEqual(1 - width[4] / width[0], pl.SHRUG_WIDTH, places=6)

    def test_one_raised_shoulder_tilts_the_line_without_extra_lift(self):
        out = pl.limit_directions(shoulders(with_legs(standing(1)), 8.0, 28.0), freedom=np.ones(1))
        line = out[0, I["lShoulder"]] - out[0, I["rShoulder"]]
        self.assertGreater(line[2], 0.05)                                         # left side higher
        self.assertAlmostEqual(droop(out, "l") + droop(out, "r"), 36.0, delta=1.0)



class WithoutReadingTest(unittest.TestCase):
    def test_without_a_reading_pelvis_square_and_shoulders_at_rest(self):
        d = shoulders(with_legs(tilt_pelvis(standing(2), np.array([12.0, 12.0]))), 5.0, 5.0)
        out = pl.limit_directions(d)
        np.testing.assert_allclose(pelvis_tilt(out), [0, 0], atol=1e-6)
        self.assertAlmostEqual(droop(out, "l"), 18.0, places=4)

    def test_freedom_fades_the_tilt_in(self):
        d = with_legs(tilt_pelvis(standing(3), np.array([12.0, 12.0, 12.0])))
        np.testing.assert_allclose(pelvis_tilt(pl.limit_directions(d, freedom=np.array([0.0, 0.5, 1.0]))), [0, 6, 12], atol=1e-6)

    def test_fade_weights_a_stretch_of_readings(self):
        read = np.zeros(30, bool)
        read[5:25] = True
        w = pl.fade(read)
        self.assertEqual(w[0], 0.0)
        self.assertAlmostEqual(w[15], 1.0)
        self.assertTrue(0 < w[6] < 1)


if __name__ == "__main__":
    unittest.main()
