import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import helpers  # noqa: F401  (makes tools/ importable)
import template_build as tb


class BuildRunTest(unittest.TestCase):
    """main() up to Blender, with Nix and Blender replaced: the spec names the staged file, a failed build leaves the figure alone."""

    def run_main(self, blender_result):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        tmp = Path(holder.name)
        out, work = tmp / "out", tmp / "work"
        argv = ["template_build.py", "youth-14-male", "--out", str(out), "--work", str(work)]
        with mock.patch("sys.argv", argv), \
                mock.patch.object(tb, "fetch_sources", return_value=(tmp, tmp, tmp)), \
                mock.patch.object(tb, "prepare_profile", return_value=tmp / "profile"), \
                mock.patch.object(tb, "blender", return_value=blender_result):
            with self.assertRaises(SystemExit) as stop:
                tb.main()
        return out, work, str(stop.exception)

    def test_failed_blender_run_reports_and_keeps_the_figure(self):
        out, work, message = self.run_main(subprocess.CompletedProcess([], 1, stdout="", stderr="boom"))
        self.assertIn("Blender did not build template-youth-14-male.glb", message)
        spec = json.loads((work / "youth-14-male.json").read_text())
        self.assertEqual(spec["output"], str(work / "youth-14-male.glb"))
        self.assertFalse((out / "template-youth-14-male.glb").exists())


if __name__ == "__main__":
    unittest.main()
