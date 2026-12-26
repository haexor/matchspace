import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from tests import figures_scene as fs
from figures import join_tracks, scene_file

PATH = fs.line((0, 0), (20, 0))


class JoinTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.source, self.target = Path(folder.name) / "source", Path(folder.name) / "target"

    def join(self, paths, filled, teams=None):
        fs.write_scene(self.source, paths, teams, filled)
        joined = join_tracks.copy_scene(self.source, self.target)
        return joined, scene_file.read_scene(self.target)

    def test_a_track_that_goes_on_as_another_becomes_one_person(self):
        joined, scene = self.join({"a": PATH, "b": PATH + [0, 0.5]}, {"a": [[60, 99]], "b": [[0, 49]]})
        self.assertEqual([(j["kept"], j["dropped"], j["overlap"]) for j in joined], [("a", "b", 10)])
        self.assertEqual(scene.present(), ["a"])
        self.assertAlmostEqual(scene.path("a")[10, 1], 0)
        self.assertAlmostEqual(scene.path("a")[90, 1], 0.5)
        self.assertLess(np.abs(np.diff(scene.path("a")[:, 1])).max(), 0.1)     # no jump at the hand-over

    def test_a_person_led_as_three_tracks_becomes_one_in_any_order(self):
        filled = {"a": [[35, 99]], "b": [[0, 29], [70, 99]], "c": [[0, 64]]}
        for order in ("abc", "acb", "cba"):
            with self.subTest(order), tempfile.TemporaryDirectory() as folder:
                self.source, self.target = Path(folder) / "source", Path(folder) / "target"
                joined, scene = self.join({name: PATH for name in order}, filled)
                self.assertEqual((len(joined), len(scene.present()), scene.meta["filled"]), (2, 1, {}))

    def test_what_nobody_saw_stays_marked_as_filled(self):
        _, scene = self.join({"a": PATH, "b": PATH}, {"a": [[50, 99]], "b": [[0, 59]]})
        self.assertEqual(scene.meta["filled"], {"a": [[50, 59]]})

    def test_different_people_stay_apart(self):
        handed_over = {"a": [[60, 99]], "b": [[0, 49]]}
        cases = {"other team": ({"a": PATH, "b": PATH}, handed_over, {"b": "opponent"}),
                 "too far away": ({"a": PATH, "b": PATH + [0, 5]}, handed_over, None),
                 "both seen all the time": ({"a": PATH, "b": PATH + [0, 1]}, {}, None),
                 "a long break between them": ({"a": PATH, "b": PATH}, {"a": [[30, 99]], "b": [[0, 65]]}, None)}
        for name, arguments in cases.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                self.source, self.target = Path(folder) / "source", Path(folder) / "target"
                joined, scene = self.join(*arguments)
                self.assertEqual(joined, [])
                self.assertEqual(scene.present(), ["a", "b"])

    def test_the_source_stays_as_it_is_and_other_files_come_along(self):
        fs.write_scene(self.source, {"a": PATH, "b": PATH}, None, {"a": [[60, 99]], "b": [[0, 49]]})
        (self.source / "ground.jpg").write_bytes(b"picture")
        before = {f.name: f.read_bytes() for f in self.source.rglob("*") if f.is_file()}
        join_tracks.copy_scene(self.source, self.target)
        self.assertEqual(before, {f.name: f.read_bytes() for f in self.source.rglob("*") if f.is_file()})
        self.assertEqual((self.target / "ground.jpg").read_bytes(), b"picture")
        self.assertEqual(len(json.loads((self.target / "meta.json").read_text())["joined"]), 1)


if __name__ == "__main__":
    unittest.main()
