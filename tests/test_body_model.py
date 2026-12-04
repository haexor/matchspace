import json
import unittest
from itertools import combinations
from pathlib import Path

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import body_model as bm
from synth_poses import NAMES

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "body-model.json").read_text())
MODEL = FIXTURE["model"]


def joints_of(case):
    p = np.zeros((len(NAMES), 3))
    for name, xyz in case["joints"].items():
        p[NAMES.index(name)] = xyz
    return p


class PlaceTest(unittest.TestCase):
    def test_scale_comes_from_the_leg(self):
        for case in FIXTURE["cases"]:
            self.assertAlmostEqual(bm.scale(MODEL, joints_of(case)[None]), case["k"], places=9)
        tall = joints_of(FIXTURE["cases"][0]) * 1.1
        self.assertAlmostEqual(bm.scale(MODEL, tall[None]), 1.1, places=9)

    def test_parts_sit_as_the_contract_places_them(self):
        for case in FIXTURE["cases"]:
            placed = bm.place(MODEL, joints_of(case)[None], case["k"])
            for name, want in case["parts"].items():
                i = placed.names.index(name)
                np.testing.assert_allclose(placed.start[0, i], want["ends"][0], atol=1e-9, err_msg=f"{case['name']} {name}")
                np.testing.assert_allclose(placed.end[0, i], want["ends"][1], atol=1e-9, err_msg=f"{case['name']} {name}")
                np.testing.assert_allclose(placed.radius[i], want["radii"], atol=1e-12)

    def test_radii_grow_with_the_player(self):
        joints = joints_of(FIXTURE["cases"][0])[None] * 1.2
        placed = bm.place(MODEL, joints, bm.scale(MODEL, joints))
        np.testing.assert_allclose(placed.radius[placed.names.index("thigh.l")], [0.072, 0.072], atol=1e-12)

    def test_frames_are_placed_independently(self):
        a, b = joints_of(FIXTURE["cases"][0]), joints_of(FIXTURE["cases"][1])
        placed = bm.place(MODEL, np.stack([a, b]), 1.0)
        one = bm.place(MODEL, b[None], 1.0)
        np.testing.assert_allclose(placed.start[1], one.start[0])
        np.testing.assert_allclose(placed.end[1], one.end[0])


class DepthTest(unittest.TestCase):
    def test_depths_equal_the_fixture(self):
        for case in FIXTURE["cases"]:
            placed = bm.place(MODEL, joints_of(case)[None], case["k"])
            pairs = [(placed.names.index(a), placed.names.index(b)) for a, b, _ in case["depths"]]
            got = bm.depths(placed, pairs)[0]
            for (a, b, want), value in zip(case["depths"], got):
                self.assertAlmostEqual(value, want, places=6, msg=f"{case['name']} {a}/{b}")

    def test_a_sphere_against_a_sphere_is_the_centre_distance(self):
        model = {"version": 1, "legLength": 0.8, "touch": [], "fit": {}, "parts": [
            {"name": "head", "kind": "sphere", "centre": [0, 0, 0], "radius": [0.1, 0.1]},
            {"name": "other", "kind": "sphere", "centre": [0.15, 0, 0], "radius": [0.1, 0.1]}]}
        placed = bm.place(model, joints_of(FIXTURE["cases"][0])[None], 1.0)
        self.assertAlmostEqual(bm.depths(placed, [(0, 1)])[0, 0], 0.05, places=9)


class ContactTableTest(unittest.TestCase):
    def test_only_parts_meeting_at_a_joint_may_touch(self):
        expected = {frozenset(p) for p in bm.TOUCH}
        self.assertEqual({frozenset(p) for p in MODEL["touch"]}, expected)
        names = [p["name"] for p in MODEL["parts"]]
        checked = {frozenset((names[i], names[j])) for i, j in bm.forbidden(MODEL)}
        every = {frozenset(p) for p in combinations(names, 2)}
        self.assertEqual(checked | expected, every)
        self.assertFalse(checked & expected)
        self.assertIn(frozenset(("thigh.l", "thigh.r")), checked)
        self.assertIn(frozenset(("thigh.l", "shin.r")), checked)


class ListingTest(unittest.TestCase):
    LISTING = {"default": "youth-14-male", "built": {
        "youth-14-male": {"file": "a.glb", "bodyModel": MODEL}, "adult-male": {"file": "b.glb", "bodyModel": MODEL},
        "youth-14-male-broad": {"file": "c.glb"}}}

    def test_the_preset_is_chosen_as_the_viewer_chooses_it(self):
        meta = {"teams": {"own": {}, "opponent": {"figure": "adult-male"}}}
        self.assertEqual(bm.preset_of(meta, {"team": "own"}, self.LISTING), "youth-14-male")
        self.assertEqual(bm.preset_of(meta, {"team": "own", "figure": "youth-14-male-broad"}, self.LISTING), "youth-14-male-broad")
        self.assertEqual(bm.preset_of(meta, {"team": "own", "figure": "not-built"}, self.LISTING), "youth-14-male")
        self.assertEqual(bm.preset_of(meta, {"team": "opponent"}, self.LISTING), "adult-male")
        self.assertEqual(bm.preset_of(meta, {"team": "referee"}, self.LISTING), "adult-male")

    def test_a_preset_built_before_the_body_model_has_none(self):
        self.assertEqual(bm.load(self.LISTING, "youth-14-male"), MODEL)
        self.assertIsNone(bm.load(self.LISTING, "youth-14-male-broad"))
        self.assertIsNone(bm.load(self.LISTING, "missing"))


if __name__ == "__main__":
    unittest.main()
