"""range_projection.project at the knee's straight end (feature 028 T009, research R1, R2): the foot's turn is kept in the table at
every knee bend, the knee's overstretch in the hips' forward plane, and a foot inside the range is left as it is."""
import unittest

import numpy as np

from tests.test_joint_angles_edge import left_leg, pose
import joint_angles
import joint_ranges
import pose_limits
import range_projection as rp
from synth_poses import I

TABLE = joint_ranges.load()
LENGTHS = {k: 0.3 for k in I if k != "pelvis"}


def one(x):
    return float(np.asarray(x, float).ravel()[0])


def projected_angles(joints):
    d = pose_limits.directions_of(np.asarray(joints, float)[None])
    return joint_angles.angles(pose_limits.build(rp.project(d, TABLE), LENGTHS))


def allowed_in(bend):
    entry = next(e for e in TABLE["joints"] if e["direction"] == "footTurnIn")
    return float(joint_ranges.limit(entry, {"knee.flexion.l": np.array([bend])}, "l")[0])


class FootTurnTest(unittest.TestCase):
    def test_a_foot_turned_in_is_kept_in_the_table_at_every_knee_bend(self):
        for bend in range(0, 61, 3):
            with self.subTest(bend=bend):
                got = projected_angles(left_leg(bend, hip_turn=20, foot_in=30))
                knee = one(got["knee.flexion.l"])
                self.assertLessEqual(one(got["ankle.footTurnIn.l"]), allowed_in(knee) + 0.1)

    def test_a_foot_inside_the_range_is_left_alone(self):
        for bend in (0, 15, 25, 45):
            with self.subTest(bend=bend):
                joints = left_leg(bend, hip_turn=0, foot_in=5)
                before = joint_angles.angles(pose_limits.build(pose_limits.directions_of(joints[None]), LENGTHS))
                got = projected_angles(joints)
                self.assertAlmostEqual(one(got["ankle.footTurnIn.l"]), one(before["ankle.footTurnIn.l"]), delta=0.1)


class KneeOverstretchTest(unittest.TestCase):
    def test_an_overstretched_knee_is_brought_to_the_table(self):
        got = projected_angles(pose("knee overstretched 10"))
        self.assertLessEqual(one(got["knee.extension.l"]), 5 + 0.1)

    def test_a_sideways_knee_with_little_overstretch_keeps_its_bend(self):
        joints = pose("knee bent 12 sideways and 2 forward")
        before = pose_limits.directions_of(joints[None])
        after = rp.project(before, TABLE)
        np.testing.assert_allclose(after[:, I["lAnkle"]], before[:, I["lAnkle"]], atol=1e-9)


if __name__ == "__main__":
    unittest.main()
