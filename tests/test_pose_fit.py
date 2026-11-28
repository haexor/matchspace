"""Step phase along a player's path (tools/pose_fit.py): the search for the best sequence of phases."""
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import pose_fit

P = pose_fit.PHASES


def seen_until(T, visible, start=3):
    """Costs for a player whose phase advances by one index per frame from start: legs seen (true phase costs nothing) in the first
    visible frames, afterwards nothing is seen."""
    cost = np.zeros((T, P))
    for t in range(visible):
        cost[t] = 1.0
        cost[t, (start + t) % P] = 0.0
    return cost, np.ones(T), [(start + t) % P for t in range(T)]


class PhasePathTest(unittest.TestCase):
    def test_follows_the_seen_legs(self):
        cost, steps, truth = seen_until(40, 40)
        self.assertEqual(list(pose_fit.phase_path(cost, steps, np.ones(40, bool))), truth)

    def test_runs_on_with_the_cadence_where_nothing_is_seen(self):
        cost, steps, truth = seen_until(40, 25)
        self.assertEqual(list(pose_fit.phase_path(cost, steps, np.ones(40, bool))), truth)

    def test_a_run_before_a_gap_ends_in_its_own_phase(self):
        cost, steps, truth = seen_until(30, 20)
        present = np.ones(30, bool)
        present[25:] = False                       # the player is lost for the rest of the scene
        self.assertEqual(list(pose_fit.phase_path(cost, steps, present)[:25]), truth[:25])

    def test_runs_on_both_sides_of_a_gap_are_solved_separately(self):
        first, steps, truth = seen_until(20, 20, start=3)
        second, _, later = seen_until(20, 20, start=17)
        present = np.ones(45, bool)
        present[20:25] = False
        path = pose_fit.phase_path(np.concatenate([first, np.zeros((5, P)), second]), np.ones(45), present)
        self.assertEqual((list(path[:20]), list(path[25:])), (truth, later))

    def test_the_first_frame_counts(self):
        cost = np.zeros((2, P))
        cost[0] = 1.0
        cost[0, 9] = 0.0                           # only the first frame shows the legs
        self.assertEqual(list(pose_fit.phase_path(cost, np.ones(2), np.ones(2, bool))), [9, 10])

    def test_a_single_frame(self):
        cost = np.ones((1, P))
        cost[0, 5] = 0.0
        self.assertEqual(list(pose_fit.phase_path(cost, np.ones(1), np.ones(1, bool))), [5])


if __name__ == "__main__":
    unittest.main()
