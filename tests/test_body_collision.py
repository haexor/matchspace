import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
from tests.test_collision_solver import MODEL, bent, crossing
from tests.test_self_collision import write_scene
import body_collision

LISTING = {"default": "youth-14-male", "built": {"youth-14-male": {"file": "a.glb", "bodyModel": MODEL}, "old": {"file": "b.glb"}}}
FIELDS = {"before", "after", "jointChange", "frameChange", "footSlip", "boneLength", "limitsHit", "left", "players", "seconds"}


def scene(folder, entities=None):
    """Two players: own-1 crosses its legs, own-2 stands; a ball between them. Tracks: everybody stands still at the centre spot."""
    poses = np.stack([crossing(60), bent(60)], axis=1)
    entities = entities or [{"id": "own-1", "kind": "player", "team": "own"}, {"id": "ball", "kind": "ball"},
                            {"id": "own-2", "kind": "player", "team": "own"}]
    write_scene(folder, poses, entities)
    meta = json.loads((folder / "meta.json").read_text())
    meta["tracks"] = {"file": "tracks.bin", "scale": 0.01, "missing": -32768}
    (folder / "meta.json").write_text(json.dumps(meta))
    np.zeros((60, len(entities), 3), "<i2").tofile(folder / "tracks.bin")
    chunk = np.fromfile(folder / "poses" / "000.bin", "<i2").reshape(60, 2, 20, 3)          # a chunk longer than the scene, as the build writes
    np.concatenate([chunk, np.full((40, 2, 20, 3), -32768, "<i2")]).tofile(folder / "poses" / "000.bin")
    listing = folder.parent / "presets.json"
    listing.write_text(json.dumps(LISTING))
    return folder, listing


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = body_collision.main([str(a) for a in argv])
        except SystemExit as stop:
            code = stop.code
    return code, out.getvalue(), err.getvalue()


def chunk(folder):
    return (folder / "poses" / "000.bin").read_bytes()


class CorrectionTest(unittest.TestCase):
    def test_the_correction_writes_the_poses_and_the_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder, listing = scene(Path(tmp) / "scene")
            before = chunk(folder)
            code, out, _ = run(folder, "--presets", listing, "--jobs", 1)
            self.assertEqual(code, 0)
            self.assertNotEqual(chunk(folder), before)
            self.assertEqual(len(chunk(folder)), len(before))
            self.assertEqual(chunk(folder)[-40 * 2 * 20 * 3 * 2:], before[-40 * 2 * 20 * 3 * 2:])
            report = json.loads((folder / "meta.json").read_text())["bodyCollision"]
            self.assertEqual(set(report), FIELDS)
            self.assertGreater(report["before"]["total"]["overlapping"], 0)
            self.assertEqual(report["after"]["total"]["overlapping"], 0)
            self.assertIn("after", out)

    def test_a_second_run_changes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder, listing = scene(Path(tmp) / "scene")
            run(folder, "--presets", listing, "--jobs", 1)
            once = chunk(folder)
            run(folder, "--presets", listing, "--jobs", 1)
            self.assertEqual(chunk(folder), once)

    def test_only_the_given_players_are_corrected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder, listing = scene(Path(tmp) / "scene")
            before = chunk(folder)
            run(folder, "--presets", listing, "--jobs", 1, "--players", "own-2")
            self.assertEqual(chunk(folder), before)                 # own-2 has nothing to correct, own-1 was not asked for
            self.assertEqual(json.loads((folder / "meta.json").read_text())["bodyCollision"]["players"], ["own-2"])

    def test_a_dry_run_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder, listing = scene(Path(tmp) / "scene")
            before, meta = chunk(folder), (folder / "meta.json").read_text()
            code, out, _ = run(folder, "--presets", listing, "--jobs", 1, "--dry-run", "--json", Path(tmp) / "report.json")
            self.assertEqual(code, 0)
            self.assertEqual(chunk(folder), before)
            self.assertEqual((folder / "meta.json").read_text(), meta)
            self.assertEqual(json.loads((Path(tmp) / "report.json").read_text())["after"]["total"]["overlapping"], 0)


class StepTest(unittest.TestCase):
    def test_a_scene_without_poses_is_left_as_it_is(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "meta.json").write_text(json.dumps({"frames": 10, "entities": []}))
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertIsNone(body_collision.correct_step(tmp, presets=LISTING))
            self.assertIn("no poses", err.getvalue())


class ExitTest(unittest.TestCase):
    def test_no_body_model_is_status_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder, listing = scene(Path(tmp) / "scene", [{"id": "old-1", "kind": "player", "team": "own", "figure": "old"},
                                                          {"id": "ball", "kind": "ball"},
                                                          {"id": "old-2", "kind": "player", "team": "own", "figure": "old"}])
            code, _, err = run(folder, "--presets", listing, "--jobs", 1)
            self.assertEqual(code, 1)
            self.assertIn("template_build.py", err)

    def test_wrong_arguments_are_status_2(self):
        self.assertEqual(run("somewhere", "--jobs", 0)[0], 2)
        self.assertEqual(run()[0], 2)

    def test_unknown_players_are_status_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder, listing = scene(Path(tmp) / "scene")
            for extra in ([], ["--measure"]):
                code, _, err = run(folder, "--presets", listing, "--jobs", 1, "--players", "own-1,own-99", *extra)
                self.assertEqual(code, 2)
                self.assertIn("own-99", err)
                self.assertNotIn("own-1,", err)


class MeasureTest(unittest.TestCase):
    def test_measure_only_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder, listing = scene(Path(tmp) / "scene")
            before = chunk(folder)
            code, out, _ = run(folder, "--presets", listing, "--measure")
            self.assertEqual(code, 0)
            self.assertEqual(chunk(folder), before)
            self.assertIn("player frames measured", out)


if __name__ == "__main__":
    unittest.main()
