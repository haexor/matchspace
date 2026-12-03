import json
import tempfile
import unittest
from pathlib import Path

from live.eval import reference

GOOD = {"pitch": {"length": 105, "width": 68}, "points": [
    {"id": "corner", "kind": "marking", "position": [-52.5, -34, 0]},
    {"id": "a", "kind": "person", "position": [41.5, 0, 0], "from": 10, "to": 20},
    {"id": "b", "kind": "ball", "position": [0, 0, 0.11], "from": 12, "to": 15}]}


class ParseTest(unittest.TestCase):
    def test_parses_points_by_kind(self):
        ref = reference.parse(GOOD)
        self.assertEqual((ref.length, ref.width), (105.0, 68.0))
        self.assertEqual([p.id for p in ref.of_kind("person")], ["a"])
        self.assertEqual(ref.of_kind("marking")[0].position, (-52.5, -34.0, 0.0))

    def test_at_returns_active_points_only(self):
        ref = reference.parse(GOOD)
        self.assertEqual([p.id for p in ref.at("person", 15)], ["a"])
        self.assertEqual(ref.at("person", 25), [])
        self.assertEqual([p.id for p in ref.at("ball", 12)], ["b"])
        self.assertEqual(len(ref.at("marking", 999)), 1)

    def test_defaults_to_a_standard_pitch(self):
        ref = reference.parse({"points": []})
        self.assertEqual((ref.length, ref.width), (105.0, 68.0))

    def bad(self, **change):
        raw = json.loads(json.dumps(GOOD))
        raw["points"][1].update(change)
        with self.assertRaises(reference.ReferenceError):
            reference.parse(raw)

    def test_rejects_bad_points(self):
        self.bad(kind="goalkeeper")
        self.bad(position=[1, 2])
        self.bad(position=[1, 2, float("nan")])
        self.bad(position=[200, 0, 0])
        self.bad(position=[1, 2, "x"])
        self.bad(**{"from": 30})                                 # to before from
        self.bad(id="")
        self.bad(id="corner")                                    # duplicate
        raw = json.loads(json.dumps(GOOD))
        del raw["points"][1]["from"]
        with self.assertRaises(reference.ReferenceError):
            reference.parse(raw)

    def test_rejects_non_objects(self):
        for raw in ([], "x", {"points": [5]}, {"pitch": {"length": -1}}, {"pitch": {"length": True}}):
            with self.assertRaises(reference.ReferenceError):
                reference.parse(raw)


class LoadTest(unittest.TestCase):
    def test_load_and_broken_json(self):
        with tempfile.TemporaryDirectory() as d:
            good, bad = Path(d) / "r.json", Path(d) / "bad.json"
            good.write_text(json.dumps(GOOD))
            bad.write_text("{not json")
            self.assertEqual(len(reference.load(good).points), 3)
            with self.assertRaises(reference.ReferenceError):
                reference.load(bad)
            with self.assertRaises(FileNotFoundError):
                reference.load(Path(d) / "none.json")


if __name__ == "__main__":
    unittest.main()
