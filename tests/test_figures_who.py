import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
from figures import best_views, scene_file, who
from tests.test_figures_recognise import BLOND, BLUE, RED, YELLOW, player


def arm(rgb, dark=0.0, n=20):
    return {"arm": {"rgb": rgb, "dark": dark, "n": n}, "team": "own"}


class RuleTest(unittest.TestCase):
    def test_sleeves(self):
        self.assertEqual(who.sleeves(arm([12, 14, 16], dark=0.9)), "black")
        self.assertEqual(who.sleeves(arm([170, 130, 100])), "bare")
        self.assertEqual(who.sleeves(arm([180, 30, 30])), "shirt")
        self.assertEqual(who.sleeves(arm([120, 125, 130])), "seen")
        self.assertIsNone(who.sleeves(arm([40, 50, 30], dark=0.2)))
        self.assertIsNone(who.sleeves(arm([170, 130, 100], n=3)))

    def test_unclear_sleeves_come_from_other_scenes_then_from_the_team(self):
        bare, unclear = arm([170, 130, 100]), arm([40, 50, 30], n=2)
        found = who.all_sleeves({"a": bare, "b": unclear, "c": unclear}, {"a": [], "b": [], "c": [arm([12, 14, 16], dark=0.9)]})
        self.assertEqual(found, {"a": ("bare", True), "b": ("bare", False), "c": ("black", False)})

    def test_an_unread_number_stays_empty(self):
        self.assertIsNone(who.read_number(player(), []))
        self.assertIsNone(who.read_number(player(numbers={"7": 3, "0": 50}), []))
        self.assertIsNone(who.read_number(player(numbers={"7": 9, "17": 6}), []))
        self.assertEqual(who.read_number(player(numbers={"7": 5}), [player(numbers={"7": 4})]), 7)
        self.assertEqual(who.read_number(player(), [player(number=9)]), 9)

    def test_the_folder_name_holds_a_number_only_when_it_is_unique(self):
        new = {"own-7": player(), "own-1001": player(), "own-1002": player(), "own-1003": player()}
        numbers = {"own-7": 7, "own-1001": 7, "own-1002": 5, "own-1003": None}
        self.assertEqual([who.picture_name(p, new, numbers) for p in new], ["own-7", "own-1001", "own-5", "own-1003"])


