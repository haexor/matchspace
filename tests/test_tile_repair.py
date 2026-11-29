"""Painting what the model supplies instead of the photo (tools/tile_repair.py): specks and mesh ear, face, neck, garments, holes."""
import unittest

import cv2
import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import tile_repair as tr


class EarSpeckTest(unittest.TestCase):
    def tile(self):
        tile = np.full((60, 60, 3), (90, 140, 200), np.uint8)       # skin tone
        tile[:, :12] = 10                                             # wide dark area: hair
        tile[20:40, 30:32] = 5                                        # thin black stroke
        return tile

    def test_thin_dark_line_in_the_zone_is_removed_hair_stays(self):
        zone = np.zeros((60, 60), bool)
        zone[:, 12:] = True
        out = tr.remove_ear_specks(self.tile(), zone)
        self.assertGreater(int(out[30, 30].mean()), 80)
        self.assertLess(int(out[30, 5].mean()), 20)

    def test_outside_the_zone_nothing_changes(self):
        tile = self.tile()
        out = tr.remove_ear_specks(tile, np.zeros((60, 60), bool))
        self.assertTrue((out == tile).all())


class EarPaintTest(unittest.TestCase):
    def test_ear_texels_get_the_cheek_colour(self):
        tile = np.full((40, 40, 3), (20, 20, 20), np.uint8)        # dark: hair all around
        tile[30:38, 5:15] = (90, 140, 200)                         # cheek
        ear = np.zeros((40, 40), bool)
        ear[10:20, 25:30] = True
        cheek = np.zeros((40, 40), bool)
        cheek[30:38, 5:15] = True
        out = tr.paint_ear(tile, ear, cheek)
        self.assertEqual(tuple(out[15, 27]), (90, 140, 200))
        self.assertEqual(tuple(out[2, 2]), (20, 20, 20))

    def test_without_cheek_nothing_changes(self):
        tile = np.full((20, 20, 3), 30, np.uint8)
        ear = np.zeros((20, 20), bool)
        ear[5:9, 5:9] = True
        out = tr.paint_ear(tile, ear, np.zeros((20, 20), bool))
        self.assertTrue((out == tile).all())


