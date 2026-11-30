import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import motion_smoothing as sm
import pose_limits as pl
from synth_poses import I
from tests.test_motion_signals import standing, tilt_pelvis
from tests.test_motion_smoothing import drop

FPS = 25


def dipping(T=100):
    """Standing player whose trunk leans sideways quickly by 12 degrees and back within 0.2 s (frame 40), hips tilting along."""
    deg = drop(T)
    d = tilt_pelvis(standing(T), deg)
    r = np.radians(deg)
    d[:, I["neck"]] = np.stack([-np.sin(r), np.zeros(T), np.cos(r)], axis=1)
    return d, deg


def lean(d):
    return np.degrees(np.arcsin(-d[:, I["neck"], 0]))


class SmoothingByQualityTest(unittest.TestCase):
    def test_without_quality_nothing_changes(self):
        d, _ = dipping()
        np.testing.assert_array_equal(pl.smooth_directions(d, FPS), pl._fixed_filter(d, FPS))
        np.testing.assert_array_equal(pl.smooth_directions(d, FPS, np.zeros(len(d))), pl._fixed_filter(d, FPS))

    def test_clear_reading_keeps_the_quick_dip(self):
        d, deg = dipping()
        fixed = lean(pl.smooth_directions(d, FPS))[38:48].max()
        trusted = lean(pl.smooth_directions(d, FPS, np.ones(len(d))))[38:48].max()
        self.assertGreater(trusted, 0.7 * deg.max())
        self.assertGreater(trusted, fixed + 1)

    def test_poor_reading_is_smoothed_more_than_a_clear_one(self):
        d, _ = dipping()
        rng = np.random.default_rng(3)
        noisy = d.copy()
        noisy[:, I["neck"]] = sm.unit(noisy[:, I["neck"]] + rng.normal(0, 0.05, (len(d), 3)))
        clear = pl.smooth_directions(noisy, FPS, np.ones(len(d)))
        poor = pl.smooth_directions(noisy, FPS, np.full(len(d), sm.FLOOR))
        step = lambda x: np.degrees(sm.angle(x[1:, I["neck"]], x[:-1, I["neck"]])).std()   # noqa: E731
        self.assertLess(step(poor), step(clear))

    def test_no_jump_where_readings_start_and_end(self):
        d, _ = dipping()
        q = np.zeros(len(d))
        q[30:70] = 1.0
        out = pl.smooth_directions(d, FPS, q)
        steps = np.degrees(sm.angle(out[1:, I["neck"]], out[:-1, I["neck"]]))
        self.assertLess(steps[[28, 29, 30, 69, 70, 71]].max(), 3.0)

    def test_turning_stays_within_the_human_limit(self):
        d = standing(40)
        d[20:, I["neck"]] = sm.unit(np.array([0.9, 0, 0.45]))   # a sudden 63 degree lean held on: a real movement, not a single frame
        out = pl.smooth_directions(d, FPS, np.ones(40))
        steps = sm.angle(out[1:, I["neck"]], out[:-1, I["neck"]])
        self.assertLessEqual(steps.max(), pl.BY_QUALITY["neck"][0] / FPS + 1e-6)


if __name__ == "__main__":
    unittest.main()
