"""Tests of tools/range_residuals.py (feature 028, T004)."""
import unittest

import numpy as np

from tests.helpers import fixture  # also makes tools/ importable
import range_residuals  # noqa: E402

FIXTURE = fixture()


def pose(name):
    return np.array(next(p["joints"] for p in FIXTURE["poses"] if p["name"] == name), float)


class RangeResidualsTest(unittest.TestCase):
    def test_a_foot_turned_beyond_the_table_is_counted_with_its_knee_bend(self):
        turned = pose("knee bent 90, foot turned out 50")     # the table allows 45° at 90° of knee bend
        standing = pose("standing")
        result = range_residuals.residuals([np.stack([turned, standing, standing])])
        self.assertEqual(result["frames"], 3)
        entry = result["keys"]["ankle.footTurnOut.l"]
        self.assertEqual(entry["frames"], 1)
        self.assertAlmostEqual(entry["deepest"], 5.0, delta=0.2)
        self.assertAlmostEqual(entry["kneeMedian"], 90.0, delta=0.2)
        self.assertEqual(entry["kneeBelow30"], 0.0)

    def test_joints_without_a_knee_get_no_knee_bend(self):
        folded = pose("toes folded onto the shin")
        result = range_residuals.residuals([folded[None]])
        entry = result["keys"]["ankle.dorsiflexion.l"]
        self.assertEqual(entry["frames"], 1)
        self.assertIsNone(entry["kneeMedian"])

    def test_players_are_summed_and_empty_ones_skipped(self):
        standing = pose("standing")[None]
        result = range_residuals.residuals([standing, np.zeros((0, 20, 3)), standing])
        self.assertEqual(result, {"frames": 2, "keys": {}})

    def test_text_names_the_share_and_the_knee_bend(self):
        result = {"frames": 200, "keys": {"ankle.footTurnIn.l": {"frames": 2, "deepest": 12.3, "kneeMedian": 24.0, "kneeBelow30": 0.5}}}
        line = range_residuals.text("scene", result).splitlines()[1]
        self.assertIn("2 frames (1.00%)", line)
        self.assertIn("deepest 12°", line)
        self.assertIn("knee bend median 24°", line)


if __name__ == "__main__":
    unittest.main()
