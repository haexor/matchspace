"""Tests of tools/frame_time_pair.py (feature 031): alternating builds, the stored runs, the validity line without the means."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import frame_time_pair as ft  # noqa: E402


def viewer(failing=()):
    calls = []

    def run(cmd, env, cwd):
        calls.append(cmd)
        build = cmd[cmd.index("--build") + 1]
        if build in failing:
            return mock.Mock(returncode=1, stdout="", stderr="no")
        ms = 13.0 if build.endswith("old") else 13.5
        return mock.Mock(returncode=0, stdout=f"frame time: {ms} ms (77 fps) on ANGLE (NVIDIA, NVIDIA RTX A2000)\n", stderr="")
    run.calls = calls
    return run


class FrameTimePair(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.out = self.tmp / "frame.json"

    def run_tool(self, run, *extra):
        stdout = io.StringIO()
        with mock.patch.object(ft, "run_viewer", run), contextlib.redirect_stdout(stdout):
            code = ft.main(["--old", "builds/old", "--new", "builds/new", "--scene", "veo-szene-nah-ki", "--out", str(self.out), *extra])
        return code, stdout.getvalue()

    def test_builds_alternate_and_every_run_is_stored(self):
        run = viewer()
        code, _ = self.run_tool(run, "--rounds", "3")
        self.assertEqual(code, 0)
        self.assertEqual([c[c.index("--build") + 1] for c in run.calls], ["builds/old", "builds/new"] * 3)
        runs = json.loads(self.out.read_text())["runs"]
        self.assertEqual([r["build"] for r in runs], ["old", "new"] * 3)
        self.assertEqual({r["ms"] for r in runs}, {13.0, 13.5})
        self.assertTrue(all("NVIDIA" in r["gpu"] and r["exit"] == 0 for r in runs))

    def test_the_output_says_whether_runs_are_valid_and_never_shows_the_means(self):
        code, text = self.run_tool(viewer(), "--rounds", "2")
        self.assertEqual(code, 0)
        self.assertIn("4 runs", text)
        self.assertIn("all valid", text)
        for forbidden in ("13.0", "13.5", "mean", "median", "%"):
            self.assertNotIn(forbidden, text)

    def test_an_invalid_run_is_reported_and_exits_with_1(self):
        code, text = self.run_tool(viewer(failing=("builds/new",)), "--rounds", "2")
        self.assertEqual(code, 1)
        self.assertIn("2 invalid", text)

    def test_the_browser_runs_on_the_nvidia_card_with_the_given_windows(self):
        run = viewer()
        self.run_tool(run, "--rounds", "1", "--windows", "5")
        cmd = run.calls[0]
        for flag in ("--prime", "--headed", "--no-vsync", "--frame-time"):
            self.assertIn(flag, cmd)
        self.assertEqual(cmd[cmd.index("--windows") + 1], "5")


if __name__ == "__main__":
    unittest.main()
