import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import looks_texture as lt

TILE = lt.TILE


def ramp(w=20, h=5):
    """Image whose red channel rises by 1 per pixel in x (so a half-pixel step is 0.5)."""
    image = np.zeros((h, w, 3), np.float32)
    image[..., 2] = np.arange(w)[None, :]
    return image


def smooth(size=60):
    """Smooth, slowly varying colour field: shifting it by a pixel changes the colours only a little."""
    y, x = np.mgrid[0:size, 0:size]
    return np.stack([100 + 40 * np.sin(x / 6.0 + c) + 30 * np.cos(y / 7.0 - c) for c in range(3)], axis=-1).astype(np.float32)


class SampleTest(unittest.TestCase):
    def test_pixel_centre_gives_the_pixel(self):
        image = ramp()
        self.assertEqual(lt.sample(image, np.array([[3.5, 2.5]]))[0, 2], 3.0)

    def test_half_pixel_interpolates(self):
        self.assertAlmostEqual(float(lt.sample(ramp(), np.array([[4.0, 2.5]]))[0, 2]), 3.5)

    def test_outside_the_image_takes_the_edge(self):
        out = lt.sample(ramp(), np.array([[-10.0, -10.0], [500.0, 500.0]]))
        self.assertEqual(out[0, 2], 0.0)
        self.assertAlmostEqual(float(out[1, 2]), 19.0, places=2)


class GradientTest(unittest.TestCase):
    def test_slope_of_a_ramp(self):
        c, gx, gy = lt.gradient(ramp(), np.array([[8.5, 2.5]]))
        self.assertEqual(c[0, 2], 8.0)
        self.assertAlmostEqual(float(gx[0, 2]), 1.0)
        self.assertEqual(float(gy[0, 2]), 0.0)


class GrassTest(unittest.TestCase):
    def test_background_colour_is_grass_and_foreign_colour_is_not(self):
        background = np.full((30, 30, 3), (60.0, 140.0, 70.0), np.float32)
        colour = np.array([(60.0, 140.0, 70.0), (200.0, 30.0, 30.0)])
        empty, apart = lt.grass(colour, background, np.array([[15.0, 15.0], [15.0, 15.0]]))
        self.assertEqual(empty.tolist(), [True, False])
        self.assertEqual(float(apart[0]), 0.0)
        self.assertGreater(float(apart[1]), lt.BG_MIN)

    def test_darker_grass_of_the_same_hue_counts_as_shadow(self):
        background = np.full((30, 30, 3), (60.0, 140.0, 70.0), np.float32)
        empty, _ = lt.grass(np.array([(42.0, 98.0, 49.0)]), background, np.array([[15.0, 15.0]]))
        self.assertTrue(empty[0])


class SolveShiftTest(unittest.TestCase):
    def test_recovers_a_known_shift_along_x(self):
        gx = np.ones((50, 3))
        gy = np.zeros((50, 3))
        res = np.full((50, 3), 0.7)    # colour is 0.7 above the reference, the slope is 1 per pixel: shift by -0.7
        d = lt.solve_shift(res, gx, gy, np.ones(50), ridge=0.0)
        self.assertAlmostEqual(float(d[0]), -0.7, places=3)
        self.assertAlmostEqual(float(d[1]), 0.0, places=3)

    def test_is_clipped_to_the_largest_shift(self):
        d = lt.solve_shift(np.full((50, 3), 50.0), np.ones((50, 3)), np.zeros((50, 3)), np.ones(50), ridge=0.0)
        self.assertEqual(float(d[0]), -lt.MAX_ALIGN)

    def test_damping_pulls_towards_zero(self):
        args = (np.full((50, 3), 0.7), np.ones((50, 3)), np.zeros((50, 3)), np.ones(50))
        self.assertLess(abs(float(lt.solve_shift(*args, ridge=0.5)[0])), abs(float(lt.solve_shift(*args, ridge=0.0)[0])))


class AlignTest(unittest.TestCase):
    def grid_uv(self, n=12):
        return np.array([(20.0 + 2 * i, 20.0 + 2 * j) for i in range(n) for j in range(n)])

    def test_zero_below_the_minimum_of_visible_spots(self):
        uv = self.grid_uv(3)
        out = lt.align(smooth(), uv, np.zeros(len(uv), int), np.ones(len(uv)), np.zeros((len(uv), 3)), np.ones(len(uv), bool))
        self.assertEqual(out.shape, (len(uv), 2))
        self.assertFalse(out.any())

    def test_finds_the_shift_between_image_and_reference(self):
        image, uv = smooth(), self.grid_uv()
        ref = lt.sample(image, uv + (1.0, 0.0))        # the mean so far sees the same spots one pixel further right
        out = lt.align(image, uv, np.zeros(len(uv), int), np.ones(len(uv)), ref, np.ones(len(uv), bool))
        self.assertAlmostEqual(float(out[:, 0].mean()), 1.0, delta=0.25)
        self.assertAlmostEqual(float(out[:, 1].mean()), 0.0, delta=0.25)

    def test_unreliable_reference_spots_do_not_count(self):
        image, uv = smooth(), self.grid_uv()
        ref = lt.sample(image, uv + (1.0, 0.0))
        ok = np.zeros(len(uv), bool)
        ok[:lt.MIN_ALIGN_TEXELS - 1] = True
        self.assertFalse(lt.align(image, uv, np.zeros(len(uv), int), np.ones(len(uv)), ref, ok).any())


class ViewTextureTest(unittest.TestCase):
    """Torso texels in row 10: `a` seen in both frames (the second is much better), `b` only in the first. An arm texel is seen in both."""
    A = 10 * TILE + np.array([20, 21, 22])
    B = 10 * TILE + np.array([30, 31, 32])
    ARM = np.array([96])    # first texel of upperarm_l

    def build(self, depth):
        texel = np.concatenate([self.A, self.B, self.ARM, self.A, self.ARM])
        colour = np.concatenate([np.full((3, 3), 100.0), np.full((3, 3), 100.0), [[100.0] * 3], np.full((3, 3), 200.0), [[120.0] * 3]])
        quality = np.concatenate([np.full(7, 1.0), np.full(4, 10.0)])
        obs = np.concatenate([np.zeros(7, int), np.ones(4, int)])
        return lt.view_texture(texel, colour, np.ones(11), quality, obs, 2, sectors=4, depth=depth)

    def test_best_quality_frame_supplies_the_texel(self):
        tex, seen = self.build(depth=1)
        np.testing.assert_allclose(tex[self.A], 200.0)             # not the mean 150 of both frames
        self.assertTrue((seen[self.A] > 0).all())

    def test_texel_missing_in_the_best_frame_falls_back_to_the_mean(self):
        tex, _ = self.build(depth=1)
        np.testing.assert_allclose(tex[self.B], 100.0)

    def test_thin_parts_keep_the_plain_mean(self):
        tex, seen = self.build(depth=1)
        np.testing.assert_allclose(tex[self.ARM], 110.0)
        self.assertEqual(float(seen[self.ARM][0]), 2.0)

    def test_unobserved_texels_stay_empty(self):
        tex, seen = self.build(depth=1)
        self.assertEqual(float(seen[0]), 0.0)
        self.assertFalse(tex[0].any())


if __name__ == "__main__":
    unittest.main()
