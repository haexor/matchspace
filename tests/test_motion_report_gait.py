"""motion_report: the gait and contact sections, verdicts, --previous and --contacts (023 T008)."""
import io
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import motion_report as mr
from tests.test_motion_report import T, TILT, write_motion, write_raw


class GaitReportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.scene = Path(self.tmp.name) / "scene"
        ids = write_motion(self.scene, {"own-1": TILT / 2, "own-2": np.zeros(T)})   # both stand on the same spot: they overlap
        write_raw(self.scene, ids, {"own-1": TILT})

    def tearDown(self):
        self.tmp.cleanup()

    def run_main(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = mr.main([str(self.scene), *args])
        return code, out.getvalue()

    def test_report_has_gait_and_contact_sections(self):
        rep = mr.report(self.scene)
        self.assertIn("players", rep["gait"])
        self.assertIn("scene", rep["gait"])
        self.assertEqual(rep["contact"]["pairs"], 1)
        self.assertGreater(rep["contact"]["deepest"], 0.1)
        self.assertEqual(rep["contact"]["events"][0]["pair"], ["own-1", "own-2"])

    def test_verdict_lines_name_every_criterion(self):
        _, text = self.run_main()
        for name in ("SC-002", "SC-003", "SC-004", "SC-005", "SC-006"):
            self.assertRegex(text, rf"{name}: (ok  |miss)")
        self.assertIn("SC-005: miss", text)                       # the two figures stand inside each other
        self.assertIn("needs a previous motion", text)

    def test_previous_motion_is_measured_and_shown_before_and_after(self):
        shutil.copytree(self.scene, self.scene / "motion.previous", ignore=shutil.ignore_patterns("motion.previous", "motion"))
        rep = mr.report(self.scene, previous=True)
        self.assertIn("contact", rep["previous"])
        _, text = self.run_main("--previous")
        self.assertIn("contact: 1 -> 1 pairs", text)

    def test_contacts_limits_the_printed_events(self):
        _, text = self.run_main("--contacts", "0")
        self.assertNotRegex(text, r"own-1\s+own-2\s+video")

    def test_report_json_is_identical_on_two_runs(self):
        self.run_main()
        first = (self.scene / "motion" / "report.json").read_bytes()
        self.run_main()
        self.assertEqual(first, (self.scene / "motion" / "report.json").read_bytes())


if __name__ == "__main__":
    unittest.main()
