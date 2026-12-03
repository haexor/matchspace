"""tools/viewer_shot.py: the report of the shorts under the shirt (window.__figureCheck shortsInShirt)."""
import unittest

from tests import helpers  # noqa: F401  (makes tools/ importable)
from tests.test_viewer_shot import _figure, _result
import viewer_shot as vs


def _layered(id_, share, violations=0, worst=None):
    f = _figure(id_, 0.0)
    f["shortsInShirt"] = {"covered": 8947, "throughAtRest": 0, "frames": 250, "violations": violations, "share": share, "worst": worst,
                          "byGarment": {}, "mostVertices": 0, "unmeasured": 0}
    return f


class ShortsReportTest(unittest.TestCase):
    def test_nothing_without_figures_wearing_both(self):
        self.assertEqual(vs.shorts_lines(_result(_figure("a", 0.0))), [])
        self.assertEqual(vs.penetration_lines(_result(_figure("a", 0.0)))[-1], "verdict: PASS (0 of 1 figures at or above 1%)")

    def test_exit_status_includes_the_shorts_verdict(self):
        result = _result(_figure("a", 0.0))
        result["shortsVerdict"] = "fail"
        self.assertEqual(vs.penetration_exit(result), 1)
        result["shortsVerdict"] = "incomplete"
        self.assertEqual(vs.penetration_exit(result), 3)
        result["shortsVerdict"] = "pass"
        self.assertEqual(vs.penetration_exit(result), 0)

    def test_lists_figures_with_violations_worst_first_and_ends_with_its_verdict(self):
        worst = {"depth": 0.0051, "frame": 114, "garment": "Garment_shirt", "vertex": 10584, "bone": "thigh_l"}
        result = _result(_layered("own-6", 0.016, 4), _layered("own-15", 0.052, 13, worst), _layered("own-5", 0.0))
        result["shortsVerdict"] = "fail"
        lines = vs.shorts_lines(result)
        self.assertTrue(lines[1].startswith("  FAIL own-15"))
        self.assertIn("13/250 frames   5.2%  covered 8947, through at rest 0", lines[1])
        self.assertIn("deepest 5.1 mm at frame 114 (vertex 10584, thigh_l)", lines[1])
        self.assertTrue(lines[2].startswith("  FAIL own-6"))
        self.assertEqual(len(lines), 4)                       # own-5 has none and is not listed
        self.assertEqual(lines[-1], "shorts verdict: FAIL (2 of 3 figures at or above 1%, 1 without any)")
        self.assertEqual(vs.penetration_lines(result)[-1], lines[-1])


if __name__ == "__main__":
    unittest.main()
