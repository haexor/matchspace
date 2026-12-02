"""Origins derived for scenes built before, and the summary (tools/provenance.py --derive, --summary; 019 T067)."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import provenance  # noqa: E402


def scene():
    return {"pitch": {"texture": {"file": "ground.jpg"}},
            "entities": [{"id": "own-6", "kind": "player", "team": "own", "number": 6, "build": {"shoulder": 1.0, "hip": 1.0}},
                         {"id": "own-1003", "kind": "player", "team": "own", "label": "S4"},
                         {"id": "opponent-1002", "kind": "player", "team": "own", "role": "goalkeeper", "kit": {"shirt": "#000000"}},
                         {"id": "ball", "kind": "ball"}],
            "looks": {"hair": {"own-6": {"style": "short", "colour": [20, 20, 20], "source": "ai-back"}},
                      "face": {"own-6": {"file": "faces/own-6.png", "skin": [190, 130, 100], "source": "ai-front"},
                               "own-1003": {"file": None, "source": None, "reason": "no face"}},
                      "skin": {"own-1003": [180, 120, 100]}, "fromPhoto": {"own-6": {"vorn": "vorn.png"}},
                      "kit": {"teams": {"own": {"file": "kit/own.png", "number": {"centre": 0.45}}},
                              "players": {"own-6": {"baseLayer": None, "gloves": None, "boots": "#b2441e"}}},
                      "origin": {"version": 1, "players": {"own-6": {"skin": {"origin": "measured", "source": "video-calibration"}}},
                                 "scene": {}}}}


class Derive(unittest.TestCase):
    def setUp(self):
        self.meta = scene()
        self.entries = {(w, a): (o, s) for w, a, o, s in provenance.derive(self.meta)}

    def test_rules_from_existing_fields(self):
        e = self.entries
        self.assertEqual(e[("own-6", "hairStyle")], ("image-ai", "ai-back"))
        self.assertEqual(e[("own-6", "faceDetail")], ("image-ai", "ai-front"))
        self.assertEqual(e[("own-6", "shirt")], ("image-ai", "kit-sheet"))
        self.assertEqual(e[("own-6", "boots")], ("measured", "video-texture"))
        self.assertEqual(e[("own-6", "gloves")], ("default", "none-seen"))      # kit.players null: nothing seen
        self.assertEqual(e[("own-6", "number")], ("measured", "jersey-reader"))
        self.assertEqual(e[("own-6", "numberPrint")], ("measured", "team-stack"))
        self.assertEqual(e[("own-6", "proportions")], ("measured", "joints"))
        self.assertEqual(e[("own-1003", "number")], ("default", "unreadable"))  # a label instead of a read number
        self.assertEqual(e[("own-1003", "skin")], ("measured", "video-texture"))
        self.assertEqual(e[("own-1003", "faceDetail")], ("default", "template"))
        m = scene()
        m["looks"]["hair"]["own-6"]["source"] = "default"                     # a tool's own word for "not measured"
        derived = {(w, at): (o, s) for w, at, o, s in provenance.derive(m)}
        self.assertEqual(derived[("own-6", "hairStyle")], ("default", "template"))
        self.assertEqual(e[("opponent-1002", "shirt")], ("measured", "video-mask"))
        self.assertEqual(e[("opponent-1002", "numberPrint")], ("default", "template"))
        self.assertEqual(e[("scene", "pitch")], ("measured", "aerial-median"))
        self.assertEqual(e[("scene", "light")], ("default", "template"))
        self.assertNotIn(("ball", "shirt"), e)

    def test_a_tool_entry_is_never_overwritten(self):
        self.assertNotIn(("own-6", "skin"), self.entries)
        provenance.apply_derived(self.meta, provenance.derive(self.meta))
        self.assertEqual(provenance.origin_of(self.meta, "own-6", "skin")["source"], "video-calibration")
        self.assertEqual(provenance.derive(self.meta), [])                     # a second run has nothing left

    def test_every_attribute_of_every_player(self):
        for p in ("own-6", "own-1003", "opponent-1002"):
            self.assertEqual({a for w, a in self.entries if w == p} | ({"skin"} if p == "own-6" else set()), set(provenance.ATTRIBUTES))


class Cli(unittest.TestCase):
    def run_cli(self, *args, meta=None):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "meta.json").write_text(json.dumps(meta or scene()))
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = provenance.main([d, *args])
            return code, out.getvalue(), json.loads((Path(d) / "meta.json").read_text())

    def test_dry_run_writes_nothing(self):
        code, text, meta = self.run_cli("--derive", "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("would be written", text)
        self.assertEqual(meta, scene())

    def test_summary_adds_up_and_lists_unrecorded(self):
        _, text, _ = self.run_cli("--summary")
        shares = provenance.shares(scene())
        self.assertAlmostEqual(sum(shares.values()), 1.0)
        self.assertIn("unrecorded (counted as default): ", text)
        self.assertIn("shirt ×3", text)
        _, _, derived = self.run_cli("--derive")
        self.assertEqual(provenance.unrecorded(derived), {})
        self.assertAlmostEqual(sum(provenance.shares(derived).values()), 1.0)


if __name__ == "__main__":
    unittest.main()
