import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import ball_carry as bc
from tests.test_ball_carry import ray_to

BALL = np.array([5.0, 0.0, 2.2])


def stage(T, holders, offsets=None, seen=None):
    """Hands of len(holders) players, both wrists at the ball (shifted sideways by offsets[p]) in the frames given by holders[p] = (from, to), far away otherwise;
    the ball is seen in the frames of `seen` (default: all). Returns (origins, directions, observed, hands, unknown) for carry()."""
    P = len(holders)
    hands = np.zeros((P, T, 2, 3))
    for p, (a, b) in enumerate(holders):
        hands[p] = BALL + [40.0 + 5 * p, 0, -1.0]
        off = (offsets or [0.0] * P)[p]
        hands[p, a:b, 0] = BALL + [-0.1 + off, 0, 0]
        hands[p, a:b, 1] = BALL + [0.1 + off, 0, 0]
    origins, directions = np.zeros((T, 3)), np.zeros((T, 3))
    for f in range(T):
        origins[f], directions[f] = ray_to(BALL)
    observed = np.zeros(T, bool)
    observed[list(range(T)) if seen is None else seen] = True
    return origins, directions, observed, hands, ~observed


def frames_per_holder(found, T):
    count = np.zeros(T, int)
    for a, b, _ in found:
        count[a:b] += 1
    return count


class OneHolderPerFrameTest(unittest.TestCase):
    def test_the_nearer_hand_wins_a_tie_in_hits_whatever_the_order_of_the_players(self):
        T = 30
        for offsets, holder in (([0.0, 0.25], 0), ([0.25, 0.0], 1)):      # both within HELD_TOL for the same 30 frames, one hand closer to the ray
            found, _ = bc.carry(*stage(T, [(0, T), (0, T)], offsets), None)
            self.assertEqual(found, [(0, T, holder)], f"offsets {offsets}")

    def test_extensions_into_the_unknown_frames_between_two_holders_do_not_overlap(self):
        T = 40
        seen = list(range(0, 10)) + list(range(20, 30))
        found, xyz = bc.carry(*stage(T, [(0, 10), (20, 30)], seen=seen))
        self.assertEqual(int(frames_per_holder(found, T).max()), 1)
        self.assertEqual([p for _, _, p in found], [0, 1])
        self.assertEqual(found[0][1], found[1][0])                       # the gap is shared, the nearer core gets each frame
        self.assertEqual(found[0][1], 15)                                # 10..14 are nearer to the first core (distance 1..5) than to the second (10..6)

    def test_a_run_that_is_only_overlapped_in_part_keeps_the_rest(self):
        T = 70
        # player 0 has the ball in 0..29, player 1 (more hits) in 25..59
        found, _ = bc.carry(*stage(T, [(0, 30), (25, 60)]))
        self.assertEqual(int(frames_per_holder(found, T).max()), 1)
        self.assertEqual([p for _, _, p in found], [0, 1])
        self.assertEqual(found[0][:2], (0, 25))
        self.assertEqual(found[1][:2], (25, 60))

    def test_a_remainder_shorter_than_the_minimum_is_dropped(self):
        T = 40
        found, _ = bc.carry(*stage(T, [(0, 8), (3, 30)]))               # player 0 would keep 3 frames only
        self.assertEqual(found, [(3, 30, 1)])

    def test_never_two_holders_in_a_frame_for_random_stages(self):
        rng = np.random.default_rng(3)
        for _ in range(60):
            T, P = 80, 3
            holders = []
            for _p in range(P):
                a = int(rng.integers(0, T - 8))
                holders.append((a, int(min(T, a + rng.integers(6, 50)))))
            seen = np.flatnonzero(rng.random(T) < 0.8)
            args = stage(T, holders, list(rng.uniform(0.0, 0.3, P)), seen=seen)
            found, xyz = bc.carry(*args, None)
            self.assertLessEqual(int(frames_per_holder(found, T).max(initial=0)), 1, f"{holders}")
            self.assertEqual(found, sorted(found))
            self.assertEqual(found, bc.carry(*args, None)[0])           # the same answer every time
            inside = np.zeros(T, bool)
            for a, b, _ in found:
                inside[a:b] = True
            self.assertTrue((~np.isnan(xyz[:, 0]) == inside).all())


if __name__ == "__main__":
    unittest.main()
