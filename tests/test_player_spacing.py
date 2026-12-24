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


class PartlyPosedTest(unittest.TestCase):
    def test_the_shift_runs_out_where_the_path_goes_on_without_a_pose(self):
        xy = np.stack([place(0, 0), place(0, .1)], axis=1)
        present = np.ones(xy.shape[:2], bool)
        present[T // 2:] = False                                          # posed only up to here
        joints = lambda frames, p: np.repeat(POSE[None], len(frames), axis=0)  # noqa: E731
        shift, _ = ps.separate(xy, joints, present)
        steps = np.abs(np.diff(shift, axis=0)).max()
        self.assertGreater(float(np.abs(shift[T // 2 - 1]).max()), .05)
        self.assertLess(float(steps), .05)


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

    def test_lying_players_more_than_a_metre_apart_come_apart_too(self):
        lying = POSE[:, [2, 1, 0]] - [.95, 0, 0] + [0, 0, .15]           # on the ground, the head 0.73 m from the pelvis along +x
        poses = [lying, lying * [-1, 1, 1]]                             # head to head
        joints = lambda frames, p: np.repeat(poses[p][None], len(frames), axis=0)  # noqa: E731
        xy = np.stack([place(0, 0), place(1.4, 0)], axis=1)
        present = np.ones((T, 2), bool)
        self.assertEqual(ps.count(xy, joints, present)[0], T)
        shift, _ = ps.separate(xy, joints, present)
        self.assertEqual(ps.count(xy + shift, joints, present)[0], 0)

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
        self.assertGreater(len(ps.calm_cuts(xy, present, ps.reaches(joints, present), ps.SLAB)), 2)
        whole, one = ps.separate(xy, joints, present)
        parts, many = ps.separate_all(xy, joints, present)
        self.assertEqual(sorted(one), sorted(many))
        np.testing.assert_allclose(whole, parts, atol=.002)

    def test_a_match_is_not_split_while_two_players_touch(self):
        n = 3 * ps.SLAB
        xy = np.zeros((n, 2, 2))
        xy[:, 1, 1] = 3
        xy[ps.SLAB - 200:ps.SLAB + 200, 1, 1] = .505                    # shoulder in shoulder where the first cut would be
        joints = lambda frames, p: np.repeat(POSE[None], len(frames), axis=0)  # noqa: E731
        present = np.ones((n, 2), bool)
        cuts = ps.calm_cuts(xy, present, ps.reaches(joints, present), ps.SLAB)
        self.assertGreater(len(cuts), 2)
        self.assertFalse([c for c in cuts if abs(c - ps.SLAB) <= 200 + ps.MARGIN])


class BallTest(unittest.TestCase):
    XY = np.stack([place(0, -.1), place(0, .1)], axis=1)
    SHIFT = np.stack([place(0, -.25), place(0, .25)], axis=1)

    def test_the_ball_does_not_jump_when_the_other_player_becomes_the_nearest(self):
        along = ps.ball_shift(self.XY, place(.3, np.linspace(-.3, .3, T)), self.SHIFT, np.zeros((T, 2)))
        self.assertLess(along[0, 1], 0)
        self.assertGreater(along[-1, 1], 0)
        self.assertLess(float(np.abs(np.diff(along, axis=0)).max()), .02)

    def test_a_held_ball_follows_its_holder_even_if_the_opponent_is_nearer(self):
        holder = np.zeros((T, 2))
        holder[40:80, 0] = 1
        along = ps.ball_shift(self.XY, place(0, .4), self.SHIFT, holder)
        np.testing.assert_allclose(along[40:80], self.SHIFT[40:80, 0])
        self.assertGreater(along[0, 1], 0)                              # free again: with the nearest player
        self.assertLess(float(np.abs(np.diff(along, axis=0)).max()), .04)

    def test_the_ball_stays_with_its_holder_until_the_next_one_takes_it(self):
        holder = np.zeros((T, 2))
        holder[:60, 0] = holder[60:, 1] = 1
        along = ps.ball_shift(self.XY, place(0, 0), self.SHIFT, holder)
        np.testing.assert_allclose(along[:60], self.SHIFT[:60, 0])
        np.testing.assert_allclose(along[60:], self.SHIFT[60:, 1])

    def test_a_ball_far_from_everybody_stays(self):
        self.assertEqual(float(np.abs(ps.ball_shift(self.XY, place(5, 5), self.SHIFT, np.zeros((T, 2)))).max()), 0)


class SceneTest(unittest.TestCase):
    def scene(self, folder, ball=(30, 5), **extra):
        raw = np.zeros((T, 3, 3), "<i2")
        raw[:, 1, 1] = 5                      # 5 cm beside each other
        raw[:, 2, :2] = ball                  # cm
        raw.tofile(folder / "tracks.bin")
        (folder / "poses").mkdir()
        np.round(np.broadcast_to(POSE, (T, 2, 20, 3)) * 1000).astype("<i2").tofile(folder / "poses" / "000.bin")
        meta = {"frames": T, "fps": 25, "entities": [{"id": "a", "kind": "player"}, {"id": "b", "kind": "player"}, {"id": "ball", "kind": "ball"}],
                "tracks": {"file": "tracks.bin", "scale": .01, "missing": -32768},
                "poses": {"path": "poses/{chunk}.bin", "chunkFrames": T, "chunks": 1, "scale": .001, "missing": -32768, "skeleton": {"joints": NAMES}}, **extra}
        (folder / "meta.json").write_text(json.dumps(meta))

    def test_the_scene_is_corrected_once_and_then_stays(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.scene(folder, ball=(0, 40))
            self.assertEqual(ps.space_players(folder, check=True)["insideBefore"], T)
            self.assertEqual(ps.space_players(folder)["insideAfter"], 0)
            first = (folder / "tracks.bin").read_bytes()
            ball = np.frombuffer(first, "<i2").reshape(T, 3, 3)[:, 2]
            self.assertTrue((ball[:, 1] != 40).any())                      # the ball moved along
            self.assertEqual(json.loads((folder / "meta.json").read_text())["spacing"]["pairs"][0][:2], ["a", "b"])
            ps.space_players(folder)
            self.assertEqual((folder / "tracks.bin").read_bytes(), first)

    def test_the_held_ball_of_a_scene_goes_with_its_holder(self):
        run = {"fromFrame": 0, "toFrame": T, "player": "a"}
        for extra, held in (({"ballHeld": [run]}, None), ({}, [run])):
            with self.subTest(held=held), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                self.scene(folder, ball=(0, 40), **extra)               # b stands nearer to it
                ps.space_players(folder, held=held)
                raw = np.fromfile(folder / "tracks.bin", "<i2").reshape(T, 3, 3)
                np.testing.assert_allclose(raw[:, 2, :2] - [0, 40], raw[:, 0, :2], atol=1)

    def test_a_removed_player_does_not_hold_the_ball_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.scene(folder, ball=(0, 40))
            meta = json.loads((folder / "meta.json").read_text())
            meta["entities"].insert(2, {"id": "gone", "kind": "player"})
            (folder / "meta.json").write_text(json.dumps(meta))
            raw = np.fromfile(folder / "tracks.bin", "<i2").reshape(T, 3, 3)
            np.insert(raw, 2, -32768, axis=1).tofile(folder / "tracks.bin")
            poses = np.fromfile(folder / "poses" / "000.bin", "<i2").reshape(T, 2, 20, 3)
            np.insert(poses, 2, -32768, axis=1).tofile(folder / "poses" / "000.bin")
            ps.space_players(folder, held=[{"fromFrame": 0, "toFrame": T, "player": "gone"}])
            self.assertTrue((np.fromfile(folder / "tracks.bin", "<i2").reshape(T, 4, 3)[:, 3, 1] > 40).all())

    def test_a_held_ball_does_not_leave_a_holder_at_the_end_of_the_value_range(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.scene(folder)
            raw = np.fromfile(folder / "tracks.bin", "<i2").reshape(T, 3, 3)
            raw[:, :, 1] = (32760, 32765, 32700)
            raw.tofile(folder / "tracks.bin")
            ps.space_players(folder, held=[{"fromFrame": 0, "toFrame": T, "player": "b"}])
            after = np.fromfile(folder / "tracks.bin", "<i2").reshape(T, 3, 3)
            self.assertEqual(int(after[:, 1, 1].max()), 32767)
            np.testing.assert_array_equal(after[:, 1, 1] - after[:, 2, 1], 65)

    def test_a_scene_of_one_frame_is_corrected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.scene(folder)
            meta = json.loads((folder / "meta.json").read_text())
            meta["frames"] = 1
            (folder / "meta.json").write_text(json.dumps(meta))
            for name, size in (("tracks.bin", 9), ("poses/000.bin", 120)):
                np.fromfile(folder / name, "<i2")[:size].tofile(folder / name)
            self.assertEqual(ps.space_players(folder)["insideAfter"], 0)

    def test_contacts_of_a_finished_scene_follow_the_moved_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            # the ball is just out of reach of b, who gives way towards it
            self.scene(folder, ball=(0, 160), ballContacts=[{"frame": 60, "player": None}])
            ps.space_players(folder)
            self.assertEqual(json.loads((folder / "meta.json").read_text())["ballContacts"], [{"frame": 60, "player": "b"}])

    def test_what_the_move_did_not_change_keeps_its_stored_value(self):
        quality = {"leadHeightPx": 100.0, "minPx": 80.0, "near": True, "ballJumps": 0, "ok": True}
        contacts = [{"frame": 60, "player": None}]                     # b is the nearest before and after: the stored value has another reason
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.scene(folder, ball=(0, 100), ballContacts=contacts, quality=quality)
            raw = np.fromfile(folder / "tracks.bin", "<i2").reshape(T, 3, 3)
            raw[100:, 2, 0] = 2000                                      # a jump the stored paths have anyway
            raw.tofile(folder / "tracks.bin")
            self.assertGreater(ps.space_players(folder)["largestShift"], 0)
            meta = json.loads((folder / "meta.json").read_text())
            self.assertEqual((meta["ballContacts"], meta["quality"]), (contacts, quality))

    def test_a_ball_jump_caused_by_the_move_is_counted(self):
        meta = {"fps": 25, "entities": [{"id": "ball", "kind": "ball"}], "quality": {"near": True, "ballJumps": 0, "ok": True}}
        before = np.zeros((4, 1, 2))
        after = before.copy()
        after[2:] = 3
        ps.refresh_derived(meta, before, after)
        self.assertEqual(meta["quality"], {"near": True, "ballJumps": 1, "ok": False})

    def test_a_ball_at_the_end_of_the_value_range_does_not_wrap_around(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.scene(folder)
            raw = np.fromfile(folder / "tracks.bin", "<i2").reshape(T, 3, 3)
            raw[:, :, 1] = (32715, 32720, 32765)
            raw.tofile(folder / "tracks.bin")
            ps.space_players(folder)
            self.assertGreater(int(np.fromfile(folder / "tracks.bin", "<i2").reshape(T, 3, 3)[:, 2, 1].min()), 32000)


if __name__ == "__main__":
    unittest.main()
