"""Skin tone per player from the video (tools/skin_video.py, owner decision 2026-12-02): face lightness against the turf in the same
frame, a level for the pitch, a natural skin hue; dark players dark, no olive or green skin from the video's colour cast."""
import sys
import unittest
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import provenance  # noqa: E402
import skin_video as sv  # noqa: E402


def face(frame, lightness, a=2.0, b=30.0):
    """A sample with a frontal face; a* 2, b* 30: the video's olive cast."""
    return {"frame": frame, "lens": "left", "faceSkin": [lightness, a, b], "limbSkin": None}


def lab(rgb):
    return cv2.cvtColor(np.float32([[rgb]]) / 255.0, cv2.COLOR_RGB2Lab)[0, 0]


TURF = {(f, "left"): 21.0 for f in range(0, 40, 2)}


class RatioTest(unittest.TestCase):
    def test_brighter_frame_does_not_make_lighter_skin(self):
        dark_frames = [face(f, 20.0) for f in range(0, 16, 2)]
        bright = {(f, "left"): 30.0 for f in range(0, 16, 2)}     # same face and turf in a brighter exposure
        bright_frames = [face(f, sv.lightness(sv.luminance(20.0) * sv.luminance(30.0) / sv.luminance(21.0))) for f in range(0, 16, 2)]
        self.assertAlmostEqual(sv.face_ratio(dark_frames, TURF)[0], sv.face_ratio(bright_frames, bright)[0], places=3)

    def test_frames_without_turf_do_not_count(self):
        self.assertEqual(sv.face_ratio([face(f, 20.0) for f in range(100, 120, 2)], TURF), (None, 0))

    def test_face_uses_turf_from_the_same_lens(self):
        sample = face(0, 30.0)
        ratio, count = sv.face_ratio([sample] * sv.MIN_SAMPLES, {(0, "right"): 80.0})
        self.assertEqual((ratio, count), (None, 0))

    def test_too_few_faces_give_none(self):
        self.assertEqual(sv.face_ratio([face(f, 20.0) for f in range(0, 2 * (sv.MIN_SAMPLES - 1), 2)], TURF)[0], None)

    def test_limbs_do_not_count(self):
        cloth = [{"frame": f, "faceSkin": None, "limbSkin": [0.2, 0.1, 0.05]} for f in range(0, 40, 2)]
        self.assertEqual(sv.face_ratio(cloth, TURF), (None, 0))


class SkinTest(unittest.TestCase):
    def test_level_turns_the_ratio_into_skin_lightness(self):
        self.assertAlmostEqual(sv.luminance(sv.skin_lightness(2.0, 0.15)), 0.3, places=3)

    def test_lightness_stays_human(self):
        self.assertEqual(sv.skin_lightness(100.0), sv.SKIN_LIGHTNESS[1])
        self.assertEqual(sv.skin_lightness(0.01), sv.SKIN_LIGHTNESS[0])

    def test_hue_is_skin_not_the_video_cast(self):
        for l_star in (30.0, 50.0, 70.0):
            _, a, b = lab(sv.skin_colour(l_star))
            hue = np.degrees(np.arctan2(b, a))
            self.assertTrue(40.0 < hue < 65.0, (l_star, a, b))
            self.assertGreater(a, 6.0)          # red enough: not olive

    def test_dark_player_darker_than_light_player(self):
        d = sv.decide({"dark": [face(f, 20.6) for f in range(0, 16, 2)], "light": [face(f, 36.9) for f in range(0, 16, 2)]}, TURF)
        self.assertLess(d["dark"]["lightness"], d["light"]["lightness"])
        self.assertLess(sum(d["dark"]["skin"]), sum(d["light"]["skin"]))

    def test_apply_writes_tone_and_drops_unmeasured(self):
        m = {"entities": [{"id": p, "kind": "player", "team": "own"} for p in "ab"],
             "looks": {"skin": {"a": [200, 150, 125], "b": [200, 150, 125]}, "face": {}, "fromPhoto": {},
                       "skinVideo": {"b": [120, 90, 70]}}}
        provenance.record(m, "b", "skin", "measured", "video-calibration")
        d = sv.decide({"a": [face(f, 25.0) for f in range(0, 16, 2)], "b": [face(0, 25.0)]}, TURF)
        sv.apply(m, d, 0.2, "owner-judgement", 21.0)
        self.assertIn("a", m["looks"]["skinVideo"])
        self.assertNotIn("b", m["looks"]["skinVideo"])
        self.assertNotIn("skin", m["looks"]["origin"]["players"]["b"])
        self.assertEqual(m["looks"]["skinLight"]["levelSource"], "owner-judgement")
        self.assertEqual(m["looks"]["skinLight"]["players"]["b"]["source"], "default")
        self.assertEqual(provenance.origin_of(m, "a", "skin")["source"], "video-samples")
        del m["looks"]["origin"]
        self.assertIn(("a", "skin", "measured", "video-samples"), provenance.derive(m))


if __name__ == "__main__":
    unittest.main()
