"""range_projection.project: bone directions brought into the joint ranges (feature 027 T027)."""
import unittest

import numpy as np

from tests import helpers
import joint_angles
import joint_ranges
import pose_limits
import range_projection as rp

TABLE = joint_ranges.load()


def directions(joints):
    return pose_limits.directions_of(np.asarray(joints, float)[None])


def worst(d):
    """Largest excess (degrees) over the scene entries of a pose built from directions d (1, 20, 3)."""
    over = joint_ranges.excess(joint_angles.angles(pose_limits.build(d, {k: 0.3 for k in rp.I if k != "pelvis"})), TABLE)
    values = [float(np.nanmax(v)) for v in over.values() if np.isfinite(v).any()]
    return max(values), max(over, key=lambda k: np.nan_to_num(over[k], nan=-1e9).max())


class ProjectTest(unittest.TestCase):
    def setUp(self):
        self.poses = helpers.fixture()["poses"]

    def test_a_pose_inside_the_ranges_stays_unchanged(self):
        inside = [p for p in self.poses if worst(directions(p["joints"]))[0] <= 0]
        self.assertGreater(len(inside), 3)
        for pose in inside:
            d = directions(pose["joints"])
            np.testing.assert_allclose(rp.project(d, TABLE), d, atol=1e-9, err_msg=pose["name"])

    def test_a_pose_outside_lands_on_the_border(self):
        outside = [p for p in self.poses if worst(directions(p["joints"]))[0] > 0.1]
        self.assertGreater(len(outside), 3)
        for pose in outside:
            excess, key = worst(rp.project(directions(pose["joints"]), TABLE))
            self.assertLessEqual(excess, 0.1, f"{pose['name']}: {key} {excess:.2f}° beyond")

    def test_the_projection_is_continuous(self):
        rng = np.random.default_rng(3)
        for pose in self.poses:
            d = directions(pose["joints"])
            nudge = pose_limits.directions_of(pose_limits.build(d, {k: 0.3 for k in rp.I if k != "pelvis"})
                                              + rng.normal(0, 1e-4, (1, 20, 3)))
            change_in = np.nanmax(np.linalg.norm(nudge - d, axis=-1))
            change_out = np.nanmax(np.linalg.norm(rp.project(nudge, TABLE) - rp.project(d, TABLE), axis=-1))
            self.assertLess(change_out, 50 * change_in + 1e-6, pose["name"])

    def test_directions_stay_unit_and_nan_rows_stay(self):
        d = np.concatenate([directions(p["joints"]) for p in self.poses] + [np.full((1, 20, 3), np.nan)])
        out = rp.project(d, TABLE)
        lengths = np.linalg.norm(out[:-1, 1:], axis=-1)
        np.testing.assert_allclose(lengths, 1.0, atol=1e-9)
        self.assertTrue(np.isnan(out[-1]).all())

    def test_folded_toes_are_lifted_off_the_shin(self):
        pose = next(p for p in self.poses if "toes folded" in p["name"])
        d = rp.project(directions(pose["joints"]), TABLE)
        a = joint_angles.angles(pose_limits.build(d, {k: 0.3 for k in rp.I if k != "pelvis"}))
        self.assertLessEqual(float(a["ankle.dorsiflexion.l"][0]), 30.0 + 0.1)


if __name__ == "__main__":
    unittest.main()
