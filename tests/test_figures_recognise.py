import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
from figures import recognise as rc

RED, BLUE, YELLOW = [50, 60, 40], [40, 10, -50], [80, 0, 70]
DARK_HAIR, BLOND = [15, 3, 4], [65, 5, 30]


def player(boot=RED, hair=DARK_HAIR, team="own", number=None, numbers=None, keeper=False, light=1.0):
    parts = {"boot": boot, "hair": hair, "face": [60, 15, 18], "arm": [20, 0, 0], "knee": [60, 14, 16], "sock": [50, 55, 40]}
    measured = {part: {"lab": [lab[0] * light, *lab[1:]], "spread": [2, 2, 2], "n": 20, "rgb": [170, 130, 100], "dark": 0.0} for part, lab in parts.items()}
    return {"team": team, "keeper": keeper, "number": number, "numbers": numbers or {}, **measured}


class NumberTest(unittest.TestCase):
    def test_safe_numbers_decide(self):
        self.assertEqual(rc.compare_numbers(player(number=7), player(number=7)), -1)
        self.assertEqual(rc.compare_numbers(player(number=7), player(number=9)), 1)

    def test_readings_decide_only_when_there_are_enough(self):
        self.assertEqual(rc.compare_numbers(player(numbers={"7": 5}), player(numbers={"7": 6})), -1)
        self.assertEqual(rc.compare_numbers(player(numbers={"7": 8}), player(numbers={"9": 8})), 1)
        self.assertEqual(rc.compare_numbers(player(numbers={"7": 0.5}), player(numbers={"9": 8})), 0)
        self.assertEqual(rc.compare_numbers(player(numbers={"0": 30}), player(numbers={"9": 8})), 0)      # nothing readable is no number

    def test_readings_that_contradict_each_other_settle_nothing(self):
        torn = {"0": 0.9, "7": 1.1, "9": 1.0, "4": 0.4}
        self.assertEqual(rc.compare_numbers(player(numbers=torn), player(numbers=torn)), 0)

    def test_a_half_hidden_number_rules_nobody_out(self):
        self.assertEqual(rc.compare_numbers(player(numbers={"15": 8}), player(numbers={"5": 8})), 0)


class LooksTest(unittest.TestCase):
    def test_washed_out_boots_stay_similar_and_another_hue_does_not(self):
        washed, _ = rc.looks_distance(player(boot=RED), player(boot=[60, 30, 20]), 0)
        other, _ = rc.looks_distance(player(boot=RED), player(boot=BLUE), 0)
        self.assertGreater(other, 2 * washed)

    def test_little_measured_means_unknown(self):
        a, b = player(), player()
        for part in ("boot", "hair", "arm", "knee"):
            a[part]["n"] = 2
        self.assertEqual(rc.looks_distance(a, b, 0)[0], rc.UNKNOWN)

    def test_the_light_between_two_scenes_is_measured(self):
        new = {"a": player(RED), "b": player(BLUE, BLOND), "c": player(YELLOW)}
        known = {"x": player(RED, light=1.2), "y": player(BLUE, BLOND, light=1.2), "z": player(YELLOW, light=1.2)}
        self.assertAlmostEqual(rc.light_between(new, known), 0.2, places=2)


class RecogniseTest(unittest.TestCase):
    def match(self, new, known):
        scenes = {"first": known}
        return rc.recognise(new, scenes, rc.group(scenes, []))

    def test_clearly_different_players_are_found_again(self):
        found = self.match({"a": player(RED), "b": player(BLUE, BLOND)}, {"x": player(BLUE, BLOND), "y": player(RED)})
        self.assertEqual({p: (m.best, m.sure) for p, m in found.items()}, {"a": ("first/y", True), "b": ("first/x", True)})

    def test_two_who_look_alike_stay_unsure(self):
        found = self.match({"a": player(RED)}, {"x": player(RED), "y": player([51, 60, 40])})
        self.assertFalse(found["a"].sure)
        self.assertIsNotNone(found["a"].best)

    def test_the_same_number_settles_two_who_look_alike(self):
        found = self.match({"a": player(number=7)}, {"x": player(number=9), "y": player(number=7)})
        self.assertEqual((found["a"].best, found["a"].sure, found["a"].same_number), ("first/y", True, True))

    def test_somebody_new_gets_no_partner(self):
        found = self.match({"a": player(BLUE, BLOND, number=4)}, {"x": player(RED, number=7)})
        self.assertEqual((found["a"].best, found["a"].sure), (None, False))

    def test_teams_and_goalkeepers_are_not_mixed(self):
        found = self.match({"a": player(), "k": player(keeper=True)}, {"x": player(team="opponent"), "y": player(keeper=True, team="opponent")})
        self.assertIsNone(found["a"].best)
        self.assertEqual(found["k"].best, "first/y")

    def test_the_only_referee_is_the_same_one(self):
        found = self.match({"r": player(RED, team="referee")}, {"r2": player(BLUE, BLOND, team="referee")})
        self.assertTrue(found["r"].sure)

    def test_without_known_people_everybody_is_new(self):
        found = rc.settle(["a"], [], np.zeros((1, 0)), {})
        self.assertEqual(found, {"a": rc.Match()})


class GroupTest(unittest.TestCase):
    def test_links_join_scenes_but_never_two_players_of_one(self):
        scenes = {"first": {"a": {}, "b": {}}, "second": {"c": {}}, "third": {"d": {}}}
        links = [("second/c", "first/a"), ("third/d", "second/c"), ("second/c", "first/b"), ("first/a", "gone/x")]
        self.assertEqual(rc.group(scenes, links), [["first/a", "second/c", "third/d"], ["first/b"]])


if __name__ == "__main__":
    unittest.main()
