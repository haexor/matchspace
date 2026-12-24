import unittest
from unittest import mock

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import veo_ball as vb

FPS = 30.0


def at_ground(x, y):
    return mock.patch.object(vb.veo_camera, "to_ground", lambda cam, lens, px, h: (np.array([[x, y]]), None))


def hits(frames, u=500.0, v=300.0):
    """Fixed hits in the given frames: candidates per frame as [lens, u, v, confidence]."""
    n = max(frames) + 1
    out = [[] for _ in range(n)]
    for f in frames:
        out[f].append([0, u, v, 0.8])
    return out


class SplitStaticTest(unittest.TestCase):
    def test_static_spot_is_dropped_and_returned(self):
        cands = hits(range(0, 150, 10))   # 15 hits over 5 s at the same pixel
        kept, dropped, count = vb.split_static(cands, FPS)
        self.assertEqual(count, 1)
        self.assertTrue(all(not k for k in kept))
        self.assertEqual(sum(len(d) for d in dropped), 15)

    def test_short_presence_is_not_static(self):
        kept, _, count = vb.split_static(hits(range(0, 30, 5)), FPS)   # 1 s
        self.assertEqual(count, 0)
        self.assertEqual(sum(len(k) for k in kept), 6)


    def test_moving_camera_judges_the_spot_on_the_pitch(self):
        # a broadcast camera follows the ball: it stays at one pixel but moves on the pitch, so it is no fixed spot
        cands = hits(range(0, 150, 10))
        moving = lambda f, c: np.array([0.1 * f, 0.0])   # noqa: E731
        kept, _, count = vb.split_static(cands, FPS, ground_of=moving)
        self.assertEqual(count, 0)
        self.assertEqual(sum(len(k) for k in kept), 15)
        # a spare ball lying still on the pitch while the camera pans over it is one
        kept, dropped, count = vb.split_static(hits(range(0, 150, 10), u=100.0), FPS, ground_of=lambda f, c: np.array([30.0, 5.0]))
        self.assertEqual(count, 1)
        self.assertEqual(sum(len(d) for d in dropped), 15)


class RestFillTest(unittest.TestCase):
    def run_fill(self, pos, dropped, at=(10.0, -20.0)):
        pix = np.full((len(pos), 3), np.nan)
        with at_ground(*at):
            filled = vb.rest_fill(pos, pix, dropped, None, FPS)
        return filled, pix

    def test_ball_resting_after_chain_end_is_filled(self):
        n = 150
        pos = np.full((n, 2), np.nan)
        pos[:40] = (10.0, -20.0)                       # moving track ends at the resting spot
        dropped = hits(range(40, 140, 5)) + [[] for _ in range(n - 140)]
        filled, pix = self.run_fill(pos, dropped)
        self.assertGreater(filled, 90)
        self.assertEqual(tuple(pos[100]), (10.0, -20.0))
        self.assertEqual(pix[100, 0], 0)

    def test_resting_ball_before_chain_start_is_filled(self):
        n = 150
        pos = np.full((n, 2), np.nan)
        pos[100:] = (10.5, -20.2)
        dropped = hits(range(0, 100, 5)) + [[] for _ in range(n - 100)]
        filled, _ = self.run_fill(pos, dropped)
        self.assertGreater(filled, 90)
        self.assertFalse(np.isnan(pos[0, 0]))

    def test_reserve_ball_far_from_chain_is_ignored(self):
        n = 150
        pos = np.full((n, 2), np.nan)
        pos[:40] = (-5.0, -10.0)                       # track ends far away from the fixed spot
        dropped = hits(range(40, 140, 5)) + [[] for _ in range(n - 140)]
        filled, _ = self.run_fill(pos, dropped)
        self.assertEqual(filled, 0)
        self.assertTrue(np.isnan(pos[100, 0]))

    def test_static_hits_running_into_a_chain_elsewhere_are_a_reserve_ball(self):
        n = 150
        pos = np.full((n, 2), np.nan)
        pos[:40] = (10.0, -20.0)
        pos[100:] = (-6.0, 3.0)                        # track resumes at another place, the fixed hits reach up to there
        dropped = hits(range(40, 100, 5)) + [[] for _ in range(n - 100)]
        filled, _ = self.run_fill(pos, dropped)
        self.assertEqual(filled, 0)

    def test_no_chain_no_fill(self):
        pos = np.full((150, 2), np.nan)
        filled, _ = self.run_fill(pos, hits(range(0, 150, 5)))
        self.assertEqual(filled, 0)

    def test_pause_longer_than_limit_ends_rest(self):
        n = 200
        pos = np.full((n, 2), np.nan)
        pos[:20] = (10.0, -20.0)
        dropped = hits(list(range(20, 60, 5)) + list(range(150, 190, 5))) + [[] for _ in range(n - 186)]
        dropped = dropped[:n] + [[] for _ in range(max(0, n - len(dropped)))]
        filled, _ = self.run_fill(pos, dropped)
        self.assertTrue(np.isnan(pos[120, 0]))         # nothing invented in the long pause
        self.assertGreater(filled, 30)

    def test_filled_frames_do_not_overwrite_found_ball(self):
        n = 150
        pos = np.full((n, 2), np.nan)
        pos[:40] = (10.0, -20.0)
        pos[70] = (30.0, 0.0)
        dropped = hits(range(40, 140, 5)) + [[] for _ in range(n - 140)]
        self.run_fill(pos, dropped)
        self.assertEqual(tuple(pos[70]), (30.0, 0.0))


class GraphicsTest(unittest.TestCase):
    def test_hits_on_the_score_bug_are_removed_before_anything_is_judged(self):
        mask = np.zeros((100, 100), bool)
        mask[:20, :40] = True
        cands = [[[0, 10.0, 10.0, 0.9], [0, 60.0, 60.0, 0.7]], []]
        self.assertEqual(vb.without_graphics(cands, mask), [[[0, 60.0, 60.0, 0.7]], []])
        self.assertIs(vb.without_graphics(cands, None), cands)


class SpareBallTest(unittest.TestCase):
    L, W = 105.0, 68.0

    def piece(self, points):
        return [(f, np.array(p, float), 0.3, 0, 0.0, 0.0) for f, p in enumerate(points)]

    def test_still_ball_behind_the_goal_line_is_a_spare_ball(self):
        self.assertTrue(vb.spare_ball(self.piece([(53.4, 13.6), (53.5, 13.9), (53.3, 13.5), (53.4, 13.7)]), self.L, self.W))

    def test_ball_on_the_pitch_is_not(self):
        self.assertFalse(vb.spare_ball(self.piece([(42.0, -16.0), (42.1, -16.1), (42.0, -16.2)]), self.L, self.W))

    def test_moving_ball_beside_the_pitch_is_not(self):
        self.assertFalse(vb.spare_ball(self.piece([(53.4, 13.0), (54.0, 15.0), (54.5, 17.0)]), self.L, self.W))

    def test_too_few_hits_are_not_judged(self):
        self.assertFalse(vb.spare_ball(self.piece([(53.4, 13.6), (53.5, 13.9)]), self.L, self.W))

    def test_piece_partly_on_the_pitch_is_not(self):
        self.assertFalse(vb.spare_ball(self.piece([(52.6, 13.6), (52.7, 13.6), (53.4, 13.6)]), self.L, self.W))

    def test_ball_resting_in_the_net_after_a_goal_is_the_match_ball(self):
        self.assertFalse(vb.spare_ball(self.piece([(54.1, -0.4), (54.2, -0.3), (54.1, -0.5)]), self.L, self.W))


if __name__ == "__main__":
    unittest.main()
