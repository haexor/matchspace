import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import body_pose as bp
from figures import motion_rules as rules


def leg(bend: float) -> np.ndarray:
    """One frame of 70 points: a leg that is bent by `bend` degrees at the knee, thigh and shin 0.45 m."""
    points = np.zeros((1, 70, 3))
    for hip, knee, ankle, foot in rules.LEGS:
        points[0, hip] = [0, 0.1, 0]
        points[0, knee] = [0, 0.1, -0.45]
        points[0, ankle] = points[0, knee] + 0.45 * np.array([-np.sin(np.radians(bend)), 0, -np.cos(np.radians(bend))])
        points[0, list(foot)] = points[0, ankle] + [0, 0, -0.07]
    return points


def bend_of(points: np.ndarray) -> float:
    thigh, shin = points[0, bp.L_KNEE] - points[0, bp.L_HIP], points[0, bp.L_ANKLE] - points[0, bp.L_KNEE]
    return np.degrees(np.arccos(thigh @ shin / np.linalg.norm(thigh) / np.linalg.norm(shin)))


class LegTest(unittest.TestCase):
    def test_nearly_straight_legs_are_straightened_and_strongly_bent_ones_stay(self):
        self.assertAlmostEqual(bend_of(rules.straighten(leg(30))), 18, places=3)
        self.assertAlmostEqual(bend_of(rules.straighten(leg(120))), 120, places=3)

    def test_bones_keep_their_length_and_the_foot_moves_along(self):
        before = leg(40)
        after = rules.straighten(before)
        for a, b in ((bp.L_HIP, bp.L_KNEE), (bp.L_KNEE, bp.L_ANKLE), (bp.L_ANKLE, bp.L_HEEL)):
            self.assertAlmostEqual(np.linalg.norm(after[0, a] - after[0, b]), np.linalg.norm(before[0, a] - before[0, b]), places=6)
        self.assertLess(after[0, bp.L_ANKLE, 2], before[0, bp.L_ANKLE, 2])

    def test_missing_readings_stay_missing(self):
        self.assertTrue(np.isnan(rules.straighten(np.full((3, 70, 3), np.nan))).all())


class SightTest(unittest.TestCase):
    def test_short_gaps_do_not_count_and_the_ends_do(self):
        seen = np.ones(100, bool)
        seen[20:30], seen[50:70], seen[95:] = False, False, False
        blind = rules.out_of_sight(seen)
        self.assertEqual(np.flatnonzero(blind).tolist(), [*range(50, 70), *range(95, 100)])

    def test_gaps_are_blended(self):
        values = np.array([[0.0], [np.nan], [np.nan], [3.0]])
        np.testing.assert_allclose(rules.fill_gaps(values, ~np.isnan(values[:, 0]))[:, 0], [0, 1, 2, 3])


class StepTest(unittest.TestCase):
    def test_long_flights_of_a_jogger_are_shortened_by_toe_and_heel(self):
        standing = np.zeros((20, 4), bool)
        standing[:5, 0:2] = True           # left foot
        standing[13:, 2:4] = True          # right foot eight frames later
        out = rules.shorter_flights(standing, np.full(20, 3.0))
        self.assertEqual((~out.any(axis=1)).sum(), rules.AIR)
        self.assertTrue(out[5, 1] and not out[5, 0])       # leaves with the left toe
        self.assertTrue(out[12, 2] and not out[12, 3])     # lands with the right heel
        self.assertEqual((~rules.shorter_flights(standing, np.full(20, 6.0)).any(axis=1)).sum(), rules.AIR + 2)

    def test_the_foot_that_falls_back_against_the_body_stands(self):
        frames = np.arange(40)
        place = np.column_stack([frames * 3.0 / rules.FPS, np.zeros(40)])
        soles = np.zeros((40, 4, 3))
        soles[:, :2, 0] = 1.0                              # left foot stays where it is
        soles[:, 2:, 0], soles[:, 2:, 2] = place[:, :1] * 1.5, 0.2      # right foot swings
        standing, pace = rules.standing_soles(soles, place)
        self.assertTrue(standing[:, :2].all())
        self.assertFalse(standing[:, 2:].any())
        self.assertAlmostEqual(pace[20], 3.0)

    def test_only_height_that_stays_is_taken_off(self):
        lowest = np.zeros(60)
        lowest[10:16] = 0.2                                # a jump
        lowest[30:55] = 0.1                                # hovering
        off = rules.surplus_height(lowest)
        np.testing.assert_allclose(off[8:18], 0, atol=1e-3)
        self.assertAlmostEqual(off[42], 0.1, places=3)


class JumpTest(unittest.TestCase):
    def test_a_trunk_that_jumps_away_and_back_is_found(self):
        trunk = np.zeros((20, 3, 3))
        trunk[8:10] = 0.5
        self.assertEqual(rules.jumps(trunk), [(8, 10)])

    def test_real_movement_is_left_alone(self):
        trunk = np.zeros((20, 3, 3))
        trunk[8:] = 0.5
        self.assertEqual(rules.jumps(trunk), [])

    def test_weights_between_two_neighbours(self):
        np.testing.assert_allclose(rules.between(3), [0.25, 0.5, 0.75])


if __name__ == "__main__":
    unittest.main()
