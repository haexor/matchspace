"""Skin tone per player as the median of many video samples, brought to the viewer's light (tools/skin_video.py, owner request
2026-12-02)."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import looks_calibrate as lc  # noqa: E402
import provenance  # noqa: E402
import skin_video as sv  # noqa: E402

DARK = lc.srgb_to_linear([90, 58, 30])      # dark skin in the video (L* about 27)
LIGHT = lc.srgb_to_linear([170, 125, 95])


def face(rgb_linear):
    """A sample whose frontal face has this linear RGB skin (stored as Lab like tools/player_samples.py)."""
    import cv2
    srgb = np.float32([[lc.linear_to_srgb(rgb_linear) / 255.0]])
    return {"faceSkin": [float(v) for v in cv2.cvtColor(srgb, cv2.COLOR_RGB2Lab)[0, 0]], "limbSkin": None}


def meta_with(players):
    return {"entities": [{"id": p, "kind": "player", "team": "own"} for p in players],
            "looks": {"skin": {p: [200, 150, 125] for p in players}, "face": {}, "fromPhoto": {}}}


class VideoSkinTest(unittest.TestCase):
    def test_median_ignores_single_outliers(self):
        samples = [face(DARK)] * 7 + [face(LIGHT)] * 2
        seen, n = sv.video_skin(samples)
        self.assertEqual(n, 9)
        np.testing.assert_allclose(seen, DARK, atol=2e-3)

    def test_limbs_do_not_count(self):
        cloth = {"faceSkin": None, "limbSkin": [0.2, 0.1, 0.05]}      # a base layer or sock taken for skin
        seen, n = sv.video_skin([cloth] * 20 + [face(DARK)] * 3)
        self.assertEqual(n, 3)
        self.assertIsNone(seen)

    def test_too_few_samples_give_none(self):
        seen, n = sv.video_skin([face(DARK)] * (sv.MIN_SAMPLES - 1) + [{"faceSkin": None, "limbSkin": None}] * 10)
        self.assertIsNone(seen)
        self.assertEqual(n, sv.MIN_SAMPLES - 1)


class LightFactorTest(unittest.TestCase):
    def test_factor_is_render_over_tint(self):
        looks = {"skin": {p: [200, 150, 125] for p in "abc"}, "face": {}}
        tint = lc.srgb_to_linear([200, 150, 125])
        light = np.array([0.6, 0.55, 0.5])
        samples = {(p, "skin"): [(tint * light, None)] * 8 for p in "abc"}
        np.testing.assert_allclose(sv.light_factor(samples, looks), light, rtol=1e-6)

    def test_too_few_players_give_none(self):
        looks = {"skin": {"a": [200, 150, 125]}, "face": {}}
        self.assertIsNone(sv.light_factor({("a", "skin"): [(np.ones(3) * 0.3, None)] * 40}, looks))


class DecideTest(unittest.TestCase):
    def test_dark_player_stays_dark_and_light_light(self):
        factor = np.array([0.7, 0.7, 0.7])
        d = sv.decide({"dark": [face(DARK)] * 8, "light": [face(LIGHT)] * 8}, factor)
        self.assertEqual(d["dark"]["source"], "video")
        self.assertLess(sum(d["dark"]["skin"]), sum(d["light"]["skin"]))
        np.testing.assert_allclose(lc.srgb_to_linear(d["dark"]["skin"]) * factor, DARK, atol=0.004)

    def test_green_is_no_skin(self):
        d = sv.decide({"a": [face(lc.srgb_to_linear([60, 140, 60]))] * 8}, np.ones(3))
        self.assertIsNone(d["a"]["skin"])
        self.assertIn("not a skin colour", d["a"]["reason"])

    def test_dark_skin_under_a_yellow_cast_is_skin(self):
        self.assertTrue(sv.plausible([129, 96, 45]))
        self.assertFalse(sv.plausible([110, 120, 40]))     # olive: grass at the face's edge

    def test_apply_writes_tone_and_drops_unmeasured(self):
        m = meta_with(["a", "b"])
        m["looks"]["skinVideo"] = {"b": [120, 90, 70]}
        d = sv.decide({"a": [face(DARK)] * 8, "b": [face(DARK)] * 2}, np.ones(3))
        sv.apply(m, d, np.ones(3), [5, 15])
        self.assertIn("a", m["looks"]["skinVideo"])
        self.assertNotIn("b", m["looks"]["skinVideo"])
        self.assertEqual(m["looks"]["skinLight"]["players"]["b"]["source"], "default")
        self.assertEqual(m["looks"]["skinLight"]["frames"], [5, 15])
        self.assertEqual(provenance.origin_of(m, "a", "skin")["source"], "video-samples")
        del m["looks"]["origin"]
        self.assertIn(("a", "skin", "measured", "video-samples"), provenance.derive(m))


if __name__ == "__main__":
    unittest.main()
