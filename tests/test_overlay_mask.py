"""tools/overlay_mask.py: a fixed logo over a panning picture is graphics, the moving picture and still grass are not (032 US1)."""
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import overlay_mask  # noqa: E402


def panning(n=12):
    """Frames of a striped stand over grass that pans by 7 pixels per frame, with a fixed white-on-black logo at the top left."""
    frames = []
    for k in range(n):
        img = np.zeros((120, 200, 3), np.uint8)
        img[60:] = (40, 130, 40)                                  # grass, nearly uniform: still, but grass
        xs = (np.arange(200) + 7 * k) % 20 < 10
        img[:60][:, xs] = (180, 60, 60)                           # stand stripes that move
        img[:60][:, ~xs] = (60, 60, 180)
        img[5:20, 5:40] = 0                                       # the logo
        img[9:16, 10:35] = 255
        frames.append(img)
    return frames


class Mask(unittest.TestCase):
    def test_fixed_logo_is_graphics(self):
        mask = overlay_mask.overlay_mask(panning())
        self.assertTrue(mask[9:16, 10:35].all())

    def test_moving_stand_and_still_grass_are_not(self):
        mask = overlay_mask.overlay_mask(panning())
        self.assertFalse(mask[30:55, 60:].any())
        self.assertFalse(mask[70:, :].any())

    def test_too_few_frames_is_an_error(self):
        with self.assertRaises(ValueError):
            overlay_mask.overlay_mask(panning(3))


if __name__ == "__main__":
    unittest.main()


class Points(unittest.TestCase):
    def test_points_on_the_graphics(self):
        mask = overlay_mask.overlay_mask(panning())
        self.assertEqual(overlay_mask.inside(mask, [[20, 12], [100, 90], [-5, 3], [500, 10]]).tolist(), [True, False, False, False])

    def test_saved_mask_reads_back(self):
        import tempfile
        mask = overlay_mask.overlay_mask(panning())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "det.json.overlay.png"
            Path(path).write_bytes(overlay_mask.png(mask))
            np.testing.assert_array_equal(overlay_mask.load(path), mask)
            self.assertIsNone(overlay_mask.load(Path(tmp) / "missing.png"))
