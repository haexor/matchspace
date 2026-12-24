import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import own_scene


class AttachBallTest(unittest.TestCase):
    def test_ball_in_reach_is_pulled_toward_the_toe(self):
        T = 40
        feet = np.zeros((T, 1, 2))
        ball = np.tile([0.5, 0.0], (T, 1))           # 0.5 m in front of the toe, within BALL_REACH
        mid = np.linalg.norm(own_scene.attach_ball(ball, feet, 25)[T // 2])
        self.assertLess(mid, 0.45)
        self.assertGreater(mid, own_scene.BALL_AT_FOOT)

    def test_ball_near_the_toe_ends_at_contact_distance(self):
        T = 40
        feet = np.zeros((T, 1, 2))
        ball = np.tile([0.2, 0.0], (T, 1))
        mid = np.linalg.norm(own_scene.attach_ball(ball, feet, 25)[T // 2])
        self.assertAlmostEqual(mid, own_scene.BALL_AT_FOOT, delta=0.02)

    def test_ball_out_of_reach_stays(self):
        T = 40
        feet = np.zeros((T, 1, 2))
        ball = np.tile([own_scene.BALL_REACH + 0.5, 0.0], (T, 1))
        np.testing.assert_allclose(own_scene.attach_ball(ball, feet, 25), ball)

    def test_a_scene_of_a_few_frames_keeps_its_length(self):
        feet = np.zeros((3, 1, 2))
        ball = np.tile([0.2, 0.0], (3, 1))
        self.assertEqual(own_scene.attach_ball(ball, feet, 25).shape, (3, 2))

    def test_no_feet_leaves_ball(self):
        feet = np.full((10, 2, 2), np.nan)
        ball = np.tile([1.0, 2.0], (10, 1))
        np.testing.assert_allclose(own_scene.attach_ball(ball, feet, 25), ball)


class OwnBallTest(unittest.TestCase):
    def test_short_gap_is_bridged_straight(self):
        track = np.array([[0.0, 0.0], [np.nan, np.nan], [np.nan, np.nan], [3.0, 0.0]])
        filled = own_scene.own_ball(track, max_gap=5)
        np.testing.assert_allclose(filled[:, 0], [0, 1, 2, 3])

    def test_long_gap_holds_last_then_next(self):
        track = np.full((12, 2), np.nan)
        track[0], track[11] = [0.0, 0.0], [11.0, 0.0]
        filled = own_scene.own_ball(track, max_gap=3)
        np.testing.assert_allclose(filled[1:6, 0], 0.0)
        np.testing.assert_allclose(filled[6:11, 0], 11.0)

    def test_edges_hold_nearest(self):
        track = np.full((6, 2), np.nan)
        track[2], track[3] = [2.0, 1.0], [3.0, 1.0]
        filled = own_scene.own_ball(track, max_gap=10)
        np.testing.assert_allclose(filled[:2, 0], 2.0)
        np.testing.assert_allclose(filled[4:, 0], 3.0)

    def test_nothing_found_stays_nan(self):
        track = np.full((5, 2), np.nan)
        self.assertTrue(np.isnan(own_scene.own_ball(track, 3)).all())


class DropSamePlaceTest(unittest.TestCase):
    def test_shorter_duplicate_gives_way(self):
        n = 3
        long_rows = np.zeros((n, 9))
        short_rows = np.zeros((n, 9))
        short_rows[0] = np.nan
        obs = {("own", 1001): long_rows, ("own", 1002): short_rows}
        where = [{("own", 1001): np.array([0.0, 0.0]), ("own", 1002): np.array([0.2, 0.0])} for _ in range(n)]
        removed = own_scene.drop_same_place(obs, where)
        self.assertEqual(removed, 3)
        self.assertTrue(all(("own", 1002) not in w for w in where))

    def test_other_team_is_kept(self):
        obs = {("own", 1001): np.zeros((1, 9)), ("opponent", 1001): np.zeros((1, 9))}
        where = [{("own", 1001): np.zeros(2), ("opponent", 1001): np.zeros(2)}]
        self.assertEqual(own_scene.drop_same_place(obs, where), 0)


class PlayerEntityTest(unittest.TestCase):
    def test_known_number(self):
        self.assertEqual(own_scene.player_entity(("own", 15), False, 1),
                         {"id": "own-15", "kind": "player", "team": "own", "number": 15})

    def test_unknown_number_keeps_track_name(self):
        e = own_scene.player_entity(("own", own_scene.OWN_ID + 4), False, 4)
        self.assertEqual(e, {"id": "own-1004", "kind": "player", "team": "own", "label": "T4"})

    def test_unknown_keeper(self):
        e = own_scene.player_entity(("own", own_scene.OWN_ID + 1), True, 1)
        self.assertEqual((e["label"], e["role"]), ("GK", "goalkeeper"))
        self.assertNotIn("number", e)

    def test_ids_round_trip_without_overlap(self):
        ids = {own_scene.player_entity(("own", k), False, 1)["id"] for k in list(range(1, 100)) + [own_scene.OWN_ID + j for j in range(1, 60)]}
        self.assertEqual(len(ids), 99 + 59)
        for i in ids:
            self.assertIn(int(i.rsplit("-", 1)[1]), list(range(1, 100)) + list(range(own_scene.OWN_ID + 1, own_scene.OWN_ID + 60)))

    def test_no_image_data(self):
        e = own_scene.player_entity(("opponent", 7), False, 2)
        self.assertTrue(set(e) <= {"id", "kind", "team", "number", "label", "role"})


class MajorityColourTest(unittest.TestCase):
    def row(self, colour):
        return np.array([0.0, 0.0, colour, 0, 0, 0, 1, 1, 0])

    def test_a_goalkeeper_with_a_few_team_coloured_boxes_stays_unknown(self):
        frames = {f: self.row(-1) for f in range(30)} | {30: self.row(1), 31: self.row(1)}
        self.assertEqual(own_scene.majority_colour(frames), -1)

    def test_a_player_keeps_his_team(self):
        frames = {f: self.row(1) for f in range(20)} | {f: self.row(-1) for f in range(20, 26)} | {26: None}
        self.assertEqual(own_scene.majority_colour(frames), 1)
        self.assertEqual(own_scene.majority_colour({}), -1)

    def test_striped_kit_mostly_in_the_mixed_cluster_keeps_its_team(self):
        frames = {f: self.row(-1) for f in range(153)} | {f: self.row(1) for f in range(153, 276)}   # 45 % team colour
        self.assertEqual(own_scene.majority_colour(frames), 1)



class JoinKeeperTest(unittest.TestCase):
    """A dive ends the goalkeeper's track; the next piece of unknown colour close by continues it."""
    def track(self, first, last, x, colour=-1):
        return {"colour": colour, "frames": {f: np.array([x, 0.0, colour]) for f in range(first, last + 1)}}

    def test_short_piece_after_the_dive_continues_the_keeper(self):
        out = own_scene.join_keeper([self.track(0, 166, 47.0), self.track(173, 268, 48.0)], 25)
        self.assertEqual(len(out), 1)
        self.assertEqual((min(out[0]["frames"]), max(out[0]["frames"])), (0, 268))

    def test_piece_before_the_keeper_is_joined_too(self):
        self.assertEqual(len(own_scene.join_keeper([self.track(0, 40, 47.0), self.track(50, 250, 47.5)], 25)), 1)

    def test_someone_else_stays_separate(self):
        keeper = self.track(0, 166, 47.0)
        for other in (self.track(173, 268, 30.0), self.track(100, 268, 47.0), self.track(173, 268, 47.0, colour=0),
                      self.track(260, 330, 47.0)):          # out of reach, at the same time, a team's shirt, too late
            self.assertEqual(len(own_scene.join_keeper([keeper, other], 25)), 2)

    def test_two_short_pieces_make_no_goalkeeper(self):
        self.assertEqual(len(own_scene.join_keeper([self.track(0, 60, 47.0), self.track(65, 120, 47.0)], 25)), 2)

    def test_someone_beside_the_pitch_is_no_part_of_the_goalkeeper(self):
        keeper, coach = self.track(0, 300, 45.0), self.track(305, 400, 45.0)
        for track, y in ((keeper, 30.0), (coach, 36.0)):
            track["frames"] = {f: (x, y, -1) for f, (x, *_) in track["frames"].items()}
        self.assertEqual(len(own_scene.join_keeper([keeper, coach], 25, (105.0, 68.0))), 2)

    def test_the_goalkeeper_in_his_net_still_joins(self):
        tracks = [self.track(0, 300, 52.0), self.track(305, 400, 53.0)]   # behind the goal line
        self.assertEqual(len(own_scene.join_keeper(tracks, 25, (105.0, 68.0))), 1)


class IdentityFileTest(unittest.TestCase):
    """{det}.identity.json: which detection belongs to which player (specs/003-own-reference/data-model.md)."""

    def row(self, lens, box):
        return np.array([1.0, 2.0, 0, lens, 10, 20, 30, 80, box], float)

    def players(self):
        return {"own-7": ("own", False, 7, {f: self.row(0, 3) for f in (5, 3, 4)}),
                "opponent-1001": ("opponent", True, None, {f: self.row(1, 0) for f in range(2)})}

    def write(self, players, events=()):
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scene.det.json.identity.json"
            own_scene.write_identity(path, players, list(events), {"own-7": [[7, 0.98], [1, 0.01]]}, 29.97)
            return json.loads(path.read_text())

    def test_form(self):
        data = self.write(self.players(), [{"kind": "split", "frame": 4, "reason": "colour", "detections": [[3, 0, 3], [4, 0, 3]]}])
        self.assertEqual(set(data), {"fps", "players", "events", "numbers", "stamp"})
        p = data["players"]["own-7"]
        self.assertEqual((p["team"], p["keeper"], p["number"]), ("own", False, 7))
        self.assertEqual(p["detections"], [[3, 0, 3], [4, 0, 3], [5, 0, 3]])
        self.assertTrue(data["players"]["opponent-1001"]["keeper"])
        self.assertEqual(data["events"][0]["players"], ["own-7", "own-7"])
        self.assertEqual(data["numbers"]["own-7"][0], [7, 0.98])

    def test_no_positions_or_images(self):
        text = str(self.write(self.players()))
        self.assertNotIn("2.0", text)   # no ground positions

    def test_stamp_follows_detections(self):
        a = self.write(self.players())["stamp"]
        self.assertEqual(a, self.write(self.players())["stamp"])
        changed = self.players()
        changed["own-7"][3][6] = self.row(0, 4)
        self.assertNotEqual(a, self.write(changed)["stamp"])


class AttachActiveTest(unittest.TestCase):
    def test_the_pull_stays_inside_the_active_window_plus_the_smoothing_reach(self):
        T = 40
        feet = np.zeros((T, 1, 2))
        ball = np.tile([0.5, 0.0], (T, 1))
        active = np.zeros(T, bool)
        active[18:23] = True
        out = own_scene.attach_ball(ball, feet, 25, active)
        pulled = np.linalg.norm(out - ball, axis=1) > 1e-9
        self.assertLess(np.linalg.norm(out[20]), 0.5)
        # the shift is smoothed over a 5-frame kernel (reach 2 frames), so it spills just beside the window and no further
        self.assertTrue(pulled[16:25].all())
        self.assertFalse(pulled[:16].any() or pulled[25:].any())
        np.testing.assert_allclose(out[5], ball[5])
        np.testing.assert_allclose(out[35], ball[35])

    def test_none_means_everywhere(self):
        T = 40
        feet = np.zeros((T, 1, 2))
        ball = np.tile([0.5, 0.0], (T, 1))
        np.testing.assert_allclose(own_scene.attach_ball(ball, feet, 25, None), own_scene.attach_ball(ball, feet, 25))


class AttachLimitTest(unittest.TestCase):
    EYE = np.array([0.0, -30.0])

    def scene(self, ball, toe):
        T = 12
        feet = np.full((T, 1, 2), np.nan)
        feet[:] = toe
        return np.tile(ball, (T, 1)), feet

    def test_lateral_pull_is_small(self):
        ball, feet = self.scene([0.0, 0.0], [0.6, 0.0])         # foot 0.6 m across the viewing direction (y)
        out = own_scene.attach_ball(ball, feet, 25, None, eye=self.EYE)
        self.assertLessEqual(abs(out[6, 0] - ball[6, 0]), own_scene.MAX_LATERAL + 1e-6)

    def test_radial_pull_may_be_larger(self):
        ball, feet = self.scene([0.0, 0.0], [0.0, 0.5])         # foot 0.5 m further back in the viewing direction
        free = own_scene.attach_ball(ball, feet, 25, None)
        out = own_scene.attach_ball(ball, feet, 25, None, eye=self.EYE)
        self.assertGreater(out[6, 1], 0.1)
        self.assertLessEqual(out[6, 1], free[6, 1] + 1e-6)

    def test_without_eye_nothing_changes(self):
        ball, feet = self.scene([0.0, 0.0], [0.6, 0.0])
        a = own_scene.attach_ball(ball, feet, 25, None)
        self.assertGreater(abs(a[6, 0]), own_scene.MAX_LATERAL)

if __name__ == "__main__":
    unittest.main()
