"""Tests für tools/scene_fill.py: Lücken schließen, Bruchstücke verbinden."""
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
        self.assertLess(np.abs(out - xy).max(), 0.02)                     # Hermite trifft die gerade Bahn
        self.assertFalse(np.isnan(out).any())

    def test_a_gap_at_the_start_runs_out_and_never_shows_a_jump(self):
        xy = line(100)
        gap = xy.copy()
        gap[:30] = np.nan
        out, mask = scene_fill.fill_xy(gap, FPS, 1.5)
        steps = np.linalg.norm(np.diff(out, axis=0), axis=1) * FPS
        self.assertLess(steps.max(), 2.2)                                 # nie schneller als die Randgeschwindigkeit
        self.assertTrue(mask[:30].all())

    def test_a_gap_at_the_end_slows_down_to_a_stop(self):
        xy = line(100)
        gap = xy.copy()
        gap[60:] = np.nan
        out, _ = scene_fill.fill_xy(gap, FPS, 0.5)
        self.assertLess(np.linalg.norm(out[-1] - out[-2]) * FPS, 0.15)    # fast im Stand (Rest nach 1,6 s bei tau 0,5 s: 0,08 m/s)
        self.assertLess(np.linalg.norm(out[-1] - xy[59]), 2.0 * 0.5 + 0.1)   # höchstens v * tau weiter

    def test_an_absurd_connection_is_made_straight_not_curved(self):
        xy = np.array([[0.0, 0.0]] * 20 + [[np.nan, np.nan]] * 10 + [[50.0, 0.0]] * 20)
        out, _ = scene_fill.fill_xy(xy, FPS, 1.5)
        self.assertTrue((np.diff(out[19:31, 0]) >= 0).all())              # monoton, kein Überschwingen


class MergeTest(unittest.TestCase):
    def test_a_fragment_inside_a_gap_is_merged_into_the_longer_track(self):
        a, b = line(100), line(100)
        a[40:60] = np.nan
        b[:40] = np.nan
        b[60:] = np.nan                                                   # b liegt genau in der Lücke von a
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
        a[70:] = np.nan                                                   # a endet, b setzt in 50 ein und läuft weiter, 1,5 m daneben
        b[:50] = np.nan
        pos = np.stack([a, b], axis=1)
        scene_fill.merge_fragments(pos, ["own", "own"], FPS)
        steps = np.linalg.norm(np.diff(pos[:, 0], axis=0), axis=1) * FPS
        self.assertFalse(np.isnan(pos[50:, 0]).any())
        self.assertLess(steps.max(), 3.0)                                 # kein Sprung beim Übergang


if __name__ == "__main__":
    unittest.main()
