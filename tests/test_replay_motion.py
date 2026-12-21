import unittest

import numpy as np

from tests import helpers
from tests.gait_walker import walker
from replay_motion import correct, flight_lift


class MotionTest(unittest.TestCase):
    def test_idle_unchanged(self):
        world = helpers.standing(20)
        result, report = correct(world, np.zeros((20, 2)), 25, slice(0, 20), [])
        np.testing.assert_array_equal(result, world)
        self.assertEqual(report["pairs"], 0)

    def test_brief_flight_between_alternating_feet(self):
        t = np.arange(15)
        stands = dict(l=t < 5, r=t > 7)
        speed = np.full(15, 4.)
        mask = np.ones(15, bool)
        lift = flight_lift(stands, speed, mask, 25)
        self.assertAlmostEqual(lift[6], .031392)
        self.assertEqual(np.count_nonzero(lift), 3)
        mask[6] = False
        self.assertFalse(flight_lift(stands, speed, mask, 25).any())
        self.assertFalse(flight_lift(stands, speed * .3, ~mask, 25).any())

    def test_drift_decreases_with_contacts_and_clip_edges_preserved(self):
        world, xy = walker(pelvis=.84)
        world[:, :, 0] += .02 * np.sin(np.arange(len(world)) * .2)[:, None]
        before = world.copy()
        changed, report = correct(world, xy, 25, slice(12, 118), [60])
        np.testing.assert_array_equal(world, before)
        for span in (slice(12), slice(57, 64), slice(118, None)):
            np.testing.assert_array_equal(changed[span], before[span])
        self.assertLess(report["driftAfter"], report["driftBefore"])
        self.assertEqual(report["violationsBefore"], report["violationsAfter"])
