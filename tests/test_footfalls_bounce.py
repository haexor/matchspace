"""footfalls: bounce phase and amplitude, and the reach limit (023 T015)."""
import math
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import footfalls as ff
import pose_limits

FPS = 25


def one_step(pace):
    """Phase over one step starting at a left touch-down, the pace and duty factor per sample."""
    phi = np.linspace(0.0, 1.0, 101)
    p = np.full(len(phi), float(pace))
    return phi, p, ff.table(p, ff.DUTY)


class BounceTest(unittest.TestCase):
    def test_running_is_lowest_and_walking_highest_at_mid_stance(self):
        for pace, lowest in ((3.0, True), (6.0, True), (1.4, False)):
            phi, p, duty = one_step(pace)
            b = ff.bounce(phi, p, duty)
            extreme = phi[np.argmin(b) if lowest else np.argmax(b)]
            self.assertAlmostEqual(extreme, duty[0], delta=0.011, msg=f"{pace} m/s")   # mid-stance of the left foot

    def test_the_amplitude_grows_with_the_pace(self):
        for pace, amp in ((1.4, 0.025), (3.0, 0.06), (6.0, 0.08)):
            phi, p, duty = one_step(pace)
            self.assertAlmostEqual(float(np.ptp(ff.bounce(phi, p, duty))), amp, delta=0.001, msg=f"{pace} m/s")

    def test_standing_has_no_bounce(self):
        phi, p, duty = one_step(0.6)
        self.assertEqual(float(np.abs(ff.bounce(phi, p, duty)).max()), 0.0)


class ReachTest(unittest.TestCase):
    def setUp(self):
        self.lengths = pose_limits.bone_lengths(1.75)
        self.reach = ff.leg_reach(self.lengths, "l")

    def hips_over(self, ankle_x, hip_z, n=41):
        """Both hips at x = 0 and height hip_z; the left foot stands at ankle_x for all n frames, the right one under the hip."""
        hips = {s: np.tile([0.0, 0.1 if s == "l" else -0.1, hip_z], (n, 1)) for s in "lr"}
        ankles = {"l": np.tile([ankle_x, 0.1, ff.ankle_height(self.lengths)], (n, 1)), "r": np.tile([0.0, -0.1, ff.ankle_height(self.lengths)], (n, 1))}
        return hips, ankles

    def test_in_reach_nothing_is_lowered(self):
        hips, ankles = self.hips_over(0.2, 0.8)
        self.assertEqual(float(ff.reach_drop(hips, ankles, self.lengths, 5).max()), 0.0)

    def test_out_of_reach_the_pelvis_yields_until_the_knee_stays_bent(self):
        hips, ankles = self.hips_over(0.45, 0.80)
        drop = ff.reach_drop(hips, ankles, self.lengths, 5)
        self.assertTrue((drop > 0).all())
        lowered = hips["l"][:, 2] - drop
        distance = np.hypot(0.45, lowered - ff.ankle_height(self.lengths))
        self.assertTrue((distance <= self.reach + 1e-9).all())
        l1, l2 = self.lengths["lKnee"], self.lengths["lAnkle"]
        knee = np.arccos((l1 ** 2 + l2 ** 2 - distance ** 2) / (2 * l1 * l2))     # interior angle at the knee
        self.assertTrue((knee <= math.pi - ff.KNEE_BEND + 1e-9).all())
        self.assertEqual(ankles["l"][0, 0], 0.45)                                   # the footprint stays

    def test_the_pelvis_yields_at_most_max_drop(self):
        hips, ankles = self.hips_over(0.45, 0.95)
        self.assertAlmostEqual(float(ff.reach_drop(hips, ankles, self.lengths, 5).max()), ff.MAX_DROP)

    def test_a_foot_out_of_reach_rolls_about_its_toe_or_heel(self):
        n = 3
        for x, pivot in ((-0.5, "Toe"), (0.4, "Heel")):                       # behind the hip: about the toe; ahead: about the heel
            ankle = np.tile([x, 0.1, ff.ankle_height(self.lengths)], (n, 1))
            heel, toe = ff.foot_points(ankle, np.tile([1.0, 0.0], (n, 1)), np.zeros(n), self.lengths, "l")
            hips = {s: np.tile([0.0, 0.1, 0.80], (n, 1)) for s in "lr"}
            feet = {"l": (ankle, heel, toe), "r": (ankle, heel, toe)}
            stance = {"l": np.zeros(2 * n, bool), "r": np.zeros(2 * n, bool)}
            stance["l"][:] = True                                               # a stance of 2n frames: first half heel, second half toe
            rows = slice(n, 2 * n) if pivot == "Toe" else slice(0, n)
            twice = lambda v: np.concatenate([v, v])                             # noqa: E731
            feet = {s: tuple(twice(v) for v in feet[s]) for s in "lr"}
            hips = {s: twice(v) for s, v in hips.items()}
            rolled, count = ff.pivot_to_reach(feet, stance, hips, self.lengths)
            rolled = {s: tuple(v[rows] for v in rolled[s]) for s in "lr"}
            count = n if count == 2 * n else count
            heel, toe, ankle, hips = heel, toe, ankle, {s: v[rows] for s, v in hips.items()}
            a, h, t = rolled["l"]
            self.assertEqual(count, n)
            self.assertTrue((np.linalg.norm(hips["l"] - a, axis=1) <= self.reach + 1e-9).all())
            fixed = {"Toe": (t, toe), "Heel": (h, heel)}[pivot]
            np.testing.assert_allclose(fixed[0], fixed[1], atol=1e-9)              # the point it turns about stays
            np.testing.assert_allclose(rolled["r"][0], ankle)                       # a swinging foot is left alone

    def test_the_lowering_spreads_over_the_step_and_only_counts_standing_feet(self):
        hips, ankles = self.hips_over(0.45, 0.85)
        ankles["l"][:20, 0] = 0.0                                                   # in reach for the first half
        drop = ff.reach_drop(hips, ankles, self.lengths, 5)
        sharp = ff.reach_drop(hips, ankles, self.lengths, 0)
        self.assertGreater(drop[17], 0.0)                                           # already lowering before the foot is out of reach
        self.assertEqual(sharp[17], 0.0)
        stance = {"l": np.zeros(41, bool), "r": np.ones(41, bool)}                  # the far foot swings: no lowering
        self.assertEqual(float(ff.reach_drop(hips, ankles, self.lengths, 5, stance).max()), 0.0)


if __name__ == "__main__":
    unittest.main()
