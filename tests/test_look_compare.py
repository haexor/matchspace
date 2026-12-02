"""Judgement sheets before and after a rendering change (tools/look_compare.py, 022 research R9, SC-001, SC-003)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import fidelity_measure as fm  # noqa: E402
import look_compare as lc  # noqa: E402


class PathTest(unittest.TestCase):
    def test_stays_under_data_work(self):
        out = lc.look_dir("veo-szene-nah-ki", "before", work="/w")
        self.assertEqual(out, Path("/w/look/veo-szene-nah-ki/before"))

    def test_refuses_names_that_leave_it(self):
        for bad in ("..", "a/b", "", "x\\y"):
            with self.assertRaises(ValueError):
                lc.look_dir("veo", bad, work="/w")
        with self.assertRaises(ValueError):
            lc.look_dir("../web", "before", work="/w")


class MomentsTest(unittest.TestCase):
    def write(self, data):
        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        json.dump(data, f)
        f.close()
        return f.name

    def test_default_players_and_frames_inside_the_scene(self):
        frames, players = lc.read_moments(self.write({"frames": [300, 12, 12, -1, 40]}), 250)
        self.assertEqual(frames, [12, 40])
        self.assertEqual(players, list(lc.DEFAULT_PLAYERS))

    def test_given_players(self):
        self.assertEqual(lc.read_moments(self.write({"frames": [1], "players": ["own-6"]}), 250)[1], ["own-6"])

    def test_no_frame_is_an_error(self):
        with self.assertRaises(ValueError):
            lc.read_moments(self.write({"frames": [999]}), 250)


class SheetTest(unittest.TestCase):
    def test_side_by_side_has_the_height_and_both_halves(self):
        video, render = np.full((50, 80, 3), 10, np.uint8), np.full((100, 100, 3), 200, np.uint8)
        pair = lc.side_by_side(video, render, 120)
        self.assertEqual(pair.shape[0], 120)
        self.assertEqual(pair.shape[1], round(80 * 120 / 50) + 4 + 120)

    def test_stack_pads_narrow_rows(self):
        out = lc.stack([np.zeros((10, 30, 3), np.uint8), np.zeros((20, 50, 3), np.uint8)], gap=2)
        self.assertEqual(out.shape, (10 + 2 + 20 + 2, 50, 3))

    def test_box_of_is_padded_and_clipped(self):
        m = np.zeros((20, 20), bool)
        m[0:4, 15:20] = True
        self.assertEqual(lc.box_of(m, pad=3), (12, 0, 20, 7))
        self.assertIsNone(lc.box_of(np.zeros((4, 4), bool)))


class SkinTest(unittest.TestCase):
    def test_skin_lab_reads_only_the_players_skin(self):
        render = np.zeros((10, 10, 3), np.uint8)
        render[:, :5] = (90, 130, 190)          # BGR skin
        render[:, 5:] = (0, 0, 200)             # BGR red shirt
        region = np.full((10, 10), fm.REGIONS.index("shirt"))
        region[:, :5] = fm.REGIONS.index("skin")
        mask = np.ones((10, 10), bool)
        lab = lc.skin_lab(render, mask, region)
        expected = cv2.cvtColor(np.float32([[[90, 130, 190]]]) / 255.0, cv2.COLOR_BGR2Lab)[0, 0]
        np.testing.assert_allclose(lab, expected, atol=1e-4)
        self.assertIsNone(lc.skin_lab(render, np.zeros((10, 10), bool), region))

    def test_compare_gives_delta_e_and_order(self):
        before = {"skin": {"a": [30.0, 15.0, 20.0], "b": [60.0, 12.0, 18.0]}}
        same = lc.compare({"skin": {"a": [30.0, 15.0, 20.0], "b": [61.0, 12.0, 18.0]}}, before)
        self.assertEqual(same["skinDeltaE"]["a"], 0.0)
        self.assertTrue(same["orderKept"])
        swapped = lc.compare({"skin": {"a": [70.0, 15.0, 20.0], "b": [40.0, 12.0, 18.0], "c": None}}, before)
        self.assertFalse(swapped["orderKept"])
        self.assertNotIn("c", swapped["skinDeltaE"])

    def test_nearly_equal_players_may_swap(self):
        before = {"skin": {"a": [45.82, 10.0, 18.0], "b": [45.84, 9.0, 17.0], "c": [29.0, 14.0, 24.0]}}
        after = lc.compare({"skin": {"a": [45.64, 11.0, 19.0], "b": [45.57, 9.5, 19.0], "c": [29.0, 14.0, 24.0]}}, before)
        self.assertTrue(after["orderKept"])


if __name__ == "__main__":
    unittest.main()
