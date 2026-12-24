"""Broadcast camera per frame (tools/broadcast_camera.py): smoothing of the fitted views over time."""
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import broadcast_camera as bc


class SteadyTest(unittest.TestCase):
    def views(self, noise):
        t = np.arange(120)
        pan = 0.4 + 0.004 * t + 0.1 * np.sin(t / 30)              # a smooth pan that speeds up and slows down
        rng = np.random.default_rng(32)
        clean = np.column_stack([pan, np.full(120, 0.2), np.zeros(120), np.log(2500) + 0.002 * t])
        return clean, clean + rng.normal(0, noise, clean.shape)

    def test_frame_noise_is_removed_and_the_pan_kept(self):
        clean, noisy = self.views(0.0005)
        smooth = np.array(bc.steady(list(noisy)))
        jitter = lambda v: np.abs(np.diff(v, 2, axis=0)).mean()       # noqa: E731
        self.assertLess(jitter(smooth), 0.25 * jitter(noisy))
        self.assertLess(np.abs(smooth - clean)[5:-5].max(), 0.001)   # within a pixel at 2500 px focal length

    def test_a_still_camera_stays_still(self):
        still = [np.array([0.4, 0.2, 0.0, np.log(2500)])] * 30
        np.testing.assert_allclose(np.array(bc.steady(still)), np.array(still))


if __name__ == "__main__":
    unittest.main()
