import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import body_pose as bp
import motion_signals as ms
import track_limits as tl

FPS, T = 25, 100


def run():
    """A player running along +y at 4 m/s; left is -x."""
    pos = np.column_stack([np.zeros(T), 4.0 * np.arange(T) / FPS])
    left = np.tile([-1.0, 0.0], (T, 1))
    return pos, left


def chain(pos, seen, quality, left):
    """As in tools/scene_poses.py: slow correction, quick sideways part, physical limits of the path."""
    use = ~np.isnan(seen[:, 0])
    slow = bp.refine_position(pos, seen, use)
    return tl.physical(slow + bp.quick_sideways(slow, seen, quality, left, FPS), FPS), tl.physical(slow, FPS)


class QuickSidewaysTest(unittest.TestCase):
    def test_a_quick_shift_reaches_the_path_in_direction_and_time(self):
        pos, left = run()
        seen = pos.copy()
        bump = 0.15 * np.sin(np.pi * np.clip((np.arange(T) - 45) / 12, 0, 1))   # 15 cm to the left and back within 0.5 s
        seen[:, 0] -= bump
        new, before = chain(pos, seen, np.ones(T), left)
        self.assertLessEqual(abs(int(np.argmax(-new[:, 0])) - int(np.argmax(bump))), 1)
        self.assertGreater(-new[:, 0].min(), 0.10)                               # most of the 15 cm
        self.assertGreater(-new[:, 0].min(), -before[:, 0].min() + 0.03)         # clearly more than the slow correction alone
        self.assertLess(new[:, 0].max(), 0.02)                                   # no swing to the other side
        shift = bp.quick_sideways(pos, seen, np.ones(T), left, FPS)
        np.testing.assert_allclose(shift[:, 1], 0, atol=1e-12)                  # nothing along the heading

    def test_noise_of_a_straight_run_stays_small(self):
        pos, left = run()
        rng = np.random.default_rng(5)
        seen = pos + rng.normal(0, 0.07, (T, 2))
        new, _ = chain(pos, seen, np.full(T, 0.3), left)
        self.assertLess(ms.jitter(new[:, 0] * 100, FPS), 0.5)                   # SC-002: at most 0.5 cm above 6 Hz

    def test_nothing_without_readings(self):
        pos, left = run()
        shift = bp.quick_sideways(pos, np.full((T, 2), np.nan), np.zeros(T), left, FPS)
        np.testing.assert_array_equal(shift, 0)


if __name__ == "__main__":
    unittest.main()