class ModelFaceTest(unittest.TestCase):
    def setUp(self):
        n = 30
        self.shape = (n, n)
        self.tile = np.full((n, n, 3), (10, 10, 10), np.uint8)
        # texels: on the left the front of the face (z > 0, middle, mouth height), on the right the back of the head
        xs = np.tile(np.linspace(-0.04, 0.04, n), n)
        self.P = np.zeros((n * n, 3))
        self.P[:, 0] = xs
        self.P[:, 1] = 1.72      # above the hairline at the nape (NECK_LOW) and below the forehead (FACE_TOP)
        self.P[:, 2] = 0.09
        self.P[(np.arange(n * n) // n) < 10, 2] = -0.08      # upper rows: back of the head
        self.ok = np.ones(n * n, bool)

    def test_front_gets_the_skin_colour_back_stays(self):
        skin = (90, 140, 200)
        out = tr.model_face(self.tile, self.shape, self.P, self.ok, skin)
        self.assertTrue((np.abs(out[20, 15].astype(int) - np.array(skin)) < 6).all())
        self.assertLess(int(out[2, 15].mean()), 20)

    def test_lips_are_redder_than_the_skin(self):
        self.P[:, 1] = tr.LIPS_Y
        out = tr.model_face(self.tile, self.shape, self.P, self.ok, (90, 140, 200))
        mid = out[20, 15].astype(int)
        self.assertLess(mid[0], 90)
        self.assertLess(mid[1], 140)


class ModelNeckTest(unittest.TestCase):
    NECK = np.array([0.0, 1.53, -0.045])

    def tile_and_points(self, y):
        n = 40
        tile = np.full((n, n, 3), (30, 160, 20), np.uint8)       # shirt
        P = np.zeros((n * n, 3))
        P[:, 0] = np.tile(np.linspace(-0.14, 0.14, n), n)          # x across neck and shoulder
        P[:, 1] = y
        P[:, 2] = self.NECK[2]
        return tile, P, np.ones(n * n, bool)

    def test_above_the_neckline_is_skin_shoulder_stays_shirt(self):
        tile, P, ok = self.tile_and_points(self.NECK[1] + 0.05)      # 5 cm above the neck bone: above the neckline in the middle, below it at the side (shoulder edge, x 14 cm)
        out = tr.model_neck(tile, P, (90, 140, 200), ok, self.NECK)
        self.assertTrue((np.abs(out[20, 20].astype(int) - np.array((90, 140, 200))) < 6).all())      # middle: neck
        self.assertTrue((np.abs(out[20, 1].astype(int) - np.array((30, 160, 20))) < 4).all())        # edge: shoulder stays shirt

    def test_below_the_neckline_nothing_changes(self):
        tile, P, ok = self.tile_and_points(1.40)
        out = tr.model_neck(tile, P, (90, 140, 200), ok, self.NECK)
        self.assertTrue((out == tile).all())


class GarmentCleanupTest(unittest.TestCase):
    SKIN_BGR = np.array([114.0, 137.0, 199.0], np.float32)

    def setUp(self):
        n = 40
        self.n = n
        self.skin_lab = cv2.cvtColor(np.uint8([[self.SKIN_BGR]]), cv2.COLOR_BGR2LAB)[0, 0].astype(np.float32)
        self.tile = np.full((n, n, 3), (30, 30, 200), np.uint8)               # red shirt
        self.P = np.zeros((n * n, 3))
        self.P[:, 1] = 1.2                                                  # torso height, below the neckline
        self.ok = np.ones(n * n, bool)
        self.wear = np.zeros((n * n, 4))
        self.wear[:, 0] = 0.1                                               # all shirt

    def clean(self):
        return tr.garment_cleanup(self.tile, self.wear, self.ok, self.P, self.skin_lab, self.SKIN_BGR)

    def test_skin_coloured_texels_in_the_shirt_get_the_shirt_colour(self):
        self.tile[8:20, 8:20] = self.SKIN_BGR.astype(np.uint8)            # skin in the shirt (arm covers, hem next to it)
        out = self.clean()
        self.assertTrue((np.abs(out[14, 14].astype(int) - np.array((30, 30, 200))) < 12).all())

    def test_black_stroke_in_a_light_shirt_is_removed_pattern_stays(self):
        self.tile[20:24, 5:35] = (5, 5, 5)                                  # black stripe
        self.tile[30:34, 5:35] = (240, 240, 240)                            # white stripe (real pattern)
        out = self.clean()
        self.assertGreater(int(out[22, 20].mean()), 40)
        self.assertGreater(int(out[32, 20].mean()), 200)

    def test_bare_legs_get_flat_skin(self):
        self.wear[:] = 0.0                                                  # no clothing
        self.tile[:] = (60, 60, 60)
        out = self.clean()
        self.assertTrue((np.abs(out[20, 20].astype(int) - self.SKIN_BGR.astype(int)) < 6).all())

    def test_neck_region_stays(self):
        self.P[:, 1] = 1.55                                                 # neckline, collar
        self.tile[10:14, 10:14] = (5, 5, 5)                                 # black collar edge
        out = self.clean()
        self.assertTrue((out == self.tile).all())


class FillHolesTest(unittest.TestCase):
    def test_hole_fill_uses_only_the_neighbours_of_the_hole_not_the_whole_row(self):
        tile = np.zeros((9, 40, 3), np.uint8)
        tile[:] = (0, 0, 200)                  # shirt red
        tile[:, 0:6] = (255, 255, 255)         # shirt number far away (white)
        hole = np.zeros((9, 40), bool)
        hole[3:6, 20:26] = True
        out = tr.fill_holes_median(tile, hole, np.ones((9, 40), bool))
        self.assertTrue((out[4, 20:26] == (0, 0, 200)).all())


class InpaintWrappedTest(unittest.TestCase):
    def test_a_hole_at_the_edge_is_filled_from_the_other_side_of_the_tile(self):
        tile = np.zeros((10, 30, 3), np.uint8)
        tile[:] = (200, 0, 0)               # blue
        tile[:, 20:] = (0, 0, 200)          # red at the right edge: the neighbour of column 0 across the seam
        hole = np.zeros((10, 30), np.uint8)
        hole[:, 0:2] = 1
        tile[:, 0:2] = 0
        out = tr.inpaint_wrapped(tile, hole, 3)
        self.assertEqual(out.shape, tile.shape)
        self.assertGreater(int(out[5, 0, 2]), int(out[5, 0, 0]))        # more red (wrapped neighbour) than blue (neighbour inside)
        self.assertTrue((out[:, 5:] == tile[:, 5:]).all())

    def test_without_a_hole_nothing_changes(self):
        tile = np.random.default_rng(0).integers(0, 255, (10, 30, 3), dtype=np.uint8)
        self.assertTrue((tr.inpaint_wrapped(tile, np.zeros((10, 30), np.uint8), 3) == tile).all())


class SpreadIntoGapsTest(unittest.TestCase):
    def test_weight_grows_into_texels_without_mesh_but_not_into_the_mesh(self):
        weight = np.zeros((20, 20), np.float32)
        weight[10, 10] = 1.0
        ok = np.ones((20, 20), bool)
        ok[:, 12:] = False
        out = tr.spread_into_gaps(weight, ok, size=5)
        self.assertEqual(out[10, 12], 1.0)         # gap next to the weight
        self.assertEqual(out[10, 11], 0.0)         # mesh texel keeps its weight
        self.assertEqual(out[10, 15], 0.0)         # too far away


class SmoothTest(unittest.TestCase):
    def test_zero_below_one_above_half_in_the_middle(self):
        out = tr.smooth(np.array([-1.0, 0.5, 2.0]), 0.0, 1.0)
        self.assertEqual(list(out), [0.0, 0.5, 1.0])


if __name__ == "__main__":
    unittest.main()
