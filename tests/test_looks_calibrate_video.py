"""Video side of the colour calibration: parts found by keypoints, not by the render's pixels (tools/looks_calibrate.py; 019 T044)."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import fidelity_measure as fm  # noqa: E402
import looks_calibrate as lc  # noqa: E402

SKIN, SHIRT, GRASS, BOOT = (90, 130, 190), (40, 30, 170), (40, 120, 50), (20, 20, 20)     # BGR


def person(sleeves=SKIN):
    """120 x 80 crop: shirt torso, one forearm from (20, 40) to (20, 70), shank (40, 70) → ankle (40, 100), grass around."""
    image = np.zeros((120, 80, 3), np.uint8)
    image[:] = GRASS
    mask = np.zeros((120, 80), bool)
    image[30:70, 30:50], mask[30:70, 30:50] = SHIRT, True
    image[40:72, 16:25], mask[40:72, 16:25] = sleeves, True
    image[100:112, 36:45], mask[100:112, 36:45] = BOOT, True
    mask[70:100, 37:44] = True
    kp = np.zeros((17, 3))
    kp[5], kp[6], kp[11], kp[12] = (32, 32, 0.9), (48, 32, 0.9), (48, 68, 0.9), (32, 68, 0.9)
    kp[7], kp[9] = (20, 40, 0.9), (20, 70, 0.9)
    kp[13], kp[15] = (40, 70, 0.9), (40, 100, 0.9)
    return image, mask, kp


class VideoParts(unittest.TestCase):
    def test_forearm_skin_and_boots(self):
        image, mask, kp = person()
        got = lc.video_medians(image, fm.to_lab(image), mask, kp, ("skin", "boots"))
        np.testing.assert_allclose(got["skin"], lc.srgb_to_linear(SKIN[::-1]), atol=0.02)
        np.testing.assert_allclose(got["boots"], lc.srgb_to_linear(BOOT[::-1]), atol=0.02)

    def test_grass_outside_the_mask_is_not_skin(self):
        image, mask, kp = person()
        mask[40:72, 16:25] = False                         # the arm is not in the video mask: the band holds only grass
        self.assertNotIn("skin", lc.video_medians(image, fm.to_lab(image), mask, kp, ("skin",)))

    def test_long_sleeves_are_not_skin(self):
        image, mask, kp = person(sleeves=SHIRT)
        self.assertNotIn("skin", lc.video_medians(image, fm.to_lab(image), mask, kp, ("skin",)))

    def test_dark_red_kit_in_the_forearm_band_is_not_skin(self):
        image, mask, kp = person(sleeves=(0, 0, 110))      # a shaded red sleeve: unlike the lit shirt, but not of skin colour
        self.assertNotIn("skin", lc.video_medians(image, fm.to_lab(image), mask, kp, ("skin",)))

    def test_green_pixels_are_not_hair(self):
        image, mask, kp = person()
        kp[1], kp[2] = (36, 22, 0.9), (44, 22, 0.9)        # eyes: the hair box lies above them
        mask[5:22, 30:50] = True
        image[5:22, 30:50] = GRASS
        self.assertNotIn("hair", lc.video_medians(image, fm.to_lab(image), mask, kp, ("hair",)))
        image[5:22, 30:50] = (20, 40, 70)                 # brown hair
        np.testing.assert_allclose(lc.video_medians(image, fm.to_lab(image), mask, kp, ("hair",))["hair"],
                                   lc.srgb_to_linear([70, 40, 20]), atol=0.01)

    def test_without_keypoints_nothing(self):
        image, mask, kp = person()
        kp[:, 2] = 0.1
        self.assertEqual(lc.video_medians(image, fm.to_lab(image), mask, kp), {})


if __name__ == "__main__":
    unittest.main()
