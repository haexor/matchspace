"""A shot into the net (tools/ball_goal.py), a rolling ball that never speeds up (tools/ball_physics.py), things behind the pitch (tools/veo_ball.py)."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import ball_goal  # noqa: E402
import ball_physics as bp  # noqa: E402

FPS = 25.0
EYE = np.array([0.0, -70.0, 18.0])


def rays(points):
    d = points - EYE
    return np.repeat(EYE[None], len(points), 0), d / np.linalg.norm(d, axis=1, keepdims=True)


class GoalTest(unittest.TestCase):
    def scene(self):
        """12 frames of flight into the net at 1.3 m, 15 frames down the net."""
        begin, hit = np.array([46.0, 1.0, bp.RADIUS]), np.array([52.5 + ball_goal.NET_DEPTH, 2.0, 1.3])
        flight = ball_goal.flight_to(begin, hit, 12 / FPS, np.arange(13) / FPS)
        down = np.repeat(hit[None], 15, 0)
        down[:, 2] = np.linspace(1.3, 0.2, 15)
        return np.vstack([np.repeat(begin[None], 5, 0), flight, down])

    def place(self, truth, starts):
        n = len(truth)
        o, d = rays(truth)
        xyz, kind, inferred = np.full((n, 3), np.nan), np.zeros(n, np.uint8), np.zeros(n, bool)
        goals = ball_goal.place(xyz, kind, inferred, o, d, np.ones(n, bool), starts, 52.5, FPS, 1, 2)
        return xyz, kind, goals

    def test_shot_and_fall_are_recovered(self):
        truth = self.scene()
        xyz, kind, goals = self.place(truth, [5])
        self.assertEqual(len(goals), 1)
        self.assertLess(np.linalg.norm(xyz[5:] - truth[5:], axis=1).max(), 0.5)
        self.assertLessEqual(xyz[5:, 0].max(), 52.5 + ball_goal.NET_DEPTH + 1e-6)
        self.assertTrue((kind[6:] == 2).all())

    def test_no_shot_before_it_no_goal(self):
        xyz, _, goals = self.place(self.scene(), [])
        self.assertEqual(goals, [])
        self.assertTrue(np.isnan(xyz).all())

    def test_ball_on_the_pitch_in_front_of_the_goal_is_no_goal(self):
        truth = np.column_stack([np.linspace(40, 50, 30), np.linspace(-3, 3, 30), np.full(30, bp.RADIUS)])
        self.assertEqual(self.place(truth, [2])[2], [])


class RollingTest(unittest.TestCase):
    def test_unseen_kick_is_split_instead_of_a_speeding_ball(self):
        t = np.arange(50) / FPS
        x = np.where(t < 1, 3 * t, 3 + 11 * (t - 1))
        truth = np.column_stack([x, np.zeros(50), np.full(50, bp.RADIUS)])
        o, d = rays(truth)
        parts = bp.segment_track(o, d, t, np.linalg.norm(truth - EYE, axis=1), np.arange(50))
        self.assertEqual(len(parts), 2)
        self.assertAlmostEqual(parts[1].start, 25, delta=2)
        for p in parts:
            self.assertFalse(bp.gains_speed(p.fit, t[p.start:p.stop]))

    def test_slowing_ball_keeps_its_deceleration(self):
        t = np.arange(40) / FPS
        truth = np.column_stack([10 * t - 1.0 * t * t, np.zeros(40), np.full(40, bp.RADIUS)])
        o, d = rays(truth)
        f = bp.fit(o, d, t, np.linalg.norm(truth - EYE, axis=1), "ground")
        self.assertAlmostEqual(f.a[0], -2.0, places=2)


if __name__ == "__main__":
    unittest.main()
