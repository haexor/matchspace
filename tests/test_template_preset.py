import contextlib
import io
import json
import shutil
import struct
import tempfile
import unittest
from pathlib import Path

from tests import helpers  # noqa: F401  (makes tools/ importable)
import template_build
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


TOOL_FILES = {name: f"# {name}\n".encode() for name in tp.FINGERPRINT_TOOLS}


class FingerprintTest(unittest.TestCase):
    def setUp(self):
        self.data = tp.load()

    def changed(self, edit, preset="youth-14-male", tools=TOOL_FILES):
        data = json.loads(json.dumps(self.data))
        edit(data)
        return tp.fingerprint(data, preset, tools) != tp.fingerprint(self.data, preset, TOOL_FILES)

    def test_the_same_inputs_give_the_same_fingerprint(self):
        fp = tp.fingerprint(self.data, "youth-14-male", TOOL_FILES)
        self.assertRegex(fp, r"^[0-9a-f]{64}$")
        reordered = {**{k: self.data[k] for k in reversed(list(self.data))}}
        self.assertEqual(tp.fingerprint(reordered, "youth-14-male", dict(reversed(list(TOOL_FILES.items())))), fp)
        self.assertNotEqual(tp.fingerprint(self.data, "adult-male", TOOL_FILES), fp)

    def test_preset_assets_pins_and_scripts_enter_it(self):
        self.assertTrue(self.changed(lambda d: d["presets"]["youth-14-male"].update(weight=0.6)))
        self.assertTrue(self.changed(lambda d: d["hair"].update(short="short04.mhclo")))
        self.assertTrue(self.changed(lambda d: d["face"].update(eyes="high-poly.mhclo")))
        self.assertTrue(self.changed(lambda d: d.update(boots="shoes01.mhclo")))
        self.assertTrue(self.changed(lambda d: d["source"]["mpfb"].update(commit="0" * 40)))
        self.assertTrue(self.changed(lambda d: None, tools={**TOOL_FILES, "template_garments.py": b"# other garments\n"}))

    def test_other_presets_budget_and_licence_do_not(self):
        self.assertFalse(self.changed(lambda d: d["presets"]["adult-male"].update(weight=0.9)))
        self.assertFalse(self.changed(lambda d: d.update(budgetMB=20, licence="other")))

    def test_current_fingerprint_reads_the_scripts(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, content in TOOL_FILES.items():
                (Path(tmp) / name).write_bytes(content)
            self.assertEqual(tp.current_fingerprint(self.data, "youth-14-male", tmp), tp.fingerprint(self.data, "youth-14-male", TOOL_FILES))
        self.assertEqual(len(tp.current_fingerprint(self.data, "youth-14-male")), 64)      # the scripts of this checkout


class SplitCurrentTest(unittest.TestCase):
    def test_only_figures_built_from_the_current_inputs_are_kept(self):
        found = {"a": {"file": "template-a.glb", "fingerprint": "1"}, "b": {"file": "template-b.glb", "fingerprint": "old"},
                 "c": {"file": "template-c.glb", "fingerprint": None}, "d": {"file": "template-d.glb", "fingerprint": "4"}}
        built, stale = tp.split_current(found, {"a": "1", "b": "2", "c": "3"})
        self.assertEqual(built, {"a": found["a"]})
        self.assertEqual(stale, ["b", "c", "d"])      # changed inputs, no fingerprint, preset no longer defined


def fake_glb(path, fingerprint=None, body_model=None):
    """A GLB with only a JSON chunk (one mesh node) and a small binary chunk, stamped with `fingerprint` (and `body_model`) when given."""
    text = json.dumps({"asset": {"version": "2.0"}, "nodes": [{"name": "Body", "mesh": 0}]}).encode()
    text += b" " * (-len(text) % 4)
    binary = b"\x01\x02\x03\x04"
    raw = struct.pack("<IIIII", 0x46546C67, 2, 20 + len(text) + 8 + len(binary), len(text), 0x4E4F534A) + text + struct.pack("<II", len(binary), 0x004E4942) + binary
    Path(path).write_bytes(template_build.stamp(raw, fingerprint, body_model=body_model) if fingerprint else raw)


class ListingTest(unittest.TestCase):
    def setUp(self):
        self.data = tp.load()
        self.out = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.out)

    def listed(self):
        with contextlib.redirect_stderr(io.StringIO()) as err:
            template_build.publish_listing(self.out, self.data)
        path = self.out / "presets.json"
        return (json.loads(path.read_text())["built"] if path.exists() else None), err.getvalue()

    def test_the_stamp_survives_in_the_file(self):
        fake_glb(self.out / "template-youth-14-male.glb", "abc")
        info = template_build.describe(self.out / "template-youth-14-male.glb")
        self.assertEqual((info["fingerprint"], info["meshes"]), ("abc", ["Body"]))
        self.assertEqual(info["bytes"] % 4, 0)
        fake_glb(self.out / "old.glb")
        self.assertIsNone(template_build.describe(self.out / "old.glb")["fingerprint"])

    def test_the_body_model_goes_into_the_listing(self):
        model = {"version": 1, "legLength": 0.8, "parts": [], "touch": [], "fit": {}}
        fake_glb(self.out / "template-youth-14-male.glb", tp.current_fingerprint(self.data, "youth-14-male"), model)
        built, _ = self.listed()
        self.assertEqual(built["youth-14-male"]["bodyModel"], model)
        fake_glb(self.out / "template-youth-14-male.glb", tp.current_fingerprint(self.data, "youth-14-male"))
        self.assertNotIn("bodyModel", self.listed()[0]["youth-14-male"])      # built before the body model: none listed

    def test_stale_figures_are_left_out_and_named(self):
        fake_glb(self.out / "template-youth-14-male.glb", tp.current_fingerprint(self.data, "youth-14-male"))
        fake_glb(self.out / "template-adult-male.glb", "0" * 64)                 # older inputs
        fake_glb(self.out / "template-adult-female.glb")                           # built before fingerprints existed
        (self.out / "template-broken.glb").write_bytes(b"glTF")                    # truncated
        built, err = self.listed()
        self.assertEqual(set(built), {"youth-14-male"})
        self.assertEqual(built["youth-14-male"]["fingerprint"], tp.current_fingerprint(self.data, "youth-14-male"))
        self.assertIn("adult-female, adult-male", err)
        self.assertIn("python3 tools/template_build.py adult-male", err)
        self.assertIn("template-broken.glb is not a readable figure", err)

    def test_figures_whose_inputs_did_not_change_stay_listed(self):
        for name in ("youth-14-male", "adult-male"):
            fake_glb(self.out / f"template-{name}.glb", tp.current_fingerprint(self.data, name))
        built, err = self.listed()
        self.assertEqual(set(built), {"youth-14-male", "adult-male"})
        self.assertNotIn("warning", err)

    def test_a_stale_default_leaves_no_listing(self):
        (self.out / "presets.json").write_text(json.dumps({"default": "youth-14-male", "built": {"youth-14-male": {"file": "x"}}}))
        fake_glb(self.out / "template-youth-14-male.glb")
        fake_glb(self.out / "template-adult-male.glb", tp.current_fingerprint(self.data, "adult-male"))
        built, err = self.listed()
        self.assertIsNone(built)
        self.assertIn("python3 tools/template_build.py youth-14-male", err)
