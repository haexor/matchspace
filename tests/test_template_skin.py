"""Normal and roughness maps of the template skin (tools/template_skin.py; 019 T057)."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import template_skin as ts  # noqa: E402


class Maps(unittest.TestCase):
    def test_flat_height_gives_the_flat_normal(self):
        n = ts.normal_from_height(np.zeros((16, 16)))
        np.testing.assert_allclose(n, np.broadcast_to([0.5, 0.5, 1.0], (16, 16, 3)))

    def test_slope_tilts_the_normal_away_from_the_rise(self):
        h = np.tile(np.arange(32, dtype=float) * 0.01, (32, 1))        # height rises with x
        n = ts.normal_from_height(h)[10:20, 10:20]
        self.assertTrue((n[..., 0] < 0.5).all())                        # normal leans to −x
        np.testing.assert_allclose(n[..., 1], 0.5, atol=1e-9)

    def test_pores_tile_without_a_seam(self):
        p = ts.pores(512, tile=128)
        self.assertLessEqual(np.abs(p).max(), 1.0 + 1e-9)
        np.testing.assert_allclose(p[:, :128], p[:, 128:256])
        seam = np.abs(p[:, 127] - p[:, 128]).mean()
        inside = np.abs(np.diff(p[:, 10:120], axis=1)).mean()
        self.assertLess(seam, 3 * inside)

    def test_lips_are_smoother_than_skin(self):
        d = np.empty((64, 64, 3))
        d[:] = (0.80, 0.60, 0.50)                                        # skin
        d[20:40, 20:40] = (0.75, 0.30, 0.30)                             # lips: redder
        normal, rough = ts.maps(d)
        self.assertAlmostEqual(float(np.median(rough[:10, :10])), ts.SKIN_ROUGHNESS, delta=0.04)
        self.assertLess(float(np.median(rough[25:35, 25:35])), ts.SKIN_ROUGHNESS - 0.1)
        self.assertEqual(normal.shape, (64, 64, 3))


if __name__ == "__main__":
    unittest.main()
