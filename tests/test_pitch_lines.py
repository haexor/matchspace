"""tools/pitch_lines.py: line mask, grass filter and chamfer distance (032 US1, drawn out of live/calib/extrinsics.py)."""
from pathlib import Path
import sys
import unittest

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import pitch_lines  # noqa: E402


def turf_with_line(board=False):
    """Green turf (BGR) with one vertical white line at x = 100; optionally a white stripe on a dark board above the pitch."""
    img = np.zeros((200, 400, 3), np.uint8)
    img[:] = (40, 130, 40)
    img[:, 99:102] = 235
    if board:
        img[:40] = (30, 30, 30)
        img[15:18, :] = 235
    return img


class Mask(unittest.TestCase):
    def test_line_is_found(self):
        mask = pitch_lines.line_mask(turf_with_line())
        self.assertTrue(mask[:, 99:102].any(axis=1).mean() > 0.9)
        self.assertFalse(mask[:, :90].any())

    def test_board_above_the_pitch_is_dropped_on_grass(self):
        img = turf_with_line(board=True)
        self.assertTrue(pitch_lines.line_mask(img)[15:18].any())
        self.assertFalse(pitch_lines.line_mask(img, on_grass=True)[10:20, 150:].any())

    def test_ignored_pixels_are_left_out(self):
        ignore = np.zeros((200, 400), bool)
        ignore[:, 90:110] = True
        self.assertFalse(pitch_lines.line_mask(turf_with_line(), ignore=ignore).any())

    def test_faint_line_beside_a_bright_shirt_is_found_on_grass(self):
        img = np.zeros((200, 400, 3), np.uint8)
        img[:] = (40, 110, 40)
        img[:, 99:102] = (75, 140, 75)          # faint line under floodlight: about 35 grey levels above the grass
        img[60:120, 250:255] = 255              # a white shirt (thin, so the top-hat sees it), far brighter
        ignore = np.zeros((200, 400), bool)
        ignore[55:125, 245:267] = True          # its person box
        self.assertFalse(pitch_lines.line_mask(img)[:, 99:102].any())
        mask = pitch_lines.line_mask(img, ignore=ignore, on_grass=True)
        self.assertTrue(mask[:, 99:102].any(axis=1).mean() > 0.9)
        self.assertFalse(mask[55:125, 245:267].any())

    def test_no_lines_is_an_error(self):
        with self.assertRaises(pitch_lines.NoLines):
            pitch_lines.Evidence(np.zeros((50, 50), bool), 50)


class Chamfer(unittest.TestCase):
    def setUp(self):
        self.evidence = pitch_lines.Evidence(pitch_lines.line_mask(turf_with_line()), 400)

    def samples(self, x):
        ys = np.linspace(5, 195, 60)
        return np.column_stack([np.full_like(ys, x), ys]), np.full(len(ys), 10.0)

    def test_on_the_line_scores_near_zero(self):
        self.assertLess(pitch_lines.chamfer_score(*self.samples(100.0), self.evidence), 1.5)

    def test_score_grows_with_the_offset(self):
        near = pitch_lines.chamfer_score(*self.samples(105.0), self.evidence)
        far = pitch_lines.chamfer_score(*self.samples(115.0), self.evidence)
        self.assertLess(near, far)

    def test_samples_behind_the_camera_do_not_count(self):
        pixels, depth = self.samples(100.0)
        self.assertEqual(pitch_lines.chamfer_score(pixels, -depth, self.evidence), np.inf)

    def test_residuals_have_a_fixed_length(self):
        pixels, depth = self.samples(100.0)
        self.assertEqual(len(pitch_lines.chamfer_residuals(pixels, depth, self.evidence)), len(pixels) + len(self.evidence.line_pixels))
        self.assertEqual(len(pitch_lines.chamfer_residuals(pixels[:5], depth[:5], self.evidence)), 5 + len(self.evidence.line_pixels))

    def test_model_points_leave_the_crossbars_out_unless_asked(self):
        ground = pitch_lines.model_points(105.0, 68.0, 1.0)
        everything = pitch_lines.model_points(105.0, 68.0, 1.0, crossbars=True)
        self.assertTrue(np.all(ground[:, 2] == 0))
        self.assertGreater(len(everything), len(ground))


if __name__ == "__main__":
    unittest.main()
