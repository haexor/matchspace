"""visible_faults: legs crossed, arm in shirt and gliding feet (feature 027 T025b)."""
import json
import re
import unittest
from pathlib import Path

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
from tests.helpers import standing
from tests.test_gait_measure import FPS, jog
import body_model
import visible_faults as vf
from synth_poses import I

MODEL = json.loads((Path(__file__).parent / "fixtures" / "body-model.json").read_text())["model"]
LISTING = {"default": "youth-14-male", "built": {"youth-14-male": {"file": "a.glb", "bodyModel": MODEL}}}
GARMENTS = Path(__file__).resolve().parent.parent / "tools" / "template_garments.py"


def forearm_on_belly(frames=3):
    """Standing; the right forearm lies across the belly, touching the bare waist of the fixture's model (so the 026 rule passes it)."""
    p = standing(frames)
    p[:, I["rElbow"]] = (-0.2, 0.0, 1.1)
    p[:, I["rWrist"]] = (0.0, -0.07, 1.08)
    return p


class LegsCrossedTest(unittest.TestCase):
    def test_crossed_ankles_count_only_when_moving(self):
        p = standing(3)
        p[1:, I["lAnkle"], 0] = -0.2          # the left ankle 11 cm right of the right one
        moving = np.array([True, True, False])
        found, cm = vf.legs_crossed(p, moving)
        self.assertEqual(found.tolist(), [False, True, False])
        self.assertAlmostEqual(cm[1], 11.0, places=6)
        self.assertEqual(cm[0], 0.0)

    def test_a_narrow_step_is_not_crossed(self):
        p = standing(1)
        p[:, I["lAnkle"], 0] = -0.13          # 4 cm across: below CROSS
        found, _ = vf.legs_crossed(p, np.array([True]))
        self.assertFalse(found[0])


class ArmInShirtTest(unittest.TestCase):
    def test_cover_matches_the_garments(self):
        text = GARMENTS.read_text()
        pad = {k: float(v) for k, v in re.findall(r'"(\w+)": ([0-9.]+)', re.search(r"^PAD = \{(.*)\}", text, re.M).group(1))}
        thick = {k: float(v) for k, v in re.findall(r'"(\w+)": ([0-9.]+)', re.search(r"^THICKNESS = \{(.*)\}", text, re.M).group(1))}
        self.assertAlmostEqual(vf.SHIRT, pad["shirt"] + thick["shirt"])
        self.assertAlmostEqual(vf.SHORTS, pad["shorts"] + thick["shorts"])

    def test_depth_is_the_bare_depth_plus_the_garment(self):
        p = forearm_on_belly(1)
        depth = vf.arm_depths(MODEL, p, 1.0)
        placed = body_model.place(MODEL, p, 1.0)
        a, b = placed.names.index("foreArm.r"), placed.names.index("trunk.waist")
        bare = body_model.depths(placed, [(a, b)])[0, 0]
        self.assertAlmostEqual(depth["foreArm.r/trunk.waist"][0], bare + vf.SHIRT, places=9)

    def test_forearm_on_belly_is_inside_the_shirt_and_hanging_arms_are_not(self):
        meta = {"teams": {"own": {}}}
        players = [{"id": "own-5", "team": "own"}]
        joints = np.concatenate([standing(2), forearm_on_belly(2)])[:, None]
        present = np.ones((4, 1), bool)
        found, cm, label = vf.arm_in_shirt(meta, players, joints, present, LISTING)
        self.assertEqual(found[:, 0].tolist(), [False, False, True, True])
        self.assertTrue(label[2, 0].startswith("foreArm.r/") or label[2, 0].startswith("hand.r/"))
        self.assertGreater(cm[2, 0], 1.0)

    def test_the_dressed_model_measures_the_shirt_as_the_rule_does(self):
        p = standing(1)
        p[:, I["rElbow"]], p[:, I["rWrist"]] = (-0.2, 0.0, 1.1), (0.0, -0.07, 1.08)
        dressed = body_model.dressed(MODEL, vf.COVER, vf.ARM_PARTS)
        bare, worn = (body_model.place(m, p, 1.0) for m in (MODEL, dressed))
        names = bare.names
        pairs = body_model.forbidden(MODEL)
        rule = vf.arm_depths(MODEL, p, 1.0)
        for (a, b), x, y in zip(pairs, body_model.depths(bare, pairs)[0], body_model.depths(worn, pairs)[0]):
            key = f"{names[a]}/{names[b]}" if names[a] in vf.ARM_PARTS else f"{names[b]}/{names[a]}"
            if key in rule:
                self.assertAlmostEqual(y, rule[key][0], places=9)
            elif np.isfinite(x):
                self.assertAlmostEqual(y, x, places=9, msg=key)   # upper arms, legs, head: bare as before
        self.assertNotIn("cover", MODEL)

    def test_players_without_a_body_model_stay_unchecked(self):
        found, cm, _ = vf.arm_in_shirt({"teams": {}}, [{"id": "a", "team": "own"}], forearm_on_belly(2)[:, None], np.ones((2, 1), bool),
                                       {"default": "x", "built": {"x": {"file": "a.glb"}}})
        self.assertFalse(found.any())
        self.assertTrue(np.isnan(cm).all())


class GlidingTest(unittest.TestCase):
    def test_a_few_frames_in_a_band_are_not_judged(self):
        grounded, pos = jog(speed=3.2)
        found, _, label = vf.gliding(grounded[:, None], pos[:, None], np.ones((len(pos), 1), bool), FPS, I)
        self.assertFalse(any(x.startswith("walk") for x in label[:, 0]))      # the pace ramps up through "walk" in the first frames

    def scene(self, slide):
        grounded, pos = jog(speed=3.2, slide=slide)
        return grounded[:, None], pos[:, None], np.ones((len(pos), 1), bool)

    def test_feet_that_stand_do_not_glide(self):
        found, _, _ = vf.gliding(*self.scene(0.0), FPS, I)
        self.assertFalse(found.any())

    def test_sliding_feet_glide_in_their_band(self):
        found, gap, label = vf.gliding(*self.scene(1.0), FPS, I)
        self.assertGreater(found.mean(), 0.5)
        self.assertGreater(gap.max(), 10.0)
        self.assertTrue(label[found][0].startswith("slip "))

    def test_short_tracks_are_still_checked_for_slip(self):
        grounded, pos = jog(seconds=1.5, speed=3.2, slide=1.0)
        found, _, label = vf.gliding(grounded[:, None], pos[:, None], np.ones((len(pos), 1), bool), FPS, I)
        self.assertTrue(found.any())
        self.assertTrue(any(x.startswith("slip ") for x in label[:, 0]))


class CoverageTest(unittest.TestCase):
    def test_unmeasured_garment_frames_are_excluded_and_empty_coverage_is_unavailable(self):
        present = np.ones((3, 1), bool)
        found = {"Arm in shirt": np.array([[False], [True], [False]])}
        values = {"Arm in shirt": np.array([[np.nan], [2.0], [np.nan]])}
        self.assertEqual(vf.counts({"present": present, "found": found, "values": values}), {"Arm in shirt": 1.0})
        values["Arm in shirt"][:] = np.nan
        self.assertEqual(vf.counts({"present": present, "found": found, "values": values}), {"Arm in shirt": None})


if __name__ == "__main__":
    unittest.main()
