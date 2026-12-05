import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
from tests.helpers import standing
import self_collision as sc
from synth_poses import I, NAMES

MODEL = json.loads((Path(__file__).parent / "fixtures" / "body-model.json").read_text())["model"]
for _part in MODEL["parts"]:
    _part.pop("offset", None)                  # straight capsules: the depths below can be worked out by hand
LISTING = {"default": "youth-14-male", "built": {"youth-14-male": {"file": "a.glb", "bodyModel": MODEL}, "old": {"file": "b.glb"}}}


def apart(frames):
    """A standing pose whose legs (thighs of radius 0.06 in the fixture's model) stand 0.2 m apart."""
    p = standing(frames)
    for side, x in (("l", 0.1), ("r", -0.1)):
        for joint in ("Hip", "Knee", "Ankle", "Heel", "Toe"):
            p[:, I[side + joint], 0] = x
    return p


def crossing(frames, at):
    """Legs apart, except in the frames `at`: there the left thigh lies in the right one (depth 0.05)."""
    p = apart(frames)
    p[at, I["lKnee"], 0] = -0.03
    return p


def write_scene(folder, poses, entities):
    """A scene folder in the viewer format: meta.json and one pose chunk (players only)."""
    folder.mkdir(parents=True, exist_ok=True)
    T = poses.shape[0]
    meta = {"fps": 25, "frames": T, "entities": entities, "teams": {"own": {}},
            "poses": {"path": "poses/{chunk}.bin", "chunks": 1, "chunkFrames": 1500, "scale": 0.001, "missing": -32768,
                      "skeleton": {"joints": [{"name": n} for n in NAMES], "bones": []}}}
    (folder / "poses").mkdir(exist_ok=True)
    raw = np.where(np.isnan(poses), -32768, np.round(np.nan_to_num(poses) / 0.001)).astype("<i2")
    raw.tofile(folder / "poses" / "000.bin")
    (folder / "meta.json").write_text(json.dumps(meta))
    return folder


class MeasureTest(unittest.TestCase):
    def test_counts_frames_over_the_tolerance_and_the_deepest_overlap_per_pair(self):
        poses = np.stack([crossing(10, [3, 4, 5]), apart(10)], axis=1)
        report, deepest, _ = sc.measure_joints({"teams": {}}, [{"id": "own-1", "team": "own"}, {"id": "own-2", "team": "own"}],
                                               poses, np.ones((10, 2), bool), LISTING)
        one = next(p for p in report["players"] if p["id"] == "own-1")
        pair = next(p for p in one["pairs"] if p["pair"] == "thigh.l/thigh.r")
        self.assertEqual(pair["frames"], 3)
        self.assertGreater(pair["deepest"], 0.03)
        self.assertEqual(report["total"], {"overlapping": 3, "measured": 20})
        self.assertEqual(next(p for p in report["players"] if p["id"] == "own-2")["pairs"], [])
        self.assertTrue(np.all(deepest[[3, 4, 5], 0] > sc.TOLERANCE))

    def test_touching_is_not_counted(self):
        p = apart(4)
        for joint in ("Hip", "Knee", "Ankle", "Heel", "Toe"):
            p[:, I["l" + joint], 0] = 0.0225             # the whole left leg moved in: k = 0.85 / 0.8, thigh radii 0.06375, 0.1225 apart: 0.5 cm deep
        report, _, _ = sc.measure_joints({"teams": {}}, [{"id": "own-1", "team": "own"}], p[:, None], np.ones((4, 1), bool), LISTING)
        self.assertEqual(report["total"]["overlapping"], 0)

    def test_players_without_a_body_model_are_skipped(self):
        report, _, _ = sc.measure_joints({"teams": {}}, [{"id": "old-1", "team": "own", "figure": "old"}], apart(3)[:, None],
                                         np.ones((3, 1), bool), LISTING)
        self.assertEqual(report["skipped"], [{"id": "old-1", "preset": "old", "reason": "no body model"}])
        self.assertEqual(report["total"]["measured"], 0)

    def test_frames_without_the_player_are_not_measured(self):
        present = np.ones((10, 1), bool)
        present[3:6] = False
        report, deepest, _ = sc.measure_joints({"teams": {}}, [{"id": "own-1", "team": "own"}], crossing(10, [3, 4, 5])[:, None], present, LISTING)
        self.assertEqual(report["total"], {"overlapping": 0, "measured": 7})
        self.assertTrue(np.isnan(deepest[4, 0]))


class SceneTest(unittest.TestCase):
    def test_a_scene_folder_is_measured_from_its_pose_chunks(self):
        with tempfile.TemporaryDirectory() as tmp:
            poses = np.stack([crossing(8, [2]), apart(8)], axis=1)
            poses[6:, 1] = np.nan                                                    # the second player leaves
            folder = write_scene(Path(tmp) / "scene", poses, [{"id": "own-1", "kind": "player", "team": "own"},
                                                              {"id": "ball", "kind": "ball"},
                                                              {"id": "own-2", "kind": "player", "team": "own"}])
            report = sc.measure(folder, LISTING)
        self.assertEqual(report["total"], {"overlapping": 1, "measured": 14})
        self.assertEqual([p["id"] for p in report["players"]], ["own-1", "own-2"])


if __name__ == "__main__":
    unittest.main()
