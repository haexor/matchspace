import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import check_motion as cm


class AccelerationTest(unittest.TestCase):
    FPS = 25

    def radius(self, fps):
        w = max(int(round(1.0 * fps)) | 1, 3)
        return (2 * w - 2) // 2

    def test_a_uniform_path_has_no_acceleration_at_the_clip_edges(self):
        t = np.arange(60) / self.FPS
        world = np.zeros((60, 1, 2))
        world[:, 0, 0], world[:, 0, 1] = 4.0 * t, -2.0 * t
        self.assertLess(np.abs(cm._acceleration(world, self.FPS)).max(), 1e-8)

    def test_a_uniform_path_stays_calm_across_stretches_of_different_length(self):
        t = np.arange(80) / self.FPS
        world = np.zeros((80, 1, 2))
        world[:, 0, 0], world[:, 0, 1] = 4.0 * t, 1.5 * t
        world[20:25] = np.nan
        world[50:52] = np.nan
        acc = cm._acceleration(world, self.FPS)
        ok = np.isfinite(world).all(axis=(1, 2))
        self.assertLess(np.abs(acc[ok]).max(), 1e-8)

    def test_a_constant_acceleration_is_measured_in_the_inner_window(self):
        t = np.arange(120) / self.FPS
        a = 2.0
        world = np.zeros((120, 1, 2))
        world[:, 0, 0], world[:, 0, 1] = 0.5 * a * t * t, -0.5 * a * t * t
        acc = cm._acceleration(world, self.FPS)
        r = self.radius(self.FPS)
        inner = acc[r + 3:-r - 3, 0]
        np.testing.assert_allclose(inner, np.broadcast_to([a, -a], inner.shape), atol=1e-4)

    def test_a_gap_does_not_mix_the_two_sides(self):
        t = np.arange(70) / self.FPS
        world = np.zeros((70, 1, 2))
        world[:, 0, 0] = 4.0 * t
        world[30:40] = np.nan
        world[40:, 0, 0] = 100.0 - 4.0 * t[40:]
        acc = cm._acceleration(world, self.FPS)
        ok = np.isfinite(world).all(axis=(1, 2))
        self.assertLess(np.abs(acc[ok]).max(), 1e-8)


if __name__ == "__main__":
    unittest.main()
