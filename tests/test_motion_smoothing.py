import math
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import motion_smoothing as sm

FPS = 25
JERK, SIGMA = 100.0, 0.035


def tilted(deg):
    """Unit directions (T, 3) leaning sideways by deg (T,) from the vertical."""
    r = np.radians(np.asarray(deg, float))
    return np.stack([np.sin(r), np.zeros_like(r), np.cos(r)], axis=1)


def lean_of(x):
    return np.degrees(np.arctan2(x[:, 0], x[:, 2]))


def drop(T=100, at=40, frames=5, deg=12.0):
    """A quick drop and return of deg within frames (0.2 s at 25 fps)."""
    out = np.zeros(T)
    out[at:at + frames + 1] = deg * np.sin(np.pi * np.arange(frames + 1) / frames)
    return out


class JumpTest(unittest.TestCase):
    def test_a_single_frame_jump_is_replaced(self):
        deg = np.zeros(20)
        deg[10] = 40
        out, replaced = sm.reject_jumps(tilted(deg), math.radians(15))
        self.assertEqual(list(np.flatnonzero(replaced)), [10])
        self.assertLess(abs(lean_of(out)[10]), 1.0)

    def test_a_movement_over_three_frames_is_kept(self):
        deg = np.zeros(20)
        deg[9:12] = 30
        out, replaced = sm.reject_jumps(tilted(deg), math.radians(15))
        self.assertFalse(replaced.any())
        np.testing.assert_allclose(lean_of(out), deg, atol=1e-6)

    def test_agreement_falls_for_a_reading_off_its_neighbours(self):
        deg = np.zeros(20)
        deg[10] = 40
        a = sm.agreement(tilted(deg), math.radians(15))
        self.assertAlmostEqual(a[10], sm.AGREE_FLOOR)
        self.assertEqual(a[3], 1.0)


class QualityTest(unittest.TestCase):
    def test_size_occlusion_and_agreement(self):
        q = sm.quality([120, 60, 10, np.nan], [0, 0.5, 0, 0], [1, 1, 1, 1])
        np.testing.assert_allclose(q, [1.0, 0.125, sm.FLOOR, 0.0])


class SmootherTest(unittest.TestCase):
    def test_quick_drop_survives_at_full_quality(self):
        x = drop()
        y = sm.rts_smooth(np.radians(x), np.ones(len(x)), FPS, JERK, SIGMA)
        self.assertGreater(np.degrees(y).max(), 0.7 * x.max())

    def test_no_lag(self):
        x = drop()
        y = sm.rts_smooth(np.radians(x), np.full(len(x), 0.2), FPS, JERK, SIGMA)
        self.assertLessEqual(abs(int(np.argmax(y)) - int(np.argmax(x))), 1)

    def test_poor_readings_are_smoothed_harder(self):
        rng = np.random.default_rng(1)
        noise = np.radians(rng.normal(0, 3, 200))
        good = sm.rts_smooth(noise, np.ones(200), FPS, JERK, SIGMA)
        poor = sm.rts_smooth(noise, np.full(200, sm.FLOOR), FPS, JERK, SIGMA)
        self.assertLess(np.std(poor), 0.85 * np.std(good))

    def test_frames_without_measurement_are_bridged(self):
        x = np.radians(np.linspace(0, 10, 50))
        q = np.ones(50)
        q[20:25] = 0
        z = x.copy()
        z[20:25] = np.nan
        y = sm.rts_smooth(z, q, FPS, JERK, SIGMA)
        self.assertFalse(np.isnan(y).any())
        np.testing.assert_allclose(y[20:25], x[20:25], atol=math.radians(0.5))

    def test_directions_stay_unit_vectors_and_gaps_stay_open(self):
        deg = drop()
        x = tilted(deg)
        x[60:70] = np.nan
        out = sm.smooth_direction(x, np.ones(len(x)), FPS, JERK, SIGMA, math.radians(15))
        ok = ~np.isnan(out[:, 0])
        np.testing.assert_allclose(np.linalg.norm(out[ok], axis=1), 1, atol=1e-9)
        self.assertTrue(np.isnan(out[60:70]).all())
        self.assertGreater(lean_of(out)[40:47].max(), 0.7 * deg.max())


class RateTest(unittest.TestCase):
    def test_turning_is_capped_without_lag(self):
        deg = np.where(np.arange(40) < 20, 0.0, 60.0)
        out = sm.cap_rate(tilted(deg), math.radians(5))
        steps = np.degrees(sm.angle(out[1:], out[:-1]))
        self.assertLessEqual(steps.max(), 5.0 + 1e-6)
        self.assertAlmostEqual(lean_of(out)[19] + lean_of(out)[20], 60.0, delta=6)


if __name__ == "__main__":
    unittest.main()
