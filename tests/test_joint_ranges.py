"""Tests of tools/joint_ranges.py (feature 027, T011: violations; T027 adds the projection)."""
import unittest

import numpy as np

from tests.helpers import fixture, standing  # also makes tools/ importable
import joint_angles  # noqa: E402
import joint_ranges  # noqa: E402


class ViolationsTest(unittest.TestCase):
    def setUp(self):
        self.table = joint_ranges.load()
        self.fixture = fixture()

    def test_fixture_poses_give_their_expected_violations(self):
        for pose in self.fixture["poses"]:
            with self.subTest(pose=pose["name"]):
                over = joint_ranges.excess(joint_angles.angles(np.array(pose["joints"])), self.table)
                bad = joint_ranges.violations(over, self.table)
                found = {k for k, v in bad.items() if v}
                self.assertEqual(found, {v["key"] for v in pose["violations"]})
                for v in pose["violations"]:
                    self.assertAlmostEqual(float(over[v["key"]]), v["excess"], delta=0.1)

    def test_within_the_tolerance_is_no_violation(self):
        pose = next(p for p in self.fixture["poses"] if p["name"] == "head turned 87")
        over = joint_ranges.excess(joint_angles.angles(np.array(pose["joints"])), self.table)
        self.assertAlmostEqual(float(over["neck.rotation"]), 2, delta=0.1)
        self.assertFalse(joint_ranges.violations(over, self.table)["neck.rotation"])

    def test_undefined_angles_are_skipped(self):
        over = joint_ranges.excess(joint_angles.angles(np.array(self.fixture["poses"][0]["joints"])), self.table)
        self.assertTrue(np.isnan(over["hip.internalRotation.l"]))
        self.assertFalse(joint_ranges.violations(over, self.table)["hip.internalRotation.l"])

    def test_by_limits_interpolate_and_hold_their_ends(self):
        entry = next(e for e in self.table["joints"] if e["direction"] == "footTurnOut")
        angles = {"knee.flexion.l": np.array([0.0, 45.0, 90.0, 150.0, np.nan])}
        got = joint_ranges.limit(entry, angles, "l")
        np.testing.assert_allclose(got[:4], [25, 35, 45, 45])
        self.assertTrue(np.isnan(got[4]))

    def test_viewer_entries_are_not_measured_on_the_scene(self):
        over = joint_ranges.excess(joint_angles.angles(np.array(self.fixture["poses"][0]["joints"])), self.table)
        self.assertNotIn("forearm.pronation.l", over)
        self.assertNotIn("elbow.extension.l", over)

    def test_a_standing_figure_in_another_orientation_is_inside(self):
        bad, largest, labels, _ = joint_ranges.rule(standing()[:, None], self.table)
        self.assertFalse(bad.any(), labels)

    def test_rule_names_the_worst_key(self):
        pose = next(p for p in self.fixture["poses"] if p["name"] == "toes folded onto the shin")
        j = np.array([[pose["joints"], self.fixture["poses"][0]["joints"]]], float)
        bad, largest, labels, over = joint_ranges.rule(j, self.table)
        self.assertEqual(bad.tolist(), [[True, False]])
        self.assertEqual(labels[0, 0], "ankle.dorsiflexion.l")
        self.assertAlmostEqual(float(largest[0, 0]), 30, delta=0.1)
        s = joint_ranges.summary(over, self.table)
        self.assertEqual(s["ankle.dorsiflexion.l"]["count"], 1)

    def test_listing_returns_multiple_worst_frames_for_one_player(self):
        over = {"neck.rotation": np.array([[10.0], [20.0], [30.0]])}
        lines = joint_ranges.listing(over, self.table, ["p1"], 0, 25, np.ones((3, 1), bool), count=3)
        self.assertEqual(lines[0].count("p1"), 3)
        self.assertIn("0.1s (30°)", lines[0])


if __name__ == "__main__":
    unittest.main()
