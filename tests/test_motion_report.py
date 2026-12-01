import io
import json
import math
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import motion_raw
import motion_report as mr
import pose_limits
from synth_poses import JOINTS, NAMES
from tests.test_motion_signals import standing, tilt_pelvis

FPS, T = 25, 200
TILT = 8 * np.sin(2 * math.pi * 2 * np.arange(T) / FPS)


def write_motion(folder: Path, shown_tilts: dict):
    """Scene folder with the players of shown_tilts (id -> pelvis tilt per frame in degrees) and a ball."""
    folder.mkdir(parents=True, exist_ok=True)
    ids = list(shown_tilts)
    entities = [{"id": i, "kind": "player"} for i in ids] + [{"id": "ball", "kind": "ball"}]
    lengths = pose_limits.bone_lengths(1.7)
    poses = np.stack([pose_limits.build(tilt_pelvis(standing(T), shown_tilts[i]), lengths) for i in ids], axis=1)
    (folder / "poses").mkdir(exist_ok=True)
    np.round(poses / 0.001).astype("<i2").tofile(folder / "poses" / "000.bin")
    tracks = np.zeros((T, len(entities), 3), "<i2")
    tracks.tofile(folder / "tracks.bin")
    meta = {"fps": FPS, "frames": T, "entities": entities,
            "tracks": {"file": "tracks.bin", "scale": 0.01, "missing": -32768},
            "poses": {"path": "poses/{chunk}.bin", "chunkFrames": T, "chunks": 1, "scale": 0.001, "missing": -32768,
                      "skeleton": {"joints": [{"name": n} for n, _, _ in JOINTS], "bones": []}}}
    (folder / "meta.json").write_text(json.dumps(meta))
    return ids


def write_raw(folder: Path, ids, read: dict):
    raw = {}
    for pid, tilts in read.items():
        d = tilt_pelvis(standing(T), tilts)
        raw[pid] = {"directions": d, "height_px": np.full(T, 100.0), "occluded": np.zeros(T), "pelvis_offset": np.zeros((T, 3))}
    motion_raw.write(folder, ids, raw, T, NAMES, FPS, 1480.0)


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.scene = Path(self.tmp.name) / "scene"
        ids = write_motion(self.scene, {"own-1": TILT / 2, "own-2": np.zeros(T)})
        write_raw(self.scene, ids, {"own-1": TILT})

    def tearDown(self):
        self.tmp.cleanup()

    def test_kept_share_of_the_measured_pelvis_tilt(self):
        rep = mr.report(self.scene)
        part = rep["players"]["own-1"]["parts"]["pelvisTilt"]
        self.assertAlmostEqual(part["kept"], 0.5, delta=0.02)
        self.assertGreater(part["correlation"], 0.99)
        self.assertTrue(rep["players"]["own-1"]["measured"])

    def test_player_without_readings_is_not_measured_but_has_jitter(self):
        p = mr.report(self.scene)["players"]["own-2"]
        self.assertFalse(p["measured"])
        self.assertEqual(p["reason"], "no body readings")
        self.assertIsNotNone(p["parts"]["pelvisTilt"]["jitter"])
        self.assertNotIn("kept", p["parts"]["pelvisTilt"])

    def test_candidates_are_spaced_sorted_and_have_video_time(self):
        rep = mr.report(self.scene, count=5)
        c = rep["candidates"]
        self.assertEqual(len(c), 5)
        self.assertEqual([x["score"] for x in c], sorted((x["score"] for x in c), reverse=True))
        frames = sorted(x["frame"] for x in c)
        self.assertTrue(all(b - a >= 10 for a, b in zip(frames, frames[1:])))
        self.assertEqual(c[0]["part"], "pelvisTilt")
        self.assertAlmostEqual(c[0]["videoTime"], 1480 + c[0]["frame"] / FPS, places=2)

    def test_scene_mean_over_measured_players(self):
        m = mr.report(self.scene)["scene_mean"]
        self.assertEqual(m["measuredPlayers"], 1)
        self.assertAlmostEqual(m["keptParts"]["pelvisTilt"], 0.5, delta=0.02)

    def test_report_file_is_byte_identical_on_repeat(self):
        with redirect_stdout(io.StringIO()):
            mr.main([str(self.scene)])
            first = (self.scene / "motion" / "report.json").read_bytes()
            mr.main([str(self.scene)])
        self.assertEqual((self.scene / "motion" / "report.json").read_bytes(), first)

    def test_previous_motion_is_measured_side_by_side(self):
        prev = self.scene / "motion.previous"
        write_motion(prev, {"own-1": TILT / 4, "own-2": np.zeros(T)})
        rep = mr.report(self.scene, previous=True)
        self.assertAlmostEqual(rep["previous"]["players"]["own-1"]["parts"]["pelvisTilt"]["kept"], 0.25, delta=0.02)
        out = io.StringIO()
        with redirect_stdout(out):
            mr.main([str(self.scene), "--previous"])
        self.assertRegex(out.getvalue(), r"0\.2\d>0\.[45]\d")

    def test_missing_raw_readings_exit_1(self):
        (self.scene / "motion" / "raw.npz").unlink()
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(mr.main([str(self.scene)]), 1)
        self.assertIn("motion_update.py", err.getvalue())


if __name__ == "__main__":
    unittest.main()
