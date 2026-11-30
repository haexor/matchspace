import math
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import motion_signals as ms
from synth_poses import I

FPS = 25


def standing(T):
    """Bone directions (T, 20, 3) of an upright player facing +y (left = -x)."""
    d = np.zeros((T, 20, 3))
    d[:, I["neck"]] = (0, 0, 1)
    d[:, I["lHip"]], d[:, I["rHip"]] = (-1, 0, 0), (1, 0, 0)
    d[:, I["lShoulder"]], d[:, I["rShoulder"]] = (-0.95, 0, -0.31), (0.95, 0, -0.31)
    return d


def tilt_pelvis(d, deg):
    """Hip line tilted by deg per frame (left hip up for positive values)."""
    out = d.copy()
    r = np.radians(deg)
    out[:, I["lHip"]] = np.stack([-np.cos(r), np.zeros_like(r), np.sin(r)], axis=1)
    out[:, I["rHip"]] = -out[:, I["lHip"]]
    return out


class SeriesTest(unittest.TestCase):
    def test_upright_player_has_zero_angles(self):
        s = ms.series(standing(10), np.zeros((10, 3)))
        for part in ("trunkLean", "trunkPitch", "trunkTwist", "pelvisTilt", "shoulderTilt", "sideShift"):
            np.testing.assert_allclose(s[part], 0, atol=1e-9, err_msg=part)

    def test_pelvis_tilt_and_side_shift_have_their_sign_and_unit(self):
        d = tilt_pelvis(standing(3), np.array([0.0, 10.0, -10.0]))
        offset = np.array([[0, 0, 0], [-0.05, 0, 0], [0.05, 0, 0]])   # left is -x
        s = ms.series(d, offset)
        np.testing.assert_allclose(s["pelvisTilt"], [0, 10, -10], atol=1e-6)
        np.testing.assert_allclose(s["sideShift"], [0, 5, -5], atol=1e-6)

    def test_path_side_is_the_place_across_the_heading(self):
        T = 40
        place = np.column_stack([10.0 + np.zeros(T), 0.2 * np.arange(T)])   # running along +y far from the origin
        place[20, 0] -= 0.2                                                  # a quick step to the left (-x)
        s = ms.series(standing(T), np.zeros((T, 3)), place)
        self.assertAlmostEqual(s["pathSide"][20], 20 * 12 / 13, places=6)
        self.assertAlmostEqual(s["pathSide"][10], 0.0, places=9)              # the run itself and the place far out do not count
        self.assertTrue(np.isnan(ms.series(standing(T), np.zeros((T, 3)))["pathSide"]).all())

    def test_missing_frames_stay_missing(self):
        d = standing(4)
        d[2] = np.nan
        s = ms.series(d, np.zeros((4, 3)))
        self.assertTrue(np.isnan(s["trunkLean"][2]))
        self.assertFalse(np.isnan(s["trunkLean"][1]))


class LocalTest(unittest.TestCase):
    def test_a_straight_run_has_no_path_side_at_the_borders(self):
        T = 40
        angle = math.radians(20)
        travel = np.array([math.sin(angle), math.cos(angle)])   # 20° off the direction across the heading (-x)
        place = np.outer(np.arange(T) * 0.2, travel)
        s = ms.series(standing(T), np.zeros((T, 3)), place)
        self.assertTrue(np.isnan(s["pathSide"][:6]).all())
        self.assertTrue(np.isnan(s["pathSide"][-6:]).all())
        np.testing.assert_allclose(s["pathSide"][6:-6], 0, atol=1e-9)

    def test_a_gap_leaves_the_window_incomplete(self):
        place = np.column_stack([np.zeros(40), 0.2 * np.arange(40)])
        place[20, 0] = np.nan
        out = ms.local(place)
        self.assertTrue(np.isnan(out[14:27, 0]).all())
        self.assertFalse(np.isnan(out[13, 0]))
        self.assertFalse(np.isnan(out[27, 0]))

    def test_a_short_input_keeps_its_length(self):
        out = ms.local(np.zeros((5, 2)))
        self.assertEqual(out.shape, (5, 2))
        self.assertTrue(np.isnan(out).all())


class CompareTest(unittest.TestCase):
    t = np.arange(200) / FPS
    raw = 8 * np.sin(2 * math.pi * 2 * t)

    def test_identical_motion_is_kept_completely(self):
        c = ms.compare(self.raw, self.raw.copy(), FPS)
        self.assertAlmostEqual(c["kept"], 1.0, places=6)
        self.assertAlmostEqual(c["correlation"], 1.0, places=6)

    def test_half_the_amplitude_keeps_half(self):
        self.assertAlmostEqual(ms.compare(self.raw, self.raw / 2, FPS)["kept"], 0.5, places=6)

    def test_a_late_copy_correlates_less(self):
        late = np.roll(self.raw, 3)
        self.assertLess(ms.compare(self.raw, late, FPS)["correlation"], 0.9)

    def test_fast_noise_counts_as_jitter_only(self):
        noise = 2 * np.sin(2 * math.pi * 11 * self.t)
        c = ms.compare(self.raw, self.raw + noise, FPS)
        self.assertGreater(c["kept"], 0.9)
        self.assertGreater(c["jitter"], 0.8)
        self.assertLess(ms.compare(self.raw, self.raw, FPS)["jitter"], 0.1)

    def test_short_gaps_are_bridged_long_ones_split(self):
        raw = self.raw.copy()
        raw[50:52] = np.nan
        self.assertEqual(ms.compare(raw, self.raw, FPS)["frames"], 200)
        raw[100:140] = np.nan
        c = ms.compare(raw, self.raw, FPS)
        self.assertLess(c["frames"], 200)
        self.assertAlmostEqual(c["kept"], 1.0, places=2)

    def test_quick_part_is_measured_on_its_own(self):
        slow = 8 * np.sin(2 * math.pi * 0.8 * self.t)
        quick = 3 * np.sin(2 * math.pi * 4 * self.t)
        c = ms.compare(slow + quick, slow + quick / 4, FPS)
        self.assertGreater(c["kept"], 0.8)                      # the slow part dominates the whole band
        self.assertAlmostEqual(c["keptQuick"], 0.25, delta=0.05)

    def test_no_overlap_gives_no_number(self):
        c = ms.compare(np.full(200, np.nan), self.raw, FPS)
        self.assertIsNone(c["kept"])
        self.assertIsNone(c["correlation"])

    def test_speed_is_the_change_over_a_fifth_of_a_second(self):
        x = np.where(np.arange(100) < 50, 0.0, 10.0)
        v = ms.speed(x, FPS)
        self.assertGreater(np.nanmax(v), 5)
        self.assertTrue(abs(int(np.nanargmax(v)) - 50) <= 2)


if __name__ == "__main__":
    unittest.main()
