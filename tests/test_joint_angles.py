"""Tests of tools/joint_angles.py on the shared fixture tests/fixtures/joint-angles.json (feature 027, T007)."""
import unittest

import numpy as np

from tests.helpers import fixture  # also makes tools/ importable
import joint_angles  # noqa: E402
from synth_poses import NAMES  # noqa: E402

FIXTURE = fixture()


def mirrored(joints):
    """The pose mirrored left <-> right (y negated, l and r joints swapped)."""
    j = np.asarray(joints, float) * [1, -1, 1]
    swap = [NAMES.index(("r" + n[1:]) if n[0] == "l" and n[1].isupper() else ("l" + n[1:]) if n[0] == "r" and n[1].isupper() else n) for n in NAMES]
    return j[swap]


class JointAnglesTest(unittest.TestCase):
    def test_fixture_names_match_the_skeleton(self):
        self.assertEqual(FIXTURE["names"], NAMES)

    def test_every_fixture_pose_reads_its_angles(self):
        for pose in FIXTURE["poses"]:
            got = joint_angles.angles(np.array(pose["joints"]))
            for key, want in pose["expected"].items():
                with self.subTest(pose=pose["name"], key=key):
                    value = float(got[key])
                    if want is None:
                        self.assertTrue(np.isnan(value), f"{value} should be undefined")
                    else:
                        self.assertAlmostEqual(value, want, delta=FIXTURE["tolerance"])

    def test_mirrored_poses_give_the_same_angles_on_the_other_side(self):
        for pose in FIXTURE["poses"]:
            a = joint_angles.angles(np.array(pose["joints"]))
            b = joint_angles.angles(mirrored(pose["joints"]))
            for key, value in a.items():
                other = key[:-1] + {"l": "r", "r": "l"}[key[-1]] if key[-2] == "." and key[-1] in "lr" else key
                with self.subTest(pose=pose["name"], key=key):
                    np.testing.assert_allclose(b[other], value, atol=1e-6, equal_nan=True)

    def test_turns_are_undefined_with_straight_joints(self):
        got = joint_angles.angles(np.array(FIXTURE["poses"][0]["joints"]))
        for key in ("hip.internalRotation.l", "shoulder.externalRotation.l"):   # the foot turn is read at every bend (028 R1)
            self.assertTrue(np.isnan(got[key]), key)

    def test_horizontal_adduction_is_undefined_for_an_overhead_arm(self):
        j = np.array(FIXTURE["poses"][0]["joints"], dtype=float)
        shoulder = NAMES.index("lShoulder")
        elbow = NAMES.index("lElbow")
        wrist = NAMES.index("lWrist")
        direction = np.array([0.01, -0.1, 0.995])
        direction /= np.linalg.norm(direction)
        j[elbow] = j[shoulder] + 0.28 * direction
        j[wrist] = j[elbow] + 0.25 * direction
        self.assertTrue(np.isnan(joint_angles.angles(j)["shoulder.horizontalAdduction.l"]))

    def test_missing_joints_give_no_angle_and_no_error(self):
        j = np.array([FIXTURE["poses"][1]["joints"]] * 3, float)
        j[1] = np.nan
        got = joint_angles.angles(j)
        for key, value in got.items():
            self.assertEqual(value.shape, (3,), key)
            self.assertTrue(np.isnan(value[1]), key)
        self.assertAlmostEqual(float(got["knee.flexion.l"][0]), 90, delta=0.1)

    def test_batches_of_players_and_frames(self):
        j = np.array([[p["joints"] for p in FIXTURE["poses"][:4]]] * 2, float)
        got = joint_angles.angles(j)
        self.assertEqual(got["ankle.dorsiflexion.l"].shape, (2, 4))


if __name__ == "__main__":
    unittest.main()
