import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import player_spacing as ps
from synth_poses import I, NAMES

T = 120


def standing():
    """Upright pose (20, 3), arms down, looking along +x, relative to the player's place on the ground."""
    up = {"pelvis": (0, 0, .95), "neck": (0, 0, 1.5), "head": (0, 0, 1.68), "nose": (.1, 0, 1.68)}
    for s, y in (("l", 1), ("r", -1)):
        up.update({s + "Shoulder": (0, .18 * y, 1.45), s + "Elbow": (0, .22 * y, 1.17), s + "Wrist": (.05, .23 * y, .92), s + "Hip": (0, .1 * y, .93),
                   s + "Knee": (0, .1 * y, .5), s + "Ankle": (0, .1 * y, .08), s + "Heel": (-.05, .1 * y, .03), s + "Toe": (.15, .1 * y, .02)})
    return np.array([up[n] for n in NAMES], float)


POSE = standing()


def run(a, b, pose_b=None):
    xy = np.stack([a, b], axis=1).astype(float)
    poses = [POSE, POSE if pose_b is None else pose_b]
    joints = lambda frames, p: np.repeat(poses[p][None], len(frames), axis=0)  # noqa: E731
    present = np.ones(xy.shape[:2], bool)
    shift, moved = ps.separate(xy, joints, present)
    return xy, shift, moved, ps.count(xy + shift, joints, present)


def place(x, y):
    return np.stack([np.broadcast_to(x, T), np.broadcast_to(y, T)], axis=1).astype(float)


class SeparateTest(unittest.TestCase):
    def test_players_who_do_not_touch_stay_where_they_are(self):
        _, shift, moved, _ = run(place(0, 0), place(0, .8))
        self.assertEqual(moved, [])
        self.assertEqual(float(np.abs(shift).max()), 0.0)

    def test_two_players_on_the_same_spot_come_apart(self):
        _, _, moved, (left, _) = run(place(0, 0), place(0, 0))
        self.assertEqual((len(moved), left), (1, 0))

    def test_both_give_way_equally(self):
        _, shift, _, _ = run(place(0, 0), place(0, .1))
        np.testing.assert_allclose(shift[:, 0], -shift[:, 1], atol=1e-9)

    def test_players_running_through_each_other_pass_side_by_side_without_a_jump(self):
        x = np.linspace(-6, 6, T)
        xy, shift, _, (left, _) = run(place(x, 0), place(-x, .02))
        self.assertEqual(left, 0)
        self.assertLess(float(np.linalg.norm(np.diff(shift, axis=0), axis=2).max()), .06)
        np.testing.assert_allclose(shift[[0, -1]], 0, atol=.01)          # they start and end where the video saw them

    def test_a_hand_on_the_other_player_is_allowed(self):
        grip = POSE.copy()
        grip[I["lWrist"]] = (0, -.55, 1.2)         # reaches into the shirt of the player beside
        grip[I["lElbow"]] = (.25, -.3, 1.2)
        _, _, moved, _ = run(place(0, 0), place(0, .62), grip)
        self.assertEqual(moved, [])

    def test_a_player_in_the_air_above_a_lying_one_is_not_moved(self):
        lying = POSE[:, [2, 1, 0]] * [1, 1, .1] + [-.9, 0, .1]
        jump = POSE + [0, 0, .7]
        frames = np.arange(3)
        gap = ps.clearance(np.repeat(lying[None], 3, 0), np.repeat(jump[None], 3, 0), np.zeros((len(frames), 2)))
        self.assertTrue((gap > 0).all())

    def test_a_gap_in_one_track_is_no_error(self):
        b = place(0, .05)
        b[50:60] = np.nan
        xy = np.stack([place(0, 0), b], axis=1)
        joints = lambda frames, p: np.repeat(POSE[None], len(frames), axis=0)  # noqa: E731
        shift, _ = ps.separate(xy, joints, np.isfinite(xy[..., 0]))
        self.assertTrue(np.isfinite(shift).all())
        self.assertEqual(ps.count(xy + shift, joints, np.isfinite(xy[..., 0]))[0], 0)


    def test_nobody_jumps_when_the_other_player_appears_in_the_middle_of_the_contact(self):
        b = place(0, .05)
        b[:60] = np.nan
        xy = np.stack([place(0, 0), b], axis=1)
        joints = lambda frames, p: np.repeat(POSE[None], len(frames), axis=0)  # noqa: E731
        shift, _ = ps.separate(xy, joints, np.isfinite(xy[..., 0]))
        self.assertLess(float(np.linalg.norm(np.diff(shift[:, 0], axis=0), axis=1).max()), .04)
        self.assertEqual(ps.count(xy + shift, joints, np.isfinite(xy[..., 0]))[0], 0)


class MatchTest(unittest.TestCase):
    def test_a_long_match_in_parts_gives_the_same_result(self):
        n = 5 * ps.SLAB
        xy = np.zeros((n, 2, 2))
        xy[:, 1, 1] = 3 - 2.9 * np.exp(-((np.arange(n) % 1100 - 550) / 60.0) ** 2)      # meet again and again
        joints = lambda frames, p: np.repeat(POSE[None], len(frames), axis=0)  # noqa: E731
        present = np.ones((n, 2), bool)
        self.assertGreater(len(ps.calm_cuts(xy, present, ps.SLAB)), 2)
        whole, one = ps.separate(xy, joints, present)
        parts, many = ps.separate_all(xy, joints, present)
        self.assertEqual(sorted(one), sorted(many))
        np.testing.assert_allclose(whole, parts, atol=.002)


class SceneTest(unittest.TestCase):
    def scene(self, folder):
        raw = np.zeros((T, 3, 3), "<i2")
        raw[:, 1, 1] = 5                      # 5 cm beside each other
        raw[:, 2, :2] = (30, 5)               # the ball at the foot
        raw.tofile(folder / "tracks.bin")
        (folder / "poses").mkdir()
        np.round(np.broadcast_to(POSE, (T, 2, 20, 3)) * 1000).astype("<i2").tofile(folder / "poses" / "000.bin")
        meta = {"frames": T, "fps": 25, "entities": [{"id": "a", "kind": "player"}, {"id": "b", "kind": "player"}, {"id": "ball", "kind": "ball"}],
                "tracks": {"file": "tracks.bin", "scale": .01, "missing": -32768},
                "poses": {"path": "poses/{chunk}.bin", "chunkFrames": T, "chunks": 1, "scale": .001, "missing": -32768, "skeleton": {"joints": NAMES}}}
        (folder / "meta.json").write_text(json.dumps(meta))

    def test_the_scene_is_corrected_once_and_then_stays(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.scene(folder)
            self.assertEqual(ps.space_players(folder, check=True)["insideBefore"], T)
            self.assertEqual(ps.space_players(folder)["insideAfter"], 0)
            first = (folder / "tracks.bin").read_bytes()
            ball = np.frombuffer(first, "<i2").reshape(T, 3, 3)[:, 2]
            self.assertTrue((ball[:, 1] != 5).any())                      # the ball moved along
            self.assertEqual(json.loads((folder / "meta.json").read_text())["spacing"]["pairs"][0][:2], ["a", "b"])
            ps.space_players(folder)
            self.assertEqual((folder / "tracks.bin").read_bytes(), first)


if __name__ == "__main__":
    unittest.main()
