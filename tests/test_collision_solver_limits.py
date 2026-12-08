"""collision_solver.planted within the range table (feature 028 T010, T016): the 026 correction plants standing feet again after the last
limit pass, so the replanted leg must itself keep the foot's turn and the knee's overstretch in the table, with the ankle where the solve
put it (the US1 candidates' remaining range excesses all lay after the last limit pass)."""
import unittest

import numpy as np

from tests.test_joint_angles_edge import left_leg, rod
import collision_solver as cs
import joint_angles
import joint_ranges
from synth_poses import I

TABLE = joint_ranges.load()
Z = np.array([0.0, 0.0, 1.0])


def allowed(angles, key, side="l"):
    entry = next(e for e in TABLE["joints"] if f"{e['joint']}.{e['direction']}" == key)
    return float(np.asarray(joint_ranges.limit(entry, angles, side), float).ravel()[0])


def one(x):
    return float(np.asarray(x, float).ravel()[0])


def turned(p, deg):
    """The whole pose turned about the vertical through the pelvis."""
    c = p[I["pelvis"]]
    return c + np.array([rod(v, Z, deg) for v in p - c])


def replant(out, base):
    """planted() on one frame with the left foot standing where `out` has its ankle."""
    stands = {"l": np.array([True]), "r": np.array([False])}
    return cs.planted(out[None], out[None].copy(), base[None], stands)[0]


class ReplantedFootTest(unittest.TestCase):
    def test_a_foot_kept_while_the_body_turns_is_turned_into_the_range(self):
        base = left_leg(0, foot_in=5)                      # straight knee, foot turned in 5° (allowed 10°)
        out = turned(base, 40)                             # the solve turned the body 40° about the standing foot's ankle ...
        ankle = base[I["lAnkle"]] - out[I["lAnkle"]]
        out = out + ankle                                  # ... which stays where it stood
        got = joint_angles.angles(replant(out, base))
        self.assertLessEqual(one(got["ankle.footTurnIn.l"]), allowed(got, "ankle.footTurnIn") + 0.1)
        self.assertLessEqual(one(got["ankle.footTurnOut.l"]), allowed(got, "ankle.footTurnOut") + 0.1)

    def test_the_ankle_stays_where_the_solve_put_it(self):
        base = left_leg(0, foot_in=5)
        out = turned(base, 40)
        out = out + base[I["lAnkle"]] - out[I["lAnkle"]]
        # two_bone keeps a fully stretched leg 0.1 mm inside its reach
        np.testing.assert_allclose(replant(out, base)[I["lAnkle"]], out[I["lAnkle"]], atol=2e-4)

    def test_a_foot_within_the_range_is_left_as_planted(self):
        base = left_leg(20, foot_in=5)
        got = replant(base.copy(), base)
        np.testing.assert_allclose(got, base, atol=1e-9)

    def test_the_foot_is_limited_against_the_leg_that_stays_in_the_result(self):
        base = left_leg(40, hip_turn=70, foot_in=-50)
        got = replant(base.copy(), base)
        angles = joint_angles.angles(got)
        self.assertLessEqual(one(angles["ankle.footTurnOut.l"]), allowed(angles, "ankle.footTurnOut") + 0.1)
        self.assertLessEqual(one(angles["ankle.footTurnIn.l"]), allowed(angles, "ankle.footTurnIn") + 0.1)


class ReplantedKneeTest(unittest.TestCase):
    def test_an_overstretched_standing_knee_bends_forwards_instead(self):
        base = left_leg(20)                                       # knee bent 20°
        out = base.copy()
        hip, ankle = out[I["lHip"]], out[I["lAnkle"]]
        line = (ankle - hip) / np.linalg.norm(ankle - hip)
        foot = hip + np.dot(out[I["lKnee"]] - hip, line) * line
        out[I["lKnee"]] = 2 * foot - out[I["lKnee"]]               # the knee mirrored behind the hip–ankle line: overstretched 20°
        got = replant(out, base)
        angles = joint_angles.angles(got)
        self.assertGreater(one(joint_angles.angles(out)["knee.extension.l"]), 15)
        self.assertLessEqual(one(angles["knee.extension.l"]), 5 + 0.1)
        np.testing.assert_allclose(got[I["lAnkle"]], ankle, atol=1e-9)
        for a, b in (("lHip", "lKnee"), ("lKnee", "lAnkle")):
            self.assertAlmostEqual(np.linalg.norm(got[I[b]] - got[I[a]]), np.linalg.norm(base[I[b]] - base[I[a]]), places=6)

    def test_oblique_overstretch_uses_the_reader_plane_and_preserves_lengths(self):
        base = left_leg(0)
        hip = np.array([0.0, 0.0, 0.0])
        knee = np.array([0.195224, 0.056487, -0.378942])
        ankle = np.array([0.363046, 0.363046, -0.611875])
        base[I["pelvis"]] = [0.0, 0.0, 0.0]
        base[I["neck"]] = [0.0, 0.0, 1.0]
        base[I["lHip"]] = hip
        base[I["rHip"]] = [0.0, -1.0, 0.0]  # hips-left axis = +Y
        base[I["lKnee"]], base[I["lAnkle"]] = knee, ankle
        base[I["lHeel"]], base[I["lToe"]] = ankle + [0.0, 0.0, -0.07], ankle + [0.22, 0.0, 0.0]
        before = base.copy()
        got = cs.in_range(base[None], base[None], "l")[0]
        angles = joint_angles.angles(got)
        self.assertGreater(one(joint_angles.angles(before)["knee.extension.l"]), 5)
        self.assertLessEqual(one(angles["knee.extension.l"]), 5.1)
        np.testing.assert_allclose(got[I["lAnkle"]], ankle, atol=1e-9)
        for a, b in (("lHip", "lKnee"), ("lKnee", "lAnkle")):
            old_length = np.linalg.norm(before[I[b]] - before[I[a]])
            new_length = np.linalg.norm(got[I[b]] - got[I[a]])
            self.assertAlmostEqual(new_length, old_length, places=6)


if __name__ == "__main__":
    unittest.main()
