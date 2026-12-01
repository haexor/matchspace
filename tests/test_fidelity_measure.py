import math
import unittest

import cv2
import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import fidelity_measure as fm
from tests.test_fidelity_camera import synthetic_camera
import veo_camera

# Sharma, Wu, Dalal (2005), test data of CIEDE2000 (pair number: Lab 1, Lab 2, ΔE00)
SHARMA = [
    ((50.0, 2.6772, -79.7751), (50.0, 0.0, -82.7485), 2.0425),
    ((50.0, 3.1571, -77.2803), (50.0, 0.0, -82.7485), 2.8615),
    ((50.0, 2.8361, -74.0200), (50.0, 0.0, -82.7485), 3.4412),
    ((50.0, 0.0, 0.0), (50.0, -1.0, 2.0), 2.3669),
    ((50.0, 2.4900, -0.0010), (50.0, -2.4900, 0.0009), 7.1792),
    ((50.0, 2.4900, -0.0010), (50.0, -2.4900, 0.0011), 7.2195),
    ((50.0, 2.5, 0.0), (73.0, 25.0, -18.0), 27.1492),
    ((50.0, 2.5, 0.0), (50.0, 3.1736, 0.5854), 1.0000),
    ((60.2574, -34.0099, 36.2677), (60.4626, -34.1751, 39.4387), 1.2644),
    ((2.0776, 0.0795, -1.1350), (0.9033, -0.0636, -0.5514), 0.9082),
]


class IdsTest(unittest.TestCase):
    def test_decode_and_silhouettes(self):
        ids = np.zeros((4, 5, 3), np.uint8)
        ids[1, 1] = (0, 3, 2)          # BGR: r = 2 (entity index 1), g = 3 (shirt)
        ids[2, 3] = (0, 0, 255)        # ball
        code, region = fm.decode_ids(ids)
        self.assertEqual((code[1, 1], region[1, 1]), (2, 3))
        s = fm.silhouettes(code, ["own-6", "opponent-15"])
        self.assertEqual(sorted(s), ["ball", "opponent-15"])
        self.assertTrue(s["opponent-15"][1, 1])
        self.assertEqual(int(s["ball"].sum()), 1)


class PositionTest(unittest.TestCase):
    def test_base_point_is_the_column_mean_of_the_lowest_rows(self):
        m = np.zeros((120, 60), bool)
        m[10:100, 20:30] = True           # body
        m[95:100, 30:40] = True           # a foot to the right at the bottom
        u, v = fm.base_point(m)
        self.assertEqual(v, 99.0)
        self.assertAlmostEqual(u, np.nonzero(m[94:100])[1].mean())   # 6 % of 90 rows: the lowest 6 rows
        self.assertIsNone(fm.base_point(np.zeros((5, 5), bool)))

    def test_position_error_splits_across_and_along_the_ray(self):
        cam = synthetic_camera()
        box = (0, 0, 2048, 1024)
        a, b = np.array([[1.0, 0.0, 0.0]]), np.array([[1.0, 1.0, 0.0]])   # 1 m farther from the camera (camera looks along +y)
        pa, pb = veo_camera.project(cam, "left", a)[0], veo_camera.project(cam, "left", b)[0]
        e = fm.position_error(cam, "left", box, pb, pa)
        self.assertAlmostEqual(e["positionM"], 1.0, places=3)
        self.assertGreater(e["alongM"], 0.9)
        self.assertLess(abs(e["acrossM"]), 0.1)
        c = veo_camera.project(cam, "left", np.array([[2.0, 0.0, 0.0]]))[0]
        e = fm.position_error(cam, "left", box, c, pa)
        self.assertGreater(abs(e["acrossM"]), 0.9)

    def test_iou(self):
        a = np.zeros((10, 10), bool)
        b = np.zeros((10, 10), bool)
        a[:, :5] = True
        b[:, 3:8] = True
        self.assertAlmostEqual(fm.iou(a, b), 20 / 80)
        self.assertEqual(fm.iou(np.zeros((2, 2), bool), np.zeros((2, 2), bool)), 0.0)


