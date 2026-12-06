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

    def test_build_counts_and_line(self):
        result = check_motion.check(write_scene(self.root / "f", [folded_walker(), walker()]))
        counts = nature_report.build_counts(result)
        self.assertEqual(counts["version"], 1)
        self.assertEqual(counts["key"], "ankle.dorsiflexion.l")
        self.assertGreater(counts["frames"], 0)
        self.assertRegex(nature_report.build_line(counts), r"^Joint range: \d+ player-frames beyond \(\d+\.\d\d%\), largest [\d.]+° "
                                                           r"\(ankle\.dorsiflexion\.l\); crouched in [\d.]+% of moving frames$")


if __name__ == "__main__":
    unittest.main()
