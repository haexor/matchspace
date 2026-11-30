import json
import tempfile
import unittest
from pathlib import Path

from tests import helpers  # noqa: F401  (makes tools/ importable)
import template_preset as tp


class AgeTest(unittest.TestCase):
    def test_makehuman_points(self):
        for years, value in ((1, 0.0), (11, 0.1875), (25, 0.5), (90, 1.0)):
            self.assertAlmostEqual(tp.age_macro(years), value)

    def test_between_points_and_beyond(self):
        self.assertAlmostEqual(tp.age_macro(14), 0.1875 + 3 / 14 * 0.3125)
        self.assertEqual(tp.age_macro(0), 0.0)
        self.assertEqual(tp.age_macro(120), 1.0)


class MacroTest(unittest.TestCase):
    def test_youth_preset(self):
        m = tp.macros({"age": 14, "sex": "male", "muscle": 0.55})
        self.assertEqual(m["gender"], 1.0)
        self.assertAlmostEqual(m["age"], tp.age_macro(14))
        self.assertEqual((m["muscle"], m["weight"], m["proportions"]), (0.55, 0.5, 0.5))

    def test_rejects_unknown_sex_and_out_of_range_build(self):
        with self.assertRaises(ValueError):
            tp.macros({"age": 14, "sex": "x"})
        with self.assertRaises(ValueError):
            tp.macros({"age": 14, "sex": "female", "weight": 1.5})


class FileTest(unittest.TestCase):
    def test_the_committed_presets_are_valid(self):
        data = tp.load()
        self.assertIn(data["default"], data["presets"])
        self.assertLessEqual({"youth-14-male", "adult-male", "adult-female"}, set(data["presets"]))      # further age groups may follow

    def test_problems_are_reported(self):
        data = {"default": "missing", "presets": {"a": {"age": 14, "sex": "x"}}, "hair": {"short": "s.mhclo"}}
        problems = tp.check(data)
        self.assertTrue(any("default" in p for p in problems))
        self.assertTrue(any(p.startswith("a:") for p in problems))
        self.assertTrue(any("medium" in p for p in problems))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "p.json"
            path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                tp.load(path)


class BudgetTest(unittest.TestCase):
    def test_budget(self):
        self.assertTrue(tp.within_budget([10_000_000, 5_000_000], 15))
        self.assertFalse(tp.within_budget([10_000_000, 5_000_001], 15))
        self.assertEqual(tp.output_name("youth-14-male"), "template-youth-14-male.glb")


if __name__ == "__main__":
    unittest.main()


class CheckRobustness(unittest.TestCase):
    def test_wrongly_typed_values_are_reported(self):
        good = tp.load()
        for patch in ({"presets": []}, {"default": ["x"]}, {"presets": {"a": "text"}, "default": "a"}):
            self.assertTrue(tp.check({**good, **patch}), patch)
        broken = {**good, "presets": {**good["presets"], "x": {"sex": "male", "age": None, "skin": "s"}}}
        self.assertTrue(any("x" in p for p in tp.check(broken)))

    def test_missing_sections_and_bad_names_are_reported(self):
        good = tp.load()
        self.assertTrue(tp.check({k: v for k, v in good.items() if k != "boots"}))
        renamed = {**good, "presets": {"Bad/Name": next(iter(good["presets"].values())), **good["presets"]}}
        self.assertTrue(any("a-z" in p for p in tp.check(renamed)))
