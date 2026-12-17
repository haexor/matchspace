"""Tests of tools/blind_pairs.py (feature 031): the shot list, the rendering of old and new builds, controls, the manifest and the private numbers."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import blind_compare as bc  # noqa: E402
import blind_pairs as bp  # noqa: E402


def picture(level: int, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return np.clip(rng.normal(level, 30, (24, 32, 3)), 0, 255).astype(np.uint8)


class FakeViewer:
    """Stands in for the browser: writes a picture whose brightness depends on the build, a blank one for a build named `blank`."""

    def __init__(self):
        self.commands = []

    def __call__(self, cmd, env, cwd):
        self.commands.append(cmd)
        out = Path(cmd[3])                      # [python, viewer_shot.py, scene, output, ...]
        build = cmd[cmd.index("--build") + 1]
        out.parent.mkdir(parents=True, exist_ok=True)
        if out.suffix == ".mp4":
            out.write_bytes(b"clip")
        else:
            cv2.imwrite(str(out), np.full((24, 32, 3), 90, np.uint8) if build.endswith("blank") else picture(100 if build.endswith("old") else 140))
        return mock.Mock(returncode=0, stdout="", stderr="")


def shot(name, **extra):
    return {"name": name, "change": "eyes", "scene": "veo-szene-nah-ki", "time": 3.2, "player": "own-6", "zoom": 6, **extra}


class BlindPairs(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.old, self.new, self.out = self.tmp / "old", self.tmp / "new", self.tmp / "round"
        self.shots = self.tmp / "shots.json"

    def write(self, shots):
        self.shots.write_text(json.dumps({"shots": shots}))

    def run_tool(self, *extra, viewer=None):
        viewer = viewer or FakeViewer()
        stdout = io.StringIO()
        with mock.patch.object(bp, "run_viewer", viewer), contextlib.redirect_stdout(stdout):
            code = bp.main(["--old", str(self.old), "--new", str(self.new), "--shots", str(self.shots), "--out", str(self.out), *extra])
        return code, stdout.getvalue(), viewer

    def test_each_shot_is_rendered_with_both_builds_and_listed_in_a_manifest_the_blind_tool_accepts(self):
        self.write([shot("a"), shot("b", player="own-9", zoom=0)])
        code, _, viewer = self.run_tool()
        self.assertEqual(code, 0)
        builds = [c[c.index("--build") + 1] for c in viewer.commands]
        self.assertEqual(sorted(builds), sorted([str(self.old), str(self.new)] * 2))
        pairs = bc.read_manifest(self.out / "manifest.json")
        self.assertEqual([p["change"] for p in pairs], ["eyes", "eyes"])
        self.assertTrue(all(Path(p["old"]).is_file() and Path(p["new"]).is_file() for p in pairs))

    def test_a_control_shot_adds_a_second_render_of_the_old_build(self):
        self.write([shot("a"), shot("b", control=True)])
        code, _, viewer = self.run_tool()
        self.assertEqual(code, 0)
        pairs = json.loads((self.out / "manifest.json").read_text())["pairs"]
        controls = [p for p in pairs if p.get("control")]
        self.assertEqual(len(controls), 1)
        self.assertNotEqual(controls[0]["old"], controls[0]["new"])          # two renderings, never a copy
        old_builds = [c for c in viewer.commands if c[c.index("--build") + 1] == str(self.old)]
        self.assertEqual(len(old_builds), 3)                                # a, b and the control of b

    def test_numbers_are_written_but_never_printed(self):
        self.write([shot("a", control=True)])
        code, stdout, _ = self.run_tool()
        self.assertEqual(code, 0)
        numbers = json.loads((self.out / "numbers.json").read_text())
        self.assertIn("a", numbers)
        self.assertIn("changedOver24", numbers["a"])
        for word in ("changedOver24", "meanAbs", "%"):
            self.assertNotIn(word, stdout)

    def test_clips_use_the_compare_page(self):
        self.write([{"name": "c", "change": "hair", "kind": "clip", "scene": "veo-szene-nah-ki", "query": "from=3&to=4&speed=0.25"}])
        code, _, viewer = self.run_tool()
        self.assertEqual(code, 0)
        cmd = viewer.commands[0]
        self.assertIn("--clip", cmd)
        self.assertEqual(cmd[cmd.index("--page") + 1], "compare")
        self.assertIn("from=3&to=4&speed=0.25", cmd[cmd.index("--query") + 1])

    def test_the_gpu_choice_sets_the_browser_flags(self):
        self.write([shot("a")])
        _, _, intel = self.run_tool()
        self.assertIn("--headed", intel.commands[0])
        self.assertNotIn("--prime", intel.commands[0])
        _, _, nvidia = self.run_tool("--gpu", "nvidia")
        self.assertIn("--prime", nvidia.commands[0])

    def test_a_page_that_fails_once_is_tried_again(self):
        self.write([shot("a")])
        good = FakeViewer()
        calls = []

        def flaky(cmd, env, cwd):
            calls.append(cmd)
            return mock.Mock(returncode=1, stdout="", stderr="net::ERR_NETWORK_CHANGED") if len(calls) == 1 else good(cmd, env, cwd)
        code, _, _ = self.run_tool(viewer=flaky)
        self.assertEqual(code, 0)
        self.assertEqual(len(calls), 3)           # old: the failed try and its repeat, new: one render

    def test_a_blank_render_exits_with_1(self):
        self.write([shot("a")])
        self.new = self.tmp / "blank"
        code, _, _ = self.run_tool()
        self.assertEqual(code, 1)

    def test_a_failing_browser_exits_with_1(self):
        self.write([shot("a")])
        failing = mock.Mock(return_value=mock.Mock(returncode=3, stdout="", stderr="boom"))
        code, _, _ = self.run_tool(viewer=failing)
        self.assertEqual(code, 1)

    def test_malformed_shot_lists_exit_with_2(self):
        for bad in ('{"shots": []}', "{", '{"shots": [{"name": "x"}]}', json.dumps({"shots": [shot("a", change="Not A Slug")]}),
                    json.dumps({"shots": [shot("a"), shot("a")]})):
            self.shots.write_text(bad)
            self.assertEqual(self.run_tool()[0], 2, bad)

    def test_a_page_shot_shoots_the_player_page_with_its_camera_in_the_query(self):
        self.write([{"name": "face", "change": "eyes", "scene": "veo-szene-nah-ki", "page": "player", "player": "own-6", "query": "cam=1.6,0.6,0&turn=0&frame=80"}])
        code, _, viewer = self.run_tool()
        self.assertEqual(code, 0)
        cmd = viewer.commands[0]
        self.assertEqual(cmd[cmd.index("--page") + 1], "player")
        self.assertEqual(cmd[cmd.index("--player") + 1], "own-6")
        self.assertIn("cam=1.6,0.6,0&turn=0&frame=80", cmd[cmd.index("--query") + 1])
        self.assertNotIn("--time", cmd)
        for bad in ({"page": "player"}, {"page": "nowhere", "player": "own-6"}):
            self.write([{"name": "x", "change": "eyes", "scene": "s", **bad}])
            self.assertEqual(self.run_tool()[0], 2)

    def test_a_crop_cuts_the_picture_and_a_bad_crop_is_refused(self):
        self.write([shot("a", crop=[2, 4, 20, 10])])
        code, _, _ = self.run_tool()
        self.assertEqual(code, 0)
        pairs = json.loads((self.out / "manifest.json").read_text())["pairs"]
        self.assertEqual(cv2.imread(pairs[0]["old"]).shape[:2], (10, 20))
        for bad in ([1, 2, 3], [0, 0, -1, 5], "x"):
            self.write([shot("a", crop=bad)])
            self.assertEqual(self.run_tool()[0], 2)

    def test_only_selects_images_or_clips(self):
        self.write([shot("a"), {"name": "c", "change": "hair", "kind": "clip", "scene": "veo-szene-nah-ki"}])
        _, _, viewer = self.run_tool("--only", "image")
        self.assertEqual(len(viewer.commands), 2)
        self.assertNotIn("--clip", viewer.commands[0])


if __name__ == "__main__":
    unittest.main()
