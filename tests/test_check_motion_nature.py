"""check_motion: the rules "Joint range", "Crouch" and "Gait range" (feature 027, T013)."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
from tests.gait_walker import FPS, walker
import check_motion
from synth_poses import BONES, I, MISSING, NAMES, POSE_SCALE


def write_scene(folder, players):
    """A scene folder in the viewer format with the given players [(world joints (T, 20, 3), ground positions (T, 2))]."""
    T = len(players[0][1])
    folder = Path(folder)
    (folder / "poses").mkdir(parents=True)
    entities = [{"id": f"own-{k + 1}", "kind": "player", "team": "own"} for k in range(len(players))]
    scale = 0.01
    tracks = np.full((T, len(players), 3), -32768, np.int16)
    raw = np.full((T, len(players), 20, 3), MISSING, np.int16)
    for k, (world, pos) in enumerate(players):
        track_positions = np.round(pos / scale)
        track_positions[~np.isfinite(track_positions)] = -32768
        tracks[:, k, :2] = track_positions
        tracks[:, k, 2] = 0
        grounded = world.copy()
        grounded[:, :, :2] -= pos[:, None, :]
        pose_values = np.round(grounded / POSE_SCALE)
        pose_values[~np.isfinite(pose_values)] = MISSING
        raw[:, k] = pose_values
    tracks.astype("<i2").tofile(folder / "tracks.bin")
    raw.astype("<i2").tofile(folder / "poses" / "000.bin")
    meta = {"fps": FPS, "frames": T, "entities": entities, "tracks": {"file": "tracks.bin", "scale": scale, "missing": -32768},
            "poses": {"path": "poses/{chunk}.bin", "chunkFrames": T, "chunks": 1, "scale": POSE_SCALE, "missing": MISSING,
                      "skeleton": {"joints": [{"name": n} for n in NAMES],
                                   "bones": [{"from": NAMES.index(b[0]), "to": NAMES.index(b[1])} for b in BONES]}}}
    (folder / "meta.json").write_text(json.dumps(meta))
    return folder


class NatureRulesTest(unittest.TestCase):
    def run_check(self, players):
        with tempfile.TemporaryDirectory() as tmp:
            result = check_motion.check(write_scene(Path(tmp) / "scene", players), presets=None)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                check_motion.report(result, 3)
        return result, out.getvalue()

    def test_a_natural_walk_breaks_none_of_the_new_rules(self):
        result, text = self.run_check([walker()])
        for rule in ("Joint range", "Crouch", "Gait range"):
            self.assertFalse(result["found"][rule].any(), rule)
            self.assertRegex(text, rf"  {rule}\s+0 player frames")

    def test_folded_toes_and_a_crouch_are_reported(self):
        folded, pos = walker()
        shin = folded[:, I["lKnee"]] - folded[:, I["lAnkle"]]
        folded[:, I["lToe"]] = folded[:, I["lHeel"]] + 0.2 * shin / np.linalg.norm(shin, axis=1, keepdims=True)   # toes folded onto the shin
        result, text = self.run_check([(folded, pos), walker(pelvis=0.83)])
        self.assertTrue(result["found"]["Joint range"][:, 0].all())
        self.assertIn("ankle.dorsiflexion.l", text)
        self.assertTrue(result["found"]["Crouch"][:, 1].any())
        self.assertFalse(result["found"]["Crouch"][:, 0].any())
        self.assertEqual(result["denominators"]["Crouch"], result["nature"]["movingFrames"])
        self.assertTrue(result["found"]["Gait range"][:, 1].any())
        self.assertIn("steps outside", text)
        line = next(x for x in text.splitlines() if "at least one rule violated" in x)
        self.assertNotIn(" 0 player frames", line)

    def test_the_new_rules_follow_body_part_in_body_part(self):
        rules = list(check_motion.RULES)
        self.assertEqual(rules[rules.index("Body part in body part") + 1:], ["Joint range", "Crouch", "Gait range", "Legs crossed", "Arm in shirt", "Gliding", "Leg sideways"])


if __name__ == "__main__":
    unittest.main()
