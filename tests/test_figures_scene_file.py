import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from tests import figures_scene as fs
from figures import scene_file


class LoadTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.content = {"match": "home-1"}
        for key in scene_file.INPUTS:
            (self.folder / key).touch()
            self.content[key] = str(self.folder / key)

    def write(self, content):
        path = self.folder / "first-half.json"
        path.write_text(content if isinstance(content, str) else json.dumps(content))
        return path

    def test_reads_the_inputs_and_names_the_output_after_the_file(self):
        config = scene_file.load(self.write(self.content))
        self.assertEqual(config.video, self.folder / "video")
        self.assertEqual(config.scene, Path("data/work/figures/first-half/scene"))

    def test_names_missing_and_unknown_keys(self):
        del self.content["camera"]
        self.content["vidoe"] = "x"
        with self.assertRaisesRegex(scene_file.SceneFileError, "missing keys: camera; unknown keys: vidoe"):
            scene_file.load(self.write(self.content))

    def test_a_railing_is_optional_and_complete(self):
        rail = {"y": -30.5, "height": 1, "post": 2.4, "first": -8}
        self.assertIsNone(scene_file.load(self.write(self.content)).rail)
        self.assertEqual(scene_file.load(self.write({**self.content, "rail": rail})).rail, rail)
        for wrong in ({**rail, "post": 0}, {"y": -30.5}, {**rail, "y": "far"}, {**rail, "y": float("inf")}, {**rail, "first": float("nan")}):
            with self.subTest(wrong), self.assertRaisesRegex(scene_file.SceneFileError, "rail"):
                scene_file.load(self.write({**self.content, "rail": wrong}))

    def test_names_an_input_that_does_not_exist(self):
        self.content["video"] = str(self.folder / "gone.mp4")
        with self.assertRaisesRegex(scene_file.SceneFileError, "not found: video"):
            scene_file.load(self.write(self.content))

    def test_the_output_cannot_be_the_source(self):
        with mock.patch.object(scene_file, "OUTPUT", self.folder / "out"):
            (self.folder / "out/first-half/scene").mkdir(parents=True)
            (self.folder / "link").symlink_to(self.folder / "out/first-half/scene")
            self.content["source"] = str(self.folder / "link")
            with self.assertRaisesRegex(scene_file.SceneFileError, "source is the output"):
                scene_file.load(self.write(self.content))

    def test_the_name_of_the_match_cannot_leave_the_folder(self):
        for name in ("../other", "", 7):
            with self.subTest(name), self.assertRaisesRegex(scene_file.SceneFileError, "match"):
                scene_file.load(self.write({**self.content, "match": name}))

    def test_rejects_broken_json_and_other_content(self):
        for text in ("{", "[]"):
            with self.subTest(text), self.assertRaises(scene_file.SceneFileError):
                scene_file.load(self.write(text))


class SceneTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        nobody = np.full((fs.FRAMES, 2), np.nan)
        late = fs.line((0, 0), (5, 0))
        late[:40] = np.nan
        fs.write_scene(Path(folder.name) / "s", {"far": fs.line((0, 20), (5, 20)), "ball": fs.line((0, 0), (1, 1)), "late": late, "gone": nobody,
                                                 "coach": fs.line((0, -33), (5, -33))})
        self.scene = scene_file.read_scene(Path(folder.name) / "s")

    def test_missing_frames_have_neither_place_nor_pose(self):
        self.assertTrue(np.isnan(self.scene.path("late")[:40]).all())
        joints = self.scene.joints[:, self.scene.players.index("late")]
        self.assertTrue(np.isnan(joints[:40]).all())
        self.assertFalse(np.isnan(joints[40:]).any())

    def test_present_leaves_out_who_never_appears(self):
        self.assertEqual(self.scene.present(), ["far", "late", "coach"])

    def test_on_pitch_orders_by_distance_and_leaves_out_people_beside_it(self):
        self.assertEqual(scene_file.on_pitch(self.scene, (0, -40, 8)), ["late", "far"])


class ForEachTest(unittest.TestCase):
    def test_one_failure_does_not_stop_the_others(self):
        done = []

        def work(player):
            if player == "b":
                raise ValueError("no such view")
            done.append(player)
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(scene_file.for_each("abc", work), 1)
        self.assertEqual(done, ["a", "c"])
        self.assertIn("no such view", errors.getvalue())
        self.assertEqual(scene_file.for_each("ac", work), 0)


if __name__ == "__main__":
    unittest.main()