class ColourTest(unittest.TestCase):
    def test_ciede2000_against_the_published_pairs(self):
        for lab1, lab2, expected in SHARMA:
            self.assertAlmostEqual(float(fm.ciede2000(lab1, lab2)), expected, places=4, msg=(lab1, lab2))
            self.assertAlmostEqual(float(fm.ciede2000(lab2, lab1)), expected, places=4)
        many = fm.ciede2000(np.array([p[0] for p in SHARMA]), np.array([p[1] for p in SHARMA]))
        np.testing.assert_allclose(many, [p[2] for p in SHARMA], atol=1e-4)

    def test_region_colours(self):
        h, w = 40, 40
        region = np.full((h, w), -1)
        region[5:20, 10:30] = fm.REGIONS.index("shirt")
        region[20:22, 10:30] = fm.REGIONS.index("shorts")    # two rows: nothing left after erosion
        mask = np.zeros((h, w), bool)
        mask[:, :] = True
        render = np.zeros((h, w, 3), np.uint8)
        video = np.zeros((h, w, 3), np.uint8)
        render[...] = (40, 160, 40)
        video[...] = (40, 160, 40)
        same = fm.region_colours(fm.to_lab(render), fm.to_lab(video), region, mask)
        self.assertAlmostEqual(same["shirt"], 0.0, places=6)
        self.assertIsNone(same["shorts"])
        self.assertIsNone(same["skin"])
        video[...] = (40, 120, 40)
        diff = fm.region_colours(fm.to_lab(render), fm.to_lab(video), region, mask)
        self.assertGreater(diff["shirt"], 5)
        mask[:, :] = False
        self.assertIsNone(fm.region_colours(fm.to_lab(render), fm.to_lab(video), region, mask)["shirt"])


class PitchBallTest(unittest.TestCase):
    def test_pitch_stats_find_the_stripes(self):
        h, w = 60, 200
        x = np.tile(np.arange(w) / 5.0, (h, 1))            # 5 px per metre along the length
        stripes = (np.floor(x / 5) % 2) * 20               # 5 m stripes
        video = np.dstack([np.full((h, w), 40.0), 120 + stripes, np.full((h, w), 40.0)]).astype(np.uint8)
        flat = np.dstack([np.full((h, w), 40.0), np.full((h, w), 130.0), np.full((h, w), 40.0)]).astype(np.uint8)
        free = np.ones((h, w), bool)
        same = fm.pitch_stats(fm.to_lab(video), fm.to_lab(video), free, x)
        self.assertAlmostEqual(same["stripeCorrelation"], 1.0, places=6)
        self.assertAlmostEqual(same["contrastRatio"], 1.0, places=6)
        none = fm.pitch_stats(fm.to_lab(flat), fm.to_lab(video), free, x)
        self.assertLess(none["contrastRatio"], 0.2)
        self.assertIsNone(fm.pitch_stats(fm.to_lab(flat), fm.to_lab(video), np.zeros((h, w), bool), x))

    def test_ball_error(self):
        cam = synthetic_camera()
        ball = np.array([0.0, 0.0, 0.11])
        uv = veo_camera.project(cam, "left", [ball])[0]
        e = fm.ball_error(cam, 0, ball, np.array([0, uv[0] + 3, uv[1] + 4]), 0.05)
        self.assertEqual(e["status"], "measured")
        self.assertAlmostEqual(e["errorPx"], 5.0, places=6)
        self.assertAlmostEqual(e["errorM"], 0.25, places=6)
        self.assertEqual(fm.ball_error(cam, 0, ball, np.array([np.nan] * 3), 0.05)["reason"], "notDetected")
        self.assertEqual(fm.ball_error(cam, 0, ball, np.array([1, uv[0], uv[1]]), 0.05)["reason"], "notDetected")


class LineCheckTest(unittest.TestCase):
    def test_a_line_shifted_by_two_pixels_is_found_two_pixels_off(self):
        def image(row):
            img = np.full((80, 200), 40.0, np.float32)
            img[row - 1:row + 2, :] = 200.0
            return img
        u = np.arange(10, 190, 1.0)
        uv = np.column_stack([u, np.full(len(u), 40.0)])
        inside = uv + [0, 3.0]
        d = fm.line_offset(image(42), image(40), [(uv, inside, False)])
        self.assertAlmostEqual(d, 2.0, delta=0.3)
        self.assertAlmostEqual(fm.line_offset(image(40), image(40), [(uv, inside, False)]), 0.0, delta=0.2)
        self.assertIsNone(fm.line_offset(np.zeros((80, 200), np.float32), image(40), [(uv, inside, False)]))


if __name__ == "__main__":
    unittest.main()
