import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import veo_camera as vc


class EmptyVideo:
    def get(self, prop):
        return 100

    def set(self, prop, value):
        return True

    def read(self):
        return False, None


def write(directory, data):
    path = Path(directory) / "landmarks.json"
    path.write_text(json.dumps(data))
    return path


def good(n=19):
    return [[0.0, 0.0, 0.0, 0.0, 0.0, 10.0 + i, 20.0 + i] for i in range(n)]


class BackgroundTest(unittest.TestCase):
    def test_video_without_readable_frames_is_explained(self):
        with mock.patch.object(vc.video_io, "open_video", lambda path: EmptyVideo()):
            with self.assertRaises(SystemExit) as ctx:
                vc.background("broken.mp4")
        self.assertIn("No frame of broken.mp4", str(ctx.exception))


class LandmarksTest(unittest.TestCase):
    def stop(self, data):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(SystemExit) as ctx:
                vc.read_landmarks(write(d, data))
        return str(ctx.exception)

    def test_good_points_are_read(self):
        with tempfile.TemporaryDirectory() as d:
            out = vc.read_landmarks(write(d, {"left": good(), "right": good(7)}))
        self.assertEqual(out["left"].shape, (19, 7))

    def test_missing_lens_is_named(self):
        self.assertIn("right lens", self.stop({"left": good()}))

    def test_empty_list_says_how_many_are_needed(self):
        self.assertIn("at least 6", self.stop({"left": [], "right": good()}))

    def test_too_few_points(self):
        self.assertIn("at least 6", self.stop({"left": good(3), "right": good()}))

    def test_wrong_row_length(self):
        self.assertIn("7 numbers", self.stop({"left": [[1, 2, 3]] * 10, "right": good()}))

    def test_not_a_number(self):
        bad = good()
        bad[2][5] = None
        self.assertIn("left lens", self.stop({"left": bad, "right": good()}))

    def test_a_single_number_instead_of_a_list_is_explained(self):
        self.assertIn("at least 6", self.stop({"left": 0, "right": good()}))

    def test_infinite_number(self):
        bad = good()
        bad[2][5] = float("inf")
        self.assertIn("infinite", self.stop({"left": bad, "right": good()}))


class LineDeviationsTest(unittest.TestCase):
    def test_no_traced_line_is_explained(self):
        for empty in ({}, {("left", "half"): np.zeros(0)}):
            with self.assertRaises(SystemExit) as ctx:
                vc.line_deviations(empty)
            self.assertIn("No pitch line was found", str(ctx.exception))

    def test_deviations_are_absolute_and_joined(self):
        out = vc.line_deviations({("left", "a"): np.array([-1.0, 2.0]), ("right", "b"): np.array([-3.0])})
        self.assertEqual(sorted(out), [1.0, 2.0, 3.0])


class SolveTest(unittest.TestCase):
    def test_failed_least_squares_is_explained(self):
        fit = vc.Fit(np.zeros((20, 20, 3), np.uint8), {lens: np.zeros((6, 7)) for lens in vc.LENSES}, {})
        with mock.patch.object(vc, "least_squares", side_effect=ValueError("Residuals are not finite in the initial point.")):
            with self.assertRaises(SystemExit) as ctx:
                fit.solve(np.zeros(20), vc.free_parameters(), lines=False)
        self.assertIn("camera fit failed", str(ctx.exception))
        self.assertIn("Residuals are not finite", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
