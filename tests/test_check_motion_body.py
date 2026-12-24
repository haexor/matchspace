"""check_motion: the rule "Body part in body part" (026 T010)."""
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
from tests.test_self_collision import LISTING, apart, crossing
import check_motion
from synth_poses import I


class ErrorTest(unittest.TestCase):
    def test_a_missing_scene_is_not_blamed_on_the_presets_listing(self):
        with tempfile.TemporaryDirectory() as tmp:
            done = subprocess.run([sys.executable, check_motion.__file__, f"{tmp}/none"], capture_output=True, text=True)
        self.assertEqual(done.returncode, 1)
        self.assertIn("could not read the scene", done.stderr)


class BodyRuleTest(unittest.TestCase):
    def test_crossing_thighs_count_and_the_pair_is_named(self):
        joints = np.stack([crossing(6, [2, 3]), apart(6)], axis=1)
        found, value, pairs, skipped, measured = check_motion.body_rule({"teams": {}}, [{"id": "own-1", "team": "own"}, {"id": "own-2", "team": "own"}],
                                                              joints, np.ones((6, 2), bool), LISTING)
        self.assertEqual(found[:, 0].tolist(), [False, False, True, True, False, False])
        self.assertFalse(found[:, 1].any())
        self.assertGreater(value[2, 0], 3.0)                                       # cm
        self.assertIn("thigh", pairs[2, 0])
        self.assertEqual(skipped, [])

    def test_touching_thighs_do_not_count(self):
        p = apart(3)
        for joint in ("Hip", "Knee", "Ankle", "Heel", "Toe"):
            p[:, I["l" + joint], 0] = 0.0225
        found, *_ = check_motion.body_rule({"teams": {}}, [{"id": "own-1", "team": "own"}], p[:, None], np.ones((3, 1), bool), LISTING)
        self.assertFalse(found.any())

    def test_without_a_listing_the_rule_is_left_out(self):
        self.assertIsNone(check_motion.body_rule({}, [], np.zeros((1, 0, 20, 3)), np.zeros((1, 0), bool), None))

    def test_the_arm_rule_is_gone(self):
        self.assertNotIn("Arm in trunk", check_motion.RULES)
        self.assertIn("Body part in body part", check_motion.RULES)


if __name__ == "__main__":
    unittest.main()
