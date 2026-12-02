"""Skin tone from the video (tools/looks_calibrate.py, owner decision 2026-12-02: dark players must not get light skin)."""
import sys
import unittest
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import fidelity_measure as fm  # noqa: E402
import looks_calibrate as lc  # noqa: E402
import provenance  # noqa: E402

DARK = (25, 45, 75)          # BGR: dark skin in an underexposed video (L* about 21)
SHORTS = (235, 235, 235)
SOCKS = (40, 160, 40)
GRASS = (30, 110, 40)


def legs():
    """A standing person 40 x 120 px: white shorts to mid-thigh, dark knees, green socks below; keypoints COCO."""
    h, w = 140, 60
    image = np.zeros((h, w, 3), np.uint8)
    image[:] = GRASS
    mask = np.zeros((h, w), bool)
    mask[10:130, 15:45] = True
    image[10:60, 15:45] = (20, 20, 200)          # shirt
    image[60:80, 15:45] = SHORTS
    image[80:100, 15:45] = DARK                    # knees
    image[100:125, 15:45] = SOCKS
    image[125:130, 15:45] = (10, 10, 10)
    kp = np.zeros((17, 3))
    for j, (x, y) in {5: (18, 15), 6: (42, 15), 11: (22, 58), 12: (38, 58), 13: (22, 88), 14: (38, 88),
                      15: (22, 122), 16: (38, 122)}.items():
        kp[j] = (x, y, 0.9)
    return image, mask, kp


class Knees(unittest.TestCase):
    def test_dark_knee_skin_is_measured_not_the_shorts_or_socks(self):
        image, mask, kp = legs()
        got = lc.video_medians(image, fm.to_lab(image), mask, kp, ("skin",))
        np.testing.assert_allclose(got["skin"], lc.srgb_to_linear(DARK[::-1]), atol=0.01)

    def test_dark_skin_passes_the_pixel_filter(self):
        lab = cv2.cvtColor(np.float32([[DARK]]) / 255.0, cv2.COLOR_BGR2Lab)[0, 0]
        self.assertLess(lab[0], 25)
        self.assertGreater(lab[0], lc.SKIN_L)
        self.assertTrue(lc.plausible("skin", lc.linear_to_srgb(lc.srgb_to_linear(DARK[::-1]) * 1.4)))


class Target(unittest.TestCase):
    def meta(self):
        return {"looks": {"skin": {"a": [200, 150, 120]}, "face": {"a": {"file": "faces/a.png", "skin": [210, 160, 130]}},
                          "fromPhoto": {"a": {"front": "vorn.png"}}},
                "entities": [{"id": "a", "kind": "player"}]}

    def test_starts_from_the_skin_the_figure_shows_and_writes_the_video_tone_aside(self):
        m = self.meta()
        self.assertEqual(lc.get_tint(m["looks"], "skin", "a"), [210, 160, 130])     # the face's skin colours the body
        lc.apply_steps(m, {("a", "skin"): np.full(3, 0.5)})
        self.assertEqual(m["looks"]["skin"]["a"], [200, 150, 120])                    # the image-AI tone stays
        self.assertEqual(m["looks"]["face"]["a"]["skin"], [210, 160, 130])
        darker = m["looks"]["skinVideo"]["a"]
        self.assertTrue(all(d < s for d, s in zip(darker, [210, 160, 130])))
        lc.apply_steps(m, {("a", "skin"): np.full(3, 0.9)})                         # the next round goes on from the video tone
        self.assertTrue(all(d2 < d for d2, d in zip(m["looks"]["skinVideo"]["a"], darker)))

    def test_origin_follows_the_video_tone(self):
        m = self.meta()
        self.assertIn(("a", "skin", "image-ai", "ai-views"), provenance.derive(m))
        m["looks"]["skinVideo"] = {"a": [90, 60, 40]}
        self.assertIn(("a", "skin", "measured", "video-calibration"), provenance.derive(m))


if __name__ == "__main__":
    unittest.main()
