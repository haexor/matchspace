"""Eye and ear height as mapping levels when transferring the photos (looks_from_photo.py): eyes and ears of the photo land on those of the avatar mesh; dark flecks at the ear."""
import unittest

import cv2
import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import looks_from_photo as lfp


def keypoints(eye_l, eye_r, conf_l=0.9, conf_r=0.9):
    kp = np.zeros((17, 2))
    conf = np.zeros(17)
    kp[1], kp[2] = eye_l, eye_r
    conf[1], conf[2] = conf_l, conf_r
    return kp, conf


class EyeLineTest(unittest.TestCase):
    def test_mean_of_both_eyes(self):
        kp, conf = keypoints((100, 200), (140, 210))
        v, u = lfp.eye_line(kp, conf, 0.5)
        self.assertAlmostEqual(v, 205.0)
        self.assertAlmostEqual(u, 120.0)

    def test_uncertain_eye_is_ignored(self):
        kp, conf = keypoints((100, 200), (140, 400), conf_r=0.1)
        v, u = lfp.eye_line(kp, conf, 0.5)
        self.assertAlmostEqual(v, 200.0)
        self.assertAlmostEqual(u, 100.0)

    def test_no_certain_eye_gives_none(self):
        kp, conf = keypoints((100, 200), (140, 210), conf_l=0.1, conf_r=0.2)
        self.assertIsNone(lfp.eye_line(kp, conf, 0.5))


class EarPointTest(unittest.TestCase):
    def test_uses_the_certain_ear_only(self):
        kp, conf = np.zeros((17, 2)), np.zeros(17)
        kp[3], kp[4] = (575, 164), (568, 149)
        conf[3], conf[4] = 0.98, 0.01
        self.assertEqual(lfp.ear_point(kp, conf, 0.4), (164.0, 575.0))

    def test_no_certain_ear_gives_none(self):
        self.assertIsNone(lfp.ear_point(np.zeros((17, 2)), np.zeros(17) + 0.1, 0.4))


class EarFleckTest(unittest.TestCase):
    def tile(self):
        tile = np.full((60, 60, 3), (90, 140, 200), np.uint8)       # skin tone
        tile[:, :12] = 10                                             # wide dark area: hair
        tile[20:40, 30:32] = 5                                        # thin black stroke
        return tile

    def test_thin_dark_line_in_the_zone_is_removed_hair_stays(self):
        zone = np.zeros((60, 60), bool)
        zone[:, 12:] = True
        out = lfp.remove_ear_flecks(self.tile(), zone)
        self.assertGreater(int(out[30, 30].mean()), 80)
        self.assertLess(int(out[30, 5].mean()), 20)

    def test_outside_the_zone_nothing_changes(self):
        tile = self.tile()
        out = lfp.remove_ear_flecks(tile, np.zeros((60, 60), bool))
        self.assertTrue((out == tile).all())


class EarPaintTest(unittest.TestCase):
    def test_ear_texels_get_the_cheek_colour(self):
        tile = np.full((40, 40, 3), (20, 20, 20), np.uint8)        # dark: hair all around
        tile[30:38, 5:15] = (90, 140, 200)                         # cheek
        ear = np.zeros((40, 40), bool)
        ear[10:20, 25:30] = True
        cheek = np.zeros((40, 40), bool)
        cheek[30:38, 5:15] = True
        out = lfp.paint_ear(tile, ear, cheek)
        self.assertEqual(tuple(out[15, 27]), (90, 140, 200))
        self.assertEqual(tuple(out[2, 2]), (20, 20, 20))

    def test_without_cheek_nothing_changes(self):
        tile = np.full((20, 20, 3), 30, np.uint8)
        ear = np.zeros((20, 20), bool)
        ear[5:9, 5:9] = True
        out = lfp.paint_ear(tile, ear, np.zeros((20, 20), bool))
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
        out = lfp.model_face(self.tile, self.shape, self.P, self.ok, skin)
        self.assertTrue((np.abs(out[20, 15].astype(int) - np.array(skin)) < 6).all())
        self.assertLess(int(out[2, 15].mean()), 20)

    def test_lips_are_redder_than_the_skin(self):
        self.P[:, 1] = lfp.LIPS_Y
        out = lfp.model_face(self.tile, self.shape, self.P, self.ok, (90, 140, 200))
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
        out = lfp.model_neck(tile, P, (90, 140, 200), ok, self.NECK)
        self.assertTrue((np.abs(out[20, 20].astype(int) - np.array((90, 140, 200))) < 6).all())      # middle: neck
        self.assertTrue((np.abs(out[20, 1].astype(int) - np.array((30, 160, 20))) < 4).all())        # edge: shoulder stays shirt

    def test_below_the_neckline_nothing_changes(self):
        tile, P, ok = self.tile_and_points(1.40)
        out = lfp.model_neck(tile, P, (90, 140, 200), ok, self.NECK)
        self.assertTrue((out == tile).all())


class BackPatchTest(unittest.TestCase):
    def setUp(self):
        n = 400
        cols, rows = np.meshgrid(np.arange(n), np.arange(n))
        self.image = np.stack([cols, rows, np.zeros_like(cols)], axis=-1).astype(np.float32).clip(0, 255)
        # height 1.0 m is at the bottom (v 300), 2.0 m at the top (v 100); centre u = 200, 500 pixels per metre
        self.fm = {"y": np.array([1.0, 2.0]), "v": np.array([300.0, 100.0]), "u": np.array([200.0, 200.0]), "sx": np.array([500.0, 500.0]), "view": "hinten"}

    def test_patch_axes_match_the_viewer(self):
        patch = lfp.back_patch(self.fm, self.image, 1.5, half=0.1, size=32)
        self.assertEqual(patch.shape, (32, 32, 3))
        # viewer: u grows against x; in the photo from behind player-left (x > 0) stands on the left in the image, so the image column grows with u: column (channel 0) rises to the right
        self.assertGreater(int(patch[16, -1, 0]), int(patch[16, 0, 0]))
        # top row = top = greater height = smaller v: row (channel 1) rises downwards
        self.assertGreater(int(patch[-1, 16, 1]), int(patch[0, 16, 1]))

    def test_patch_centre_is_the_requested_height(self):
        patch = lfp.back_patch(self.fm, self.image, 1.5, half=0.1, size=32)
        self.assertAlmostEqual(float(patch[16, 16, 1]), 200.0, delta=6.0)      # height 1.5 m -> v 200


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
        return lfp.garment_cleanup(self.tile, self.wear, self.ok, self.P, self.skin_lab, self.SKIN_BGR)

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


class ProjectionTest(unittest.TestCase):
    def fm(self, with_eyes):
        y = [1.45, 1.81]
        v = [300.0, 100.0]       # shoulder, crown of the mask (tip of the hair)
        if with_eyes:
            y = [1.45, 1.699, 1.81]
            v = [300.0, 180.0, 100.0]     # eyes in the photo higher up than on a straight connection
        return {"y": np.array(y), "v": np.array(v), "u": np.full(len(y), 128.0), "sx": np.full(len(y), 500.0), "view": "vorn"}

    def test_eye_level_pins_photo_eyes_to_avatar_eyes(self):
        _, v = lfp.project(self.fm(True), np.array([[0.0, 1.699, 0.0]]))
        self.assertAlmostEqual(float(v[0]), 180.0)

    def test_without_eyes_the_row_is_interpolated(self):
        _, v = lfp.project(self.fm(False), np.array([[0.0, 1.699, 0.0]]))
        self.assertNotAlmostEqual(float(v[0]), 180.0, places=0)


if __name__ == "__main__":
    unittest.main()
