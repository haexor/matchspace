"""body_volumes: the 12 body volumes of a player and their overlap with another player's (023 T005)."""
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
from tests.test_pose_selfcontact import standing
import body_volumes as bv
import pose_limits

LENGTHS = pose_limits.bone_lengths(1.75)


def player(x=0.0, y=0.0):
    p = standing(1)[0]
    p[:, 0] += x
    p[:, 1] += y
    return p


class VolumesTest(unittest.TestCase):
    def test_twelve_parts_with_their_end_points(self):
        c = bv.capsules(player())
        self.assertEqual(c.shape, (12, 2, 3))
        self.assertEqual(len(bv.NAMES), 12)
        np.testing.assert_allclose(c[bv.NAMES.index("head"), 0], c[bv.NAMES.index("head"), 1])   # a sphere

    def test_stature_follows_from_the_bone_lengths_and_scales_the_radii(self):
        self.assertAlmostEqual(bv.stature(LENGTHS), 1.75, places=6)
        small = pose_limits.bone_lengths(1.4)
        np.testing.assert_allclose(bv.radii(small), bv.radii(LENGTHS) * 1.4 / 1.75)


class OverlapTest(unittest.TestCase):
    r = bv.radii(LENGTHS)

    def test_players_a_metre_apart_do_not_overlap(self):
        depth, _, _, _ = bv.overlap(player(), self.r, player(x=1.0), self.r)
        self.assertLess(depth, 0)

    def test_shoulder_to_shoulder_too_close_overlaps_by_the_missing_distance(self):
        # trunks 0.2 m apart: the trunk capsules (0.115 m each) overlap by 0.03 m, the arms beside them more
        depth, a, b, way = bv.overlap(player(), self.r, player(y=0.2), self.r)
        self.assertGreaterEqual(depth, 0.03 - 1e-9)
        np.testing.assert_allclose(way, [0.0, 1.0], atol=1e-6)

    def test_a_head_in_a_shoulder_overlaps(self):
        # a player 0.25 m shorter, head just behind the first one's left shoulder (the owner's screenshot); close bodies overlap in
        # several parts, so the head against the upper arm is checked on its own
        short = player(x=0.18, y=0.08)
        short[:, 2] -= 0.25
        depth, _, _, _ = bv.overlap(short, self.r, player(), self.r)
        self.assertGreater(depth, 0)
        head, arm = bv.NAMES.index("head"), bv.NAMES.index("upperArm.l")
        a, b = bv.capsules(short)[head], bv.capsules(player())[arm]
        _, _, d = bv.segment_distance(a[0], a[1], b[0], b[1])
        self.assertLess(float(d), self.r[head] + self.r[arm])

    def test_segment_distance_of_crossing_and_parallel_segments(self):
        z = np.zeros(3)
        _, _, d = bv.segment_distance(z, np.array([1.0, 0, 0]), np.array([0.5, -1, 0.3]), np.array([0.5, 1, 0.3]))
        self.assertAlmostEqual(float(d), 0.3)
        _, _, d = bv.segment_distance(z, np.array([1.0, 0, 0]), np.array([2.0, 0.2, 0]), np.array([3.0, 0.2, 0]))
        self.assertAlmostEqual(float(d), np.hypot(1.0, 0.2))


if __name__ == "__main__":
    unittest.main()
