"""foot_planting in a gait (027 US3): a stance foot on its toes and still carried along by the prior is found and held (FR-017, SC-011)."""
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
from tests.test_gait_measure import I, jog
import foot_planting as fp
import gait_measure as gm

FPS = 25
LENGTHS = {"lKnee": 0.45, "rKnee": 0.45, "lAnkle": 0.45, "rAnkle": 0.45}


def carried_jog(speed=3.2):
    """jog() with the stance ankles on the toes (12 cm up) and carried forward at 0.6 of the body speed, as the prior shows them."""
    grounded, pos = jog(speed=speed, slide=0.6 * speed)
    for side in "lr":
        low = grounded[:, I[side + "Ankle"], 2] < 0.09
        grounded[low, I[side + "Ankle"], 2] = 0.12
    world = grounded.copy()
    world[:, :, :2] += pos[:, None, :]
    return grounded, world, pos


def stance_frames(world, pos, side):
    return world[:, I[side + "Ankle"], 2] < 0.13


class StanceTest(unittest.TestCase):
    def test_a_carried_stance_on_the_toes_is_found(self):
        _, world, pos = carried_jog()
        for side in "lr":
            truth = stance_frames(world, pos, side)
            found = fp.stance(world, pos, FPS, side)
            old = fp.contacts(world[:, I[side + "Ankle"]], pos, FPS)
            self.assertLess(old[truth].mean(), 0.2, side)                  # the ankle-only rule misses it
            self.assertGreater(found[truth].mean(), 0.7, side)
            self.assertLess(found[~truth].mean(), 0.1, side)               # swing frames stay swing

    def test_standing_still_only_contacts_decide(self):
        _, world, pos = carried_jog()
        still = np.zeros_like(pos)
        for side in "lr":
            np.testing.assert_array_equal(fp.stance(world, still, FPS, side), fp.contacts(world[:, I[side + "Ankle"]], still, FPS))


class HoldTest(unittest.TestCase):
    def test_the_carried_stance_foot_holds_its_place(self):
        grounded, world, pos = carried_jog()
        out, before, after, _ = fp.plant_feet(grounded, pos, FPS, LENGTHS)
        held = out.copy()
        held[:, :, :2] += pos[:, None, :]
        inner = slice(15, len(pos) - 15)
        for side in "lr":
            stand = fp.stance(world, pos, FPS, side)
            both = (stand[1:] & stand[:-1])[inner]
            speed = (np.linalg.norm(np.diff(held[:, I[side + "Ankle"], :2], axis=0), axis=1) * FPS)[inner]
            self.assertLess(float(np.median(speed[both])), 0.05, side)
        self.assertLess(after, before)

    def test_a_foot_out_of_reach_keeps_its_place_and_rises(self):
        world = np.zeros((1, 20, 3))
        world[0, I["lHip"]] = (0, 0.1, 0.9)
        world[0, I["rHip"]] = (0, -0.1, 0.9)
        target = np.array([[0.6, 0.1, 0.0]])
        out = fp.reachable(world, "l", target, LENGTHS)
        np.testing.assert_allclose(out[0, :2], target[0, :2])
        leg = fp.REACH * 0.9
        self.assertAlmostEqual(float(out[0, 2]), 0.9 - np.sqrt(leg ** 2 - 0.36), places=6)
        knee, ankle = fp.reach_leg(world, "l", out, LENGTHS)
        np.testing.assert_allclose(ankle, out, atol=1e-6)


class ContactSlipTest(unittest.TestCase):
    def test_still_feet_have_no_contact_slip_sliding_ones_do(self):
        self.assertLess(gm.player_gait(*jog(speed=3.2), FPS, I)["contactSlip"], 0.05)
        self.assertGreater(gm.player_gait(*jog(speed=3.2, slide=1.0), FPS, I)["contactSlip"], 0.5)


if __name__ == "__main__":
    unittest.main()
