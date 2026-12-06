"""pose_limits.limit_directions keeps the range table (feature 027 T029)."""
import unittest

import numpy as np

from tests import helpers
import joint_angles
import joint_ranges
import pose_limits

TABLE = joint_ranges.load()
LENGTHS = pose_limits.bone_lengths(1.75)


def excess_after(joints, freedom=None):
    d = pose_limits.limit_directions(pose_limits.directions_of(np.asarray(joints, float)[None]), freedom=freedom)
    over = joint_ranges.excess(joint_angles.angles(pose_limits.build(d, LENGTHS)), TABLE)
    return {k: float(v[0]) for k, v in over.items() if np.isfinite(v[0])}


class LimitDirectionsRangesTest(unittest.TestCase):
    def test_every_fixture_pose_ends_within_the_table(self):
        for pose in helpers.fixture()["poses"]:
            for freedom in (None, np.ones(1)):
                over = excess_after(pose["joints"], freedom)
                key = max(over, key=over.get)
                self.assertLessEqual(over[key], 0.1, f"{pose['name']}: {key} {over[key]:.2f}° beyond")

    def test_the_foot_is_brought_into_range_not_copied_with_the_shank(self):
        pose = next(p for p in helpers.fixture()["poses"] if "toes folded" in p["name"])
        d0 = pose_limits.directions_of(np.asarray(pose["joints"], float)[None])
        a0 = joint_angles.angles(pose_limits.build(d0, LENGTHS))
        self.assertGreater(float(a0["ankle.dorsiflexion.l"][0]), 40)
        self.assertLessEqual(excess_after(pose["joints"])["ankle.dorsiflexion.l"], 0.1)

    def test_a_random_crowd_of_poses_ends_within_the_table(self):
        rng = np.random.default_rng(7)
        base = np.asarray(helpers.fixture()["poses"][0]["joints"], float)
        poses = base[None] + rng.normal(0, 0.12, (200, 20, 3))
        poses[:, 0] = base[0]
        d = pose_limits.limit_directions(pose_limits.directions_of(poses), max_lean=np.pi)
        over = joint_ranges.excess(joint_angles.angles(pose_limits.build(d, LENGTHS)), TABLE)
        worst = max(float(np.nanmax(v)) for v in over.values() if np.isfinite(v).any())
        self.assertLessEqual(worst, 0.1)


if __name__ == "__main__":
    unittest.main()
