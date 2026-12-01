"""Face from the video: frontal frames, skin, shape, hairline, split halves (tools/face_video.py; 019 T061)."""
import sys
import unittest
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import face_video as fvid  # noqa: E402

SKIN, HAIR, GRASS = (90, 130, 190), (20, 30, 50), (40, 120, 50)        # BGR
HAIR_LAB = cv2.cvtColor(np.float32([[HAIR[::-1]]]) / 255.0, cv2.COLOR_RGB2Lab)[0, 0]


def head(width=20, height=26, hair_rows=7, scale=1):
    """Crop with a frontal head: crown at row 17·scale, eyes at crown + height/2, hair on the top `hair_rows` rows."""
    s = scale
    image = np.zeros((70 * s, 60 * s, 3), np.uint8)
    image[:] = GRASS
    mask = np.zeros((70 * s, 60 * s), bool)
    cx, crown = 30 * s, 17 * s
    cy = crown + height * s / 2
    yy, xx = np.mgrid[0:70 * s, 0:60 * s]
    mask[((xx - cx) / (width * s / 2)) ** 2 + ((yy - cy) / (height * s / 2)) ** 2 <= 1.0] = True
    image[mask] = SKIN
    image[mask & (yy < crown + hair_rows * s)] = HAIR
    eye_y = crown + height * s / 2
    kp = np.zeros((17, 3))
    kp[0] = (cx, eye_y + 4 * s, 0.9)
    kp[1], kp[2] = (cx - 5 * s, eye_y, 0.9), (cx + 5 * s, eye_y, 0.9)
    kp[3], kp[4] = (cx - 9 * s, eye_y + s, 0.8), (cx + 9 * s, eye_y + s, 0.8)
    return image, mask, kp


class Frontal(unittest.TestCase):
    def test_nose_between_eyes_and_ears(self):
        _, _, kp = head()
        self.assertTrue(fvid.frontal(kp))
        turned = kp.copy()
        turned[0, 0] = kp[2, 0] + 1                       # the nose beyond an eye: turned away by more than about 45°
        self.assertFalse(fvid.frontal(turned))
        unsure = kp.copy()
        unsure[1, 2] = 0.2
        self.assertFalse(fvid.frontal(unsure))


class HeadMeasure(unittest.TestCase):
    def test_skin_shape_and_hairline(self):
        image, mask, kp = head()
        m = fvid.head_measure(image, mask, kp, HAIR_LAB)
        skin_lab = cv2.cvtColor(np.float32([[SKIN]]) / 255.0, cv2.COLOR_BGR2Lab)[0, 0]
        np.testing.assert_allclose(m["skin"], skin_lab, atol=0.5)           # the hair is left out of the skin
        self.assertAlmostEqual(m["shape"], 20 / 26, delta=0.06)
        self.assertAlmostEqual(m["hairline"], 7 / 26, delta=0.05)

    def test_hairline_below_the_eyes_is_not_one(self):
        image, mask, kp = head(hair_rows=16)                 # "hair" down past the eyes: a forehead in shade
        self.assertIsNone(fvid.head_measure(image, mask, kp, HAIR_LAB)["hairline"])

    def test_small_head_is_not_measured(self):
        image, mask, kp = head(width=10, height=12)
        kp[3:5, 2] = 0.1
        self.assertIsNone(fvid.head_measure(image, mask, kp, HAIR_LAB))


def measure(shape=0.78, hairline=0.27, skin=(60.0, 15.0, 25.0)):
    return {"skin": np.array(skin), "shape": shape, "hairline": hairline, "width": 20}


class Decide(unittest.TestCase):
    def test_stable_values(self):
        rng = np.random.default_rng(0)
        samples = [(f, measure(0.78 + rng.normal(0, 0.01), 0.27 + rng.normal(0, 0.01))) for f in range(0, 24, 2)]
        d = fvid.decide(samples)
        self.assertEqual((d["source"], d["reason"], d["frames"]), ("video", None, 12))
        self.assertAlmostEqual(d["shape"], 0.78, delta=0.01)
        self.assertAlmostEqual(d["hairline"], 0.27, delta=0.01)
        self.assertEqual(len(d["skin"]), 3)

    def test_halves_that_disagree_leave_the_value_null(self):
        samples = [(f, measure(0.70 if i % 2 else 0.90, 0.27)) for i, f in enumerate(range(0, 24, 2))]
        d = fvid.decide(samples)
        self.assertIsNone(d["shape"])
        self.assertIsNotNone(d["hairline"])
        skins = [(f, measure(skin=(60.0, 15.0, 25.0) if i % 2 else (45.0, 25.0, 10.0))) for i, f in enumerate(range(0, 24, 2))]
        self.assertIsNone(fvid.decide(skins)["skin"])

    def test_no_usable_face(self):
        self.assertEqual(fvid.decide([(0, None), (2, None)]),
                         {"skin": None, "shape": None, "hairline": None, "frames": 0, "source": "default", "reason": "no usable face"})
        self.assertEqual(fvid.decide([(f, measure()) for f in range(fvid.MIN_FRAMES - 1)])["reason"], "too few frontal frames")

    def test_origins(self):
        meta = {"entities": []}
        fvid.apply(meta, {"own-6": {"skin": [190, 130, 100], "shape": None, "hairline": 0.3, "frames": 9, "source": "video", "reason": None}})
        players = meta["looks"]["origin"]["players"]["own-6"]
        self.assertEqual(players["faceSkin"], {"origin": "measured", "source": "video-face"})
        self.assertEqual(players["faceShape"], {"origin": "default", "source": "unreadable"})
        self.assertEqual(meta["looks"]["faceVideo"]["own-6"]["frames"], 9)


if __name__ == "__main__":
    unittest.main()
