"""Tests for tools/scene_fill.py: closing gaps, joining fragments."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import scene_fill  # noqa: E402

FPS = 25.0


def line(n, start=(0.0, 0.0), velocity=(2.0, 0.0)):
    t = np.arange(n)[:, None] / FPS
    return np.array(start) + t * np.array(velocity)


class FillXyTest(unittest.TestCase):
    def test_an_inner_gap_is_bridged_smoothly_on_a_straight_run(self):
        xy = line(100)
        gap = xy.copy()
        gap[40:60] = np.nan
        out, mask = scene_fill.fill_xy(gap, FPS, 1.5)
        self.assertTrue(mask[40:60].all() and not mask[:40].any() and not mask[60:].any())
        self.assertLess(np.abs(out - xy).max(), 0.02)                     # Hermite hits the straight path
        self.assertFalse(np.isnan(out).any())

    def test_a_gap_at_the_start_runs_out_and_never_shows_a_jump(self):
        xy = line(100)
        gap = xy.copy()
        gap[:30] = np.nan
        out, mask = scene_fill.fill_xy(gap, FPS, 1.5)
        steps = np.linalg.norm(np.diff(out, axis=0), axis=1) * FPS
        self.assertLess(steps.max(), 2.2)                                 # never faster than the edge velocity
        self.assertTrue(mask[:30].all())

    def test_a_gap_at_the_end_slows_down_to_a_stop(self):
        xy = line(100)
        gap = xy.copy()
        gap[60:] = np.nan
        out, _ = scene_fill.fill_xy(gap, FPS, 0.5)
        self.assertLess(np.linalg.norm(out[-1] - out[-2]) * FPS, 0.15)    # almost at a standstill (remainder after 1.6 s at tau 0.5 s: 0.08 m/s)
        self.assertLess(np.linalg.norm(out[-1] - xy[59]), 2.0 * 0.5 + 0.1)   # at most v * tau further

    def test_an_absurd_connection_is_made_straight_not_curved(self):
        xy = np.array([[0.0, 0.0]] * 20 + [[np.nan, np.nan]] * 10 + [[50.0, 0.0]] * 20)
        out, _ = scene_fill.fill_xy(xy, FPS, 1.5)
        self.assertTrue((np.diff(out[19:31, 0]) >= 0).all())              # monotonic, no overshoot


class MergeTest(unittest.TestCase):
    def test_a_fragment_inside_a_gap_is_merged_into_the_longer_track(self):
        a, b = line(100), line(100)
        a[40:60] = np.nan
        b[:40] = np.nan
        b[60:] = np.nan                                                   # b lies exactly in the gap of a
        pos = np.stack([a, b], axis=1)
        merges = scene_fill.merge_fragments(pos, ["own", "own"], FPS)
        self.assertEqual(len(merges), 1)
        self.assertFalse(np.isnan(pos[:, 0]).any())
        self.assertTrue(np.isnan(pos[:, 1]).all())

    def test_fragments_of_different_teams_stay_separate(self):
        a, b = line(100), line(100)
        a[40:60] = np.nan
        b[:40] = np.nan
        b[60:] = np.nan
        pos = np.stack([a, b], axis=1)
        self.assertEqual(scene_fill.merge_fragments(pos, ["own", "opponent"], FPS), [])

    def test_a_far_away_fragment_is_not_merged(self):
        a, b = line(100), line(100, start=(40.0, 30.0))
        a[40:60] = np.nan
        b[:40] = np.nan
        b[60:] = np.nan
        pos = np.stack([a, b], axis=1)
        self.assertEqual(scene_fill.merge_fragments(pos, ["own", "own"], FPS), [])

    def test_a_handover_with_overlap_blends_without_a_jump(self):
        a, b = line(100), line(100, start=(0.0, 1.5))
        a[70:] = np.nan                                                   # a ends, b starts at 50 and runs on, 1.5 m alongside
        b[:50] = np.nan
        pos = np.stack([a, b], axis=1)
        scene_fill.merge_fragments(pos, ["own", "own"], FPS)
        steps = np.linalg.norm(np.diff(pos[:, 0], axis=0), axis=1) * FPS
        self.assertFalse(np.isnan(pos[50:, 0]).any())
        self.assertLess(steps.max(), 3.0)                                 # no jump at the handover


class PanningCameraTest(unittest.TestCase):
    def test_a_track_that_lost_its_player_is_cut_and_joined_with_the_one_that_goes_on(self):
        a, b = line(200), line(200)
        a[100:] = np.nan
        a[150:155] = (30.0, 9.0)                                          # later boxes on someone else
        b[:104] = np.nan
        pos = np.stack([a, b], axis=1)
        self.assertEqual(scene_fill.cut_lost_ends(pos, ["own", "own"], FPS), [(0, 100)])
        self.assertEqual(len(scene_fill.merge_fragments(pos, ["own", "own"], FPS)), 1)

    def test_a_teammate_who_was_there_beside_it_is_no_successor(self):
        a, b = line(200), line(200, start=(0.0, 4.0))
        a[100:] = np.nan
        a[150:155] = (30.0, 9.0)
        b[:60] = np.nan                                                   # 4 m beside a for 40 frames: someone else
        self.assertEqual(scene_fill.cut_lost_ends(np.stack([a, b], axis=1), ["own", "own"], FPS), [])

    def test_an_inexact_handover_joins_only_with_the_wider_reach(self):
        a, b = line(200), line(200, start=(0.0, 1.9))
        a[100:] = np.nan
        b[:100] = np.nan
        self.assertEqual(scene_fill.merge_fragments(np.stack([a, b], axis=1), ["own", "own"], FPS), [])
        self.assertEqual(len(scene_fill.merge_fragments(np.stack([a, b], axis=1), ["own", "own"], FPS, scene_fill.DUPLICATE_DIST)), 1)

    def test_a_track_with_a_gap_but_no_successor_is_not_cut(self):
        a, b = line(200), line(200, start=(40.0, 30.0))
        a[100:190] = np.nan
        b[:104] = np.nan
        self.assertEqual(scene_fill.cut_lost_ends(np.stack([a, b], axis=1), ["own", "own"], FPS), [])

    def test_a_player_briefly_in_the_picture_stays_a_second_box_does_not(self):
        a, edge, double = line(300), line(300, start=(20.0, 5.0)), line(300, start=(0.5, 0.5))
        edge[40:] = np.nan
        double[40:] = np.nan
        pos = np.stack([a, edge, double], axis=1)
        self.assertTrue(scene_fill.is_visit(pos, 1, ["own"] * 3, FPS))
        self.assertFalse(scene_fill.is_visit(pos, 2, ["own"] * 3, FPS))
        edge[20:] = np.nan
        self.assertFalse(scene_fill.is_visit(np.stack([a, edge], axis=1), 1, ["own"] * 2, FPS))

    def test_an_eleventh_outfield_player_is_someone_who_came_back(self):
        full = [line(200, start=(0.0, 4.0 * k)) for k in range(9)]
        left, back = line(200, start=(-20.0, 0.0)), line(200, start=(-20.0, 1.0))
        left[50:] = np.nan
        back[:150] = np.nan
        pos = np.stack([*full, left, back], axis=1)
        none = [False] * 11
        self.assertEqual(scene_fill.join_returning(pos.copy(), ["own"] * 11, [True] + [False] * 10, FPS), [])
        joined = scene_fill.join_returning(pos, ["own"] * 11, none, FPS)
        self.assertEqual([sorted(j[:2]) for j in joined], [[9, 10]])
        self.assertTrue(np.isnan(pos[:, joined[0][1]]).all())


if __name__ == "__main__":
    unittest.main()
