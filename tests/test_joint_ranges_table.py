"""Tests of the joint range table web/app/lib/scene/joint-ranges.json (feature 027, T005; data-model "Joint range table")."""
import unittest

from tests.helpers import fixture_angles  # also makes tools/ importable
import joint_angles  # noqa: E402
import joint_ranges  # noqa: E402


class TableTest(unittest.TestCase):
    def setUp(self):
        self.table = joint_ranges.load()

    def test_version_and_tolerance(self):
        self.assertIsInstance(self.table["version"], int)
        self.assertGreater(self.table["tolerance"], 0)

    def test_every_entry_has_a_known_source(self):
        for e in self.table["joints"]:
            with self.subTest(entry=e):
                self.assertIn(e["source"], self.table["sources"])
                self.assertIn(e["scope"], ("scene", "viewer"))
        for key, s in self.table["sources"].items():
            self.assertTrue(s.get("title") and s.get("year"), key)
            self.assertTrue(s.get("doi") or s.get("url") or s.get("authors"), key)

    def test_max_is_at_least_typical_and_typical_not_negative(self):
        for e in self.table["joints"]:
            with self.subTest(entry=e):
                self.assertGreaterEqual(e["typical"], 0)
                if e.get("by"):
                    self.assertIsNone(e["max"])
                    self.assertGreaterEqual(min(y for _, y in e["by"]["points"]), e["typical"])
                else:
                    self.assertGreaterEqual(e["max"], e["typical"])

    def test_a_direction_appears_once_per_joint(self):
        pairs = [(e["joint"], e["direction"]) for e in self.table["joints"]]
        self.assertEqual(len(pairs), len(set(pairs)))

    def test_by_points_rise_in_their_first_value(self):
        for e in self.table["joints"]:
            if e.get("by"):
                xs = [x for x, _ in e["by"]["points"]]
                self.assertEqual(xs, sorted(set(xs)), e)

    def test_every_scene_entry_has_an_angle(self):
        got = fixture_angles(0)
        for e in self.table["joints"]:
            if e["scope"] == "scene":
                for key in joint_ranges.keys(e):
                    self.assertIn(key, got)
                if e.get("by"):
                    self.assertIn(e["by"]["angle"] + ".l", got)
        self.assertTrue(callable(joint_angles.angles))


if __name__ == "__main__":
    unittest.main()
