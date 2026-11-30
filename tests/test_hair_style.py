import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import hair_style as hs

GRASS, SKIN, HAIR, SHIRT = (60, 140, 70), (120, 160, 210), (30, 45, 70), (40, 40, 200)   # BGR


def back_view(length, size=(600, 400)):
    """Synthetic back view: head (crown at row 50), neck, shirt; hair from the crown down to `length` head heights, as a band over the neck
    and shoulders when it is longer than the head."""
    image = np.zeros((*size, 3), np.uint8)
    image[:] = GRASS
    mask = np.zeros(size, np.uint8)
    cv2.circle(mask, (200, 95), 45, 1, -1)
    mask[130:175, 180:220] = 1                      # neck
    mask[175:550, 100:300] = 1                      # torso
    mask = mask.astype(bool)
    image[mask] = SKIN
    image[175:550][mask[175:550]] = SHIRT
    top, neck, _, _ = hs.head_rows(mask)
    hair = np.zeros(size, bool)
    hair[top:int(top + length * (neck - top))] = True
    hair[:, :150] = hair[:, 250:] = False          # the head is narrower than this band; below it the hair hangs over neck and shoulders
    image[hair & mask] = HAIR
    return image, mask, neck - top


def skin_lab():
    return cv2.cvtColor(np.uint8([[SKIN]]), cv2.COLOR_BGR2LAB)[0, 0].astype(np.float32)


class StyleTest(unittest.TestCase):
    def test_thresholds(self):
        self.assertEqual(hs.style_of(0.85), "short")
        self.assertEqual(hs.style_of(1.1), "medium")
        self.assertEqual(hs.style_of(1.4), "long")


class MeasureTest(unittest.TestCase):
    def test_short_medium_long(self):
        for length, style in ((0.8, "short"), (1.15, "medium"), (1.5, "long")):
            image, mask, _ = back_view(length)
            found, _ = hs.measure(image, mask, skin_lab())
            self.assertAlmostEqual(found["length"], length, delta=0.05, msg=style)
            self.assertEqual(hs.style_of(found["length"]), style)

    def test_colour_is_the_hair_unchanged(self):
        image, mask, _ = back_view(0.8)
        found, _ = hs.measure(image, mask, skin_lab())
        self.assertEqual(found["colour"], list(HAIR[::-1]))

    def test_side_view_scaled(self):
        image, mask, _ = back_view(0.8)
        back, _ = hs.measure(image, mask, skin_lab())
        side, _ = hs.measure(image, mask, skin_lab(), side=True)
        self.assertGreater(side["length"], back["length"])

    def test_bald_crown_is_unclear(self):
        image, mask, _ = back_view(0.8)
        image[mask] = SKIN
        image[175:550][mask[175:550]] = SHIRT
        with self.assertRaises(hs.UnclearHair):
            hs.measure(image, mask, skin_lab())

    def test_no_person(self):
        with self.assertRaises(hs.UnclearHair):
            hs.head_rows(np.zeros((100, 100), bool))

    def test_tiny_person(self):
        mask = np.zeros((100, 100), bool)
        mask[10:15, 40:60] = True
        with self.assertRaises(hs.UnclearHair):
            hs.head_rows(mask)


class PlayerTest(unittest.TestCase):
    def test_no_view_gives_default_with_reason(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "own-5").mkdir()
            h = hs.player_hair(None, d, "own-5")
        self.assertEqual((h["style"], h["source"], h["colour"]), ("short", "default", None))
        self.assertIn("no image-AI", h["reason"])

    def test_legacy_view_names(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "own-5").mkdir()
            (Path(d) / "own-5" / "hinten.png").write_bytes(b"")
            self.assertEqual(hs.view_file(d, "own-5", "back").name, "hinten.png")
            self.assertIsNone(hs.view_file(d, "own-5", "front"))


if __name__ == "__main__":
    unittest.main()
