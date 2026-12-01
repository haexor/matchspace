import math
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import fidelity_scores as fs


def report(players, ball=None, pitch=None, tol_mean=None, tol_item=None):
    """A minimal report with one moment, its summary from the players, and given tolerances."""
    items = [fs.item_values(p) for p in players if p["status"] == "measured"]
    summary = fs.summarise(items)
    if ball is not None:
        summary["ballM"] = {"mean": ball, "median": ball, "n": 1}
    if pitch is not None:
        summary["pitch"] = pitch
    return {"summary": summary, "moments": [{"frame": 12, "players": players}],
            "tolerances": {"mean": tol_mean or {}, "item": tol_item or {}}}


def player(pid, pos, iou, shirt):
    return {"id": pid, "status": "measured", "positionM": pos, "acrossM": -pos / 2, "alongM": pos, "iou": iou, "deltaE": {"shirt": shirt, "skin": None}}


class NoiseTest(unittest.TestCase):
    def test_floor_item_and_mean_tolerance_from_the_twin_values(self):
        twins = [{"positionM": v, "iou": 1 - v} for v in np.linspace(0.0, 0.2, 21)]
        floor, tol = fs.noise(twins)
        self.assertAlmostEqual(floor["positionM"], 0.1)
        self.assertAlmostEqual(tol["item"]["positionM"], 0.18)
        a = np.linspace(0.0, 0.2, 21)
        self.assertAlmostEqual(tol["mean"]["positionM"], round(2 * a.std() / math.sqrt(21), 4))
        self.assertAlmostEqual(floor["iou"], 0.9)


class SummaryScoreTest(unittest.TestCase):
    def test_summary_uses_absolute_splits_and_all_regions(self):
        items = [fs.item_values(player("a", 0.2, 0.6, 8.0)), fs.item_values(player("b", 0.4, 0.8, 4.0))]
        s = fs.summarise(items)
        self.assertAlmostEqual(s["positionM"]["mean"], 0.3)
        self.assertAlmostEqual(s["acrossM"]["mean"], 0.15)
        self.assertEqual(s["deltaE.shirt"]["n"], 2)
        self.assertAlmostEqual(s["deltaE.all"]["mean"], 6.0)
        self.assertNotIn("deltaE.skin", s)

    def test_score(self):
        floor = {"positionM": 0.1, "iou": 0.8, "deltaE.all": 2.0}
        perfect = {"positionM": {"mean": 0.05}, "iou": {"mean": 0.9}, "deltaE.all": {"mean": 1.0}}
        self.assertEqual(fs.score(perfect, floor), 100.0)
        half = {"positionM": {"mean": 0.2}, "iou": {"mean": 0.4}, "deltaE.all": {"mean": 4.0}}
        self.assertEqual(fs.score(half, floor), 50.0)
        self.assertIsNone(fs.score({}, floor))


class CompareTest(unittest.TestCase):
    def test_identical_reports_show_no_change(self):
        r = report([player("a", 0.2, 0.6, 8.0)], tol_mean={"positionM": 0.01})
        c = fs.compare_reports(r, r, "previous", "history/x.json")
        self.assertTrue(all(v == 0 for v in c["change"].values()))
        self.assertEqual(c["worse"], [])
        self.assertIsNone(c["largestDrop"])

    def test_worse_beyond_tolerance_and_the_largest_drop(self):
        old = report([player("a", 0.2, 0.6, 8.0), player("b", 0.2, 0.6, 8.0)])
        new = report([player("a", 1.2, 0.3, 8.0), player("b", 0.25, 0.6, 8.0)],
                     tol_mean={"positionM": 0.05, "iou": 0.05, "deltaE.shirt": 1.0}, tol_item={"positionM": 0.1, "iou": 0.1})
        c = fs.compare_reports(new, old, "baseline", "baseline.json")
        measures = {w["measure"] for w in c["worse"]}
        self.assertIn("positionM", measures)
        self.assertIn("iou", measures)
        self.assertNotIn("deltaE.shirt", measures)
        self.assertEqual(c["largestDrop"]["id"], "a")
        self.assertEqual(c["largestDrop"]["frame"], 12)
        self.assertIn(c["largestDrop"]["measure"], ("positionM", "alongM", "iou"))

    def test_better_is_not_worse(self):
        old = report([player("a", 1.0, 0.3, 8.0)])
        new = report([player("a", 0.2, 0.7, 4.0)], tol_mean={"positionM": 0.01, "iou": 0.01, "deltaE.shirt": 0.1})
        c = fs.compare_reports(new, old, "previous", "x")
        self.assertEqual(c["worse"], [])
        self.assertIsNone(c["largestDrop"])

    def test_strip_run(self):
        self.assertEqual(fs.strip_run({"a": 1, "run": 2, "comparison": 3}), {"a": 1})


if __name__ == "__main__":
    unittest.main()
