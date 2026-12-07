"""nature_report: joint range and natural gait sections of the motion report, and the build line (feature 027, T019, T020)."""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
from tests.gait_walker import walker
from tests.test_check_motion_nature import write_scene
import check_motion
import nature_report
FIXTURE_PRESETS = {
    "default": "fixture",
    "built": {"fixture": {"bodyModel": json.loads((Path(__file__).parent / "fixtures" / "body-model.json").read_text())["model"]}},
}
from synth_poses import I


def folded_walker():
    world, pos = walker()
    shin = world[:, I["lKnee"]] - world[:, I["lAnkle"]]
    world[:, I["lToe"]] = world[:, I["lHeel"]] + 0.2 * shin / np.linalg.norm(shin, axis=1, keepdims=True)
    return world, pos


class NatureReportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_natural_walk_passes_joint_range_gait_crouch_and_arms(self):
        n = nature_report.section(write_scene(self.root / "a", [walker()]))["nature"]
        self.assertEqual(n["jointRange"]["frames"], 0)
        verdicts = {name: ok for name, ok, _ in n["verdicts"]}
        self.assertEqual(verdicts, {"SC-001": True, "SC-003": True, "SC-004": True, "SC-005": True})

    def test_report_keeps_each_players_gait_summary(self):
        good, ground = walker(seconds=30)
        bad, bad_ground = walker(seconds=3, pelvis=0.83)
        padded_bad = np.full_like(good, np.nan)
        padded_ground = np.full_like(ground, np.nan)
        padded_bad[:len(bad)], padded_ground[:len(bad_ground)] = bad, bad_ground
        n = nature_report.section(write_scene(self.root / "players", [(good, ground), (padded_bad, padded_ground)]))["nature"]
        self.assertEqual(set(n["players"]), {"own-1", "own-2"})
        self.assertLess(n["players"]["own-2"]["walk"]["stanceKnee"]["inside"], 0.9)
        self.assertGreaterEqual(n["gait"]["walk"]["stanceKnee"]["inside"], 0.9)

    def test_folded_toes_and_a_crouch_miss_their_criteria(self):
        n = nature_report.section(write_scene(self.root / "b", [folded_walker(), walker(pelvis=0.83)]))["nature"]
        self.assertGreater(n["jointRange"]["share"], 0.4)
        self.assertIn("ankle.dorsiflexion.l", n["jointRange"]["keys"])
        self.assertEqual(n["jointRange"]["worst"][0]["key"], "ankle.dorsiflexion.l")
        verdicts = {name: ok for name, ok, _ in n["verdicts"]}
        self.assertFalse(verdicts["SC-001"])
        self.assertFalse(verdicts["SC-004"])

    def test_the_section_is_deterministic_json(self):
        folder = write_scene(self.root / "c", [walker(), walker(pelvis=0.83)])
        a = json.dumps(nature_report.section(folder), sort_keys=True)
        b = json.dumps(nature_report.section(folder), sort_keys=True)
        self.assertEqual(a, b)

    def test_lines_show_before_and_after(self):
        now = nature_report.section(write_scene(self.root / "d", [walker()]))
        before = nature_report.section(write_scene(self.root / "e", [folded_walker()]))
        text = "\n".join(nature_report.lines({**now, "previous": before}))
        self.assertRegex(text, r"joint range \(table v1\): \d+ -> 0 player-frames beyond")
        self.assertIn("ankle.dorsiflexion.l", text)
        self.assertIn("natural body SC-005: ok", text)
        self.assertIn("stanceKnee", text)
        self.assertRegex(text, r"share [\d.]+% -> [\d.]+%")

    def test_sc001_verdict_uses_unrounded_measurements(self):
        gait = {band: {m: None for m in nature_report.gn.MEASURES} for band in nature_report.gn.BANDS}
        nature = {"jointRange": {"share": 1 / 199, "largest": 0}, "gait": gait, "crouch": 0.05,
                  "armSwing": {"opposite": 0.9, "strides": 10}}
        verdicts = {name: ok for name, ok, _ in nature_report.verdicts(nature)}
        self.assertFalse(verdicts["SC-001"])
        nature["jointRange"] = {"share": 1 / 200, "largest": 5.0}
        self.assertTrue({name: ok for name, ok, _ in nature_report.verdicts(nature)}["SC-001"])
        nature["jointRange"] = {"share": 0.0, "largest": 5.04}
        self.assertFalse({name: ok for name, ok, _ in nature_report.verdicts(nature)}["SC-001"])

    def test_previous_only_band_remains_in_the_comparison(self):
        now = nature_report.section(write_scene(self.root / "g", [walker()]))
        before = nature_report.section(write_scene(self.root / "h", [walker()]))
        band = now["nature"]["gait"]["walk"]
        band["steps"] = 0
        band["crouch"]["moving"] = 0
        for measure in nature_report.gn.MEASURES:
            band[measure] = None
        text = "\n".join(nature_report.lines({**now, "previous": before}))
        self.assertIn("walk", text)
        self.assertIn(" -> n/a", text)

    def test_build_counts_and_line(self):
        result = check_motion.check(write_scene(self.root / "f", [folded_walker(), walker()]), presets=FIXTURE_PRESETS)
        counts = nature_report.build_counts(result)
        self.assertEqual(counts["version"], 1)
        self.assertEqual(counts["key"], "ankle.dorsiflexion.l")
        self.assertGreater(counts["frames"], 0)
        self.assertRegex(nature_report.build_line(counts), r"^Joint range: \d+ player-frames beyond \(\d+\.\d\d%\), largest [\d.]+° "
                                                           r"\(ankle\.dorsiflexion\.l\); crouched in [\d.]+% of moving frames; legs crossed [\d.]+%; arm in shirt [\d.]+%; gliding [\d.]+%; leg sideways [\d.]+%$")


if __name__ == "__main__":
    unittest.main()
