import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
from figures import colours

SKIN, HAIR, SHIRT, WHITE = (0.75, 0.52, 0.40), (0.30, 0.24, 0.20), (0.90, 0.15, 0.10), (0.9, 0.9, 0.9)


def look(team="own", keeper=False, n=20, **parts):
    return {"team": team, "keeper": keeper, "number": None, "numbers": {}, **{part: {"rgb": list(rgb), "n": n} for part, rgb in parts.items()}}


def body(shirt=SHIRT):
    """Points of a body 1.8 m high and their colours: hair on top and behind, face, shirt, white shorts, bare legs, shirt-coloured socks, boots."""
    random = np.random.default_rng(0)
    points = random.uniform((-0.2, 0, -0.1), (0.2, 1.8, 0.1), (20000, 3))
    down, z = (1.8 - points[:, 1]) / 1.8, points[:, 2]
    out = np.tile(np.array(SKIN), (len(points), 1))
    parts = {"hair": (down < 0.045) | ((down < 0.09) & (z < 0)), "shirt": (down > 0.13) & (down < 0.45), "shorts": (down > 0.45) & (down < 0.6),
             "socks": (down > 0.75) & (down < 0.94), "boots": down > 0.96}
    parts["face"] = (down > 0.08) & (down < 0.12) & (z > 0.05)
    parts["legs"] = (down > 0.62) & (down < 0.74)
    for part, colour in (("hair", HAIR), ("shirt", shirt), ("shorts", WHITE), ("socks", shirt), ("boots", SHIRT)):
        out[parts[part]] = colour
    return points, out, parts


class MeasureTest(unittest.TestCase):
    def test_a_team_shares_its_shirt_and_a_goalkeeper_has_their_own(self):
        looks = {"a": look(shirt=(100, 10, 10), hair=(40, 40, 40)), "b": look(shirt=(120, 10, 10)), "c": look(shirt=(110, 10, 10)),
                 "gk": look(keeper=True, shirt=(10, 10, 60)), "other": look("opponent", shirt=(0, 90, 0))}
        result = colours.measure(looks, {p: {} for p in ("a", "b", "gk")})["players"]
        self.assertEqual(result["a"], {"shirt": [148.5, 13.5, 13.5], "hair": 54.0})
        self.assertEqual((result["b"]["shirt"], result["b"]["hair"], result["gk"]["shirt"]), ([148.5, 13.5, 13.5], None, [13.5, 13.5, 81.0]))

    def test_the_light_on_skin_is_one_factor_and_needs_three_players(self):
        looks = {p: look(face=(70, 70, 70)) for p in "abc"}
        pictures = {p: {"face": np.array((105.0, 105, 105))} for p in "abc"}
        self.assertAlmostEqual(colours.measure(looks, pictures)["skin"], 0.9)
        self.assertEqual(colours.measure(looks, {"a": pictures["a"]})["skin"], 1)

    def test_few_readings_do_not_count(self):
        self.assertIsNone(colours.measure({"a": look(n=2, shirt=(100, 0, 0))}, {"a": {}})["players"]["a"]["shirt"])


class RecolourTest(unittest.TestCase):
    def paint(self, cloth=SHIRT, skin=1.0, white=1.0, shirt=None, hair=None):
        points, before, parts = body(cloth)
        after = colours.recolour(points, before, {"skin": skin, "white": white, "players": {"a": {"shirt": shirt, "hair": hair}}}, "a")
        return {part: np.median(after[mask], axis=0) for part, mask in parts.items()}

    def check(self, painted, **wanted):
        """Every part has its first colour, except the ones named."""
        for part, colour in {"face": SKIN, "legs": SKIN, "shorts": WHITE, "hair": HAIR, "shirt": SHIRT, "socks": SHIRT, "boots": SHIRT, **wanted}.items():
            np.testing.assert_allclose(painted[part], colour, atol=0.01, err_msg=part)

    def test_bare_legs_are_no_part_of_a_shirt_nearly_as_reddish_as_skin(self):
        orange = np.array([150, 60, 45]) / 255
        self.check(self.paint(cloth=(0.75, 0.40, 0.30), shirt=[150, 60, 45]), shirt=orange, socks=orange)

    def test_shirt_and_socks_get_the_colour_of_the_video(self):
        red = np.array([150, 30, 20]) / 255
        self.check(self.paint(shirt=[150, 30, 20]), shirt=red, socks=red)

    def test_a_white_shirt_keeps_its_colour(self):
        self.check(self.paint(WHITE, shirt=[150, 30, 20]), shirt=WHITE, socks=WHITE)

    def test_hair_gets_darker_but_never_brighter(self):
        self.check(self.paint(hair=40), hair=np.array(HAIR) * (40 / 255) / (np.array(HAIR) @ colours.LUMINANCE))
        self.check(self.paint(hair=250))

    def test_the_light_of_the_scene_falls_on_skin_and_white_cloth(self):
        self.check(self.paint(skin=0.8, white=0.7), face=np.array(SKIN) * 0.8, legs=np.array(SKIN) * 0.8, shorts=np.array(WHITE) * 0.7)

    def test_a_player_who_was_not_measured_stays(self):
        points, before, _ = body()
        np.testing.assert_array_equal(colours.recolour(points, before, {"skin": 0.5, "white": 0.5, "players": {}}, "a"), before)


if __name__ == "__main__":
    unittest.main()