class StepTest(unittest.TestCase):
    """Two scenes of one match in an empty folder: "first" went through the step, "second" is new."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder.name)
        self.pictures = Path("drawn")
        self.fill(self.pictures)
        self.config = self.scene("second", {"a": player(RED), "b": player(BLUE, BLOND), "c": player(YELLOW, number=8)})
        first = self.scene("first", {"x": player(RED), "y": player(BLUE, BLOND)})
        (first.out / "who.json").write_text(json.dumps({"match": "home-1", "players": {"x": {"known": []}, "y": {"known": []}}}))
        self.fill(first.photos / "x")
        self.crop = best_views.Crop(np.zeros((20, 10, 3), np.uint8), 3, 0.9, 200, 40.0)

    @staticmethod
    def fill(folder):
        folder.mkdir(parents=True)
        for name in who.PICTURES:
            (folder / name).write_text("picture")

    @staticmethod
    def scene(name, traits):
        inputs = {key: Path(key) for key in scene_file.INPUTS}
        config = scene_file.SceneFile(Path(f"{name}.json"), **inputs, match="home-1")
        config.out.mkdir(parents=True)
        (config.out / "traits.json").write_text(json.dumps(traits))
        config.teams.write_text(json.dumps({"own": {"shirt": "red", "extra": ""}}))
        return config

    @staticmethod
    def rewrite(scene, name, **changes):
        path = scene_file.OUTPUT / scene / "traits.json"
        content = json.loads(path.read_text())
        content[name] |= changes
        path.write_text(json.dumps(content))

    def run_step(self, view="back"):
        output = io.StringIO()
        with (mock.patch.object(scene_file, "load", return_value=self.config), mock.patch.object(best_views, "best", return_value={view: self.crop}),
              contextlib.redirect_stdout(output)):
            who.main(["second.json"])
        content = json.loads((self.config.out / "who.json").read_text())
        self.assertEqual(content["match"], "home-1")
        return content["players"], output.getvalue()

    def test_known_players_take_their_pictures_over_and_new_ones_are_laid_out(self):
        found, output = self.run_step()
        self.assertEqual({p: (e["known"], e["pictures"]) for p, e in found.items()},
                         {"a": (["first/x"], "taken over"), "b": (["first/y"], "missing"), "c": ([], "missing")})
        self.assertTrue(who.has_pictures(self.config.photos / "a"))
        index = json.loads((self.config.out / "new/index.json").read_text())
        self.assertEqual({name: entry["player"] for name, entry in index.items()}, {"b": "b", "own-8": "c"})
        self.assertEqual(index["own-8"]["number"], 8)
        self.assertIn(index["own-8"]["kit"], json.loads((self.config.out / "new/teams.json").read_text()))
        self.assertIn("photo_ai.py run", output)       # printed for a person, nothing is ordered

    def test_ordered_pictures_are_linked_and_existing_links_stay(self):
        self.config.photos.mkdir()
        (self.config.photos / "a").symlink_to(self.pictures.resolve())
        self.run_step()
        self.fill(self.config.out / "new/ai/own-8")
        self.rewrite("second", "c", number=9)                      # the number was read differently since
        found, _ = self.run_step()
        self.assertEqual((found["a"]["pictures"], found["c"]["pictures"]), ("present, of somebody else", "new"))
        self.assertEqual((self.config.photos / "a").resolve(), self.pictures.resolve())

    def test_a_confirmed_pair_comes_before_the_comparison(self):
        who.PEOPLE.mkdir()
        (who.PEOPLE / "home-1.json").write_text(json.dumps([["first/x", "second/c"]]))
        found, _ = self.run_step()
        self.assertEqual((found["c"]["known"], found["c"]["pictures"]), (["first/x"], "taken over"))
        self.assertEqual(found["a"]["known"], [])                  # looks like x, but x is somebody else now

    def test_what_a_person_said_comes_before_an_earlier_run(self):
        match = who.Match(found={"second": {"a": {"known": ["first/x"]}}}, confirmed=[["first/y", "second/a"]])
        self.assertEqual(match.links(), [("first/y", "second/a"), ("second/a", "first/x")])

    def test_a_folder_put_there_by_hand_is_not_touched(self):
        (self.config.photos / "a").mkdir(parents=True)
        (self.config.photos / "a/front.png").write_text("mine")
        found, _ = self.run_step()
        self.assertEqual(found["a"]["pictures"], "incomplete")
        self.assertEqual((self.config.photos / "a/front.png").read_text(), "mine")

    def test_a_kit_nobody_described_is_named_and_not_ordered(self):
        self.rewrite("second", "c", keeper=True)
        _, output = self.run_step()
        self.assertIn("c (own-gk)", output)
        self.assertEqual(list(json.loads((self.config.out / "new/index.json").read_text())), ["b"])
        self.config.teams.write_text(json.dumps({"own": {"shirt": "red"}, "own-gk": {"shirt": "blue"}}))
        self.run_step()
        kit = json.loads((self.config.out / "new/index.json").read_text())["own-8"]["kit"]
        self.assertEqual(json.loads((self.config.out / "new/teams.json").read_text())[kit]["shirt"], "blue")

    def test_side_views_are_ordered_when_there_is_nothing_else(self):
        self.assertNotIn("left", self.run_step()[1])
        self.assertIn("--views back,front,left,right --players b own-8", self.run_step(view="left")[1])

    def test_the_folder_of_somebody_who_had_the_number_before_is_left_alone(self):
        self.fill(self.config.out / "new/ai/own-8")
        self.run_step()
        self.assertEqual(who.laid_out(self.config.out / "new")["c"], "c")

    def test_scenes_of_another_match_are_not_asked(self):
        path = scene_file.OUTPUT / "first/who.json"
        path.write_text(path.read_text().replace("home-1", "home-2"))
        found, _ = self.run_step()
        self.assertEqual([e["known"] for e in found.values()], [[], [], []])


if __name__ == "__main__":
    unittest.main()
