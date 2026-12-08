"""tools/joint_angles.py at the knee's straight end (feature 028 T007, research R1, R2): the foot's turn is read at every knee bend
without a step, and the knee's overstretch is the shank in front of the thigh in the hips' forward plane."""
import unittest

import numpy as np

from tests.helpers import fixture  # also makes tools/ importable
import joint_angles  # noqa: E402
from synth_poses import NAMES  # noqa: E402

FIXTURE = fixture()
X, Y, Z = np.eye(3)


def rod(v, axis, deg):
    k = np.asarray(axis, float) / np.linalg.norm(axis)
    a = np.radians(deg)
    return v * np.cos(a) + np.cross(k, v) * np.sin(a) + k * np.dot(k, v) * (1 - np.cos(a))


def pose(name):
    return np.array(next(p["joints"] for p in FIXTURE["poses"] if p["name"] == name), float)


def left_leg(bend, hip_turn=0.0, foot_in=0.0):
    """The standing pose with the left knee bent `bend`° in a plane turned `hip_turn`° inwards about the vertical (hip rotation) and
    the foot square to the shank, turned in `foot_in`° about it."""
    p = pose("standing")
    i = {n: k for k, n in enumerate(NAMES)}
    hip = p[i["lHip"]]
    knee = hip + 0.43 * -Z
    shank = rod(rod(-Z, Y, bend), Z, -hip_turn)            # inwards for the left leg: towards −y
    ankle = knee + 0.42 * shank
    foot = rod(rod(rod(X, Y, bend), Z, -hip_turn), -shank, -foot_in)
    s = -shank
    heel = ankle - 0.07 * s - 0.05 * foot
    p[i["lKnee"]], p[i["lAnkle"]], p[i["lHeel"]], p[i["lToe"]] = knee, ankle, heel, heel + 0.22 * foot
    return p


class FootTurnEdgeTest(unittest.TestCase):
    def test_the_foot_turn_is_read_with_a_straight_knee(self):
        got = joint_angles.angles(pose("straight leg, foot turned in 20"))
        self.assertAlmostEqual(float(got["ankle.footTurnIn.l"]), 20, delta=0.1)
        self.assertAlmostEqual(float(got["ankle.footTurnOut.l"]), 0, delta=0.1)

    def test_a_full_knee_plane_does_not_depend_on_the_unused_hips_plane(self):
        got = joint_angles.angles(pose("knee bent 90 across the shank, foot across"))
        self.assertAlmostEqual(float(got["ankle.footTurnIn.l"]), 90, delta=0.1)
        self.assertAlmostEqual(float(got["ankle.footTurnOut.l"]), 0, delta=0.1)

    def test_the_turn_has_no_step_between_neighbouring_knee_bends(self):
        bends = np.arange(0, 41)
        turn = np.array([float(joint_angles.angles(left_leg(b, hip_turn=20, foot_in=15))["ankle.footTurnIn.l"]) for b in bends])
        self.assertTrue(np.isfinite(turn).all(), turn)
        self.assertLessEqual(np.abs(np.diff(turn)).max(), 1.5, turn.round(1))
        self.assertAlmostEqual(turn[-1], 15, delta=0.1)            # from 30° on: against the knee's own plane

    def test_a_foot_along_the_shin_stays_undefined(self):
        got = joint_angles.angles(pose("knee bent 90, toes folded along the shin"))
        self.assertTrue(np.isnan(got["ankle.footTurnIn.l"]))


class KneeOverstretchTest(unittest.TestCase):
    def test_overstretch_is_the_part_in_the_hips_forward_plane(self):
        got = joint_angles.angles(pose("knee bent 12 sideways and 2 forward"))
        self.assertAlmostEqual(float(got["knee.extension.l"]), 2, delta=0.1)
        self.assertEqual(float(got["knee.flexion.l"]), 0)

    def test_a_knee_bent_back_is_flexion_whatever_its_sideways_part(self):
        got = joint_angles.angles(left_leg(25, hip_turn=60))
        self.assertAlmostEqual(float(got["knee.flexion.l"]), 25, delta=0.1)
        self.assertEqual(float(got["knee.extension.l"]), 0)


if __name__ == "__main__":
    unittest.main()
