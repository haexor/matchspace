import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import looks_surface as ls

TEXELS = sum(s.rect[2] * s.rect[3] for s in ls.SEGMENTS)
TORSO = 64 * 64   # the torso is the first segment


def standing():
    """One standing player facing +x (left of the player = +y), 1.70 m tall: joint table, name -> slot, heights."""
    names = ["lHip", "rHip", "lShoulder", "rShoulder", "head", "neck", "nose", "lElbow", "rElbow", "lWrist", "rWrist",
             "lKnee", "rKnee", "lAnkle", "rAnkle", "lHeel", "rHeel", "lToe", "rToe"]
    at = {"lHip": (0, 0.1, 0.9), "rHip": (0, -0.1, 0.9), "lShoulder": (0, 0.2, 1.45), "rShoulder": (0, -0.2, 1.45),
          "head": (0, 0, 1.7), "neck": (0, 0, 1.5), "nose": (0.1, 0, 1.65),
          "lElbow": (0, 0.25, 1.2), "rElbow": (0, -0.25, 1.2), "lWrist": (0, 0.25, 0.95), "rWrist": (0, -0.25, 0.95),
          "lKnee": (0, 0.1, 0.5), "rKnee": (0, -0.1, 0.5), "lAnkle": (0, 0.1, 0.1), "rAnkle": (0, -0.1, 0.1),
          "lHeel": (-0.05, 0.1, 0.02), "rHeel": (-0.05, -0.1, 0.02), "lToe": (0.15, 0.1, 0.02), "rToe": (0.15, -0.1, 0.02)}
    return np.array([[at[k] for k in names]], float), {k: i for i, k in enumerate(names)}, np.array([1.70])


class SegmentTest(unittest.TestCase):
    def test_unpacks_like_the_old_four_tuple(self):
        name, rect, t, profile = ls.SEGMENTS[0]
        self.assertEqual((name, rect, t), ("torso", (0, 0, 64, 64), (-0.45, 1.25)))
        self.assertEqual(len(profile), 9)

    def test_profile_is_optional(self):
        s = ls.Segment("head", (64, 64, 64, 64), (0.0, 1.0))
        self.assertIsNone(s.profile)
        self.assertEqual((s.name, s.rect, s.t), ("head", (64, 64, 64, 64), (0.0, 1.0)))


class GridTest(unittest.TestCase):
    def test_every_tile_texel_of_every_segment_exactly_once(self):
        index = np.concatenate([c["index"] for c in ls.grid()])
        self.assertEqual(len(index), TEXELS)
        self.assertEqual(len(np.unique(index)), TEXELS)

    def test_one_cell_per_segment_in_order(self):
        self.assertEqual([c["name"] for c in ls.grid()], [s.name for s in ls.SEGMENTS])

    def test_angle_runs_from_back_to_back_and_t_over_the_range(self):
        torso = ls.grid()[0]
        self.assertAlmostEqual(float(torso["theta"].min()), -np.pi + np.pi / 64)
        self.assertAlmostEqual(float(torso["theta"].max()), np.pi - np.pi / 64)
        self.assertGreater(float(torso["t"].min()), -0.45)
        self.assertLess(float(torso["t"].max()), 1.25)


class TileGeometryTest(unittest.TestCase):
    def test_covers_exactly_the_union_of_the_segments(self):
        part, frac = ls.tile_geometry()
        self.assertEqual(int((part >= 0).sum()), TEXELS)
        self.assertEqual(sorted(set(part[part >= 0].tolist())), list(range(len(ls.SEGMENTS))))
        self.assertTrue(((frac[part >= 0] > 0) & (frac[part >= 0] < 1)).all())

    def test_first_torso_texel_and_unused_texel(self):
        part, frac = ls.tile_geometry()
        self.assertEqual(part[0], 0)
        self.assertAlmostEqual(float(frac[0]), 0.5 / 64)
        self.assertEqual(part[127 * ls.TILE], -1)


class AnchorWeightsTest(unittest.TestCase):
    def test_rows_sum_to_one(self):
        m = ls.anchor_weights(ls.grid())
        self.assertEqual(m.shape, (TEXELS, len(ls.COCO_ORDER)))
        np.testing.assert_allclose(m.sum(axis=1), 1.0)

    def test_hand_end_of_a_lower_arm_follows_the_wrist(self):
        cells = ls.grid()
        m = ls.anchor_weights(cells)
        k = [c["name"] for c in cells].index("lowerarm_l")
        first, cell = sum(len(c["t"]) for c in cells[:k]), cells[k]
        end = first + int(np.argmax(cell["t"]))
        self.assertGreater(m[end, ls.JOINT_SLOT["lWrist"]], 0.9)


class UnitTest(unittest.TestCase):
    def test_gives_length_one_and_survives_zero(self):
        np.testing.assert_allclose(np.linalg.norm(ls.unit(np.array([[3.0, 4.0, 0.0]])), axis=-1), 1.0)
        self.assertEqual(ls.unit(np.zeros((1, 3))).tolist(), [[0.0, 0.0, 0.0]])

    def test_across_is_perpendicular_to_the_axis(self):
        out = ls.across(np.array([1.0, 1.0, 1.0]), np.array([0.0, 0.0, 1.0]))
        self.assertAlmostEqual(float(out @ np.array([0.0, 0.0, 1.0])), 0.0)
        self.assertAlmostEqual(float(np.linalg.norm(out)), 1.0)


class SurfaceTest(unittest.TestCase):
    def test_shapes_and_unit_normals(self):
        J, n, height = standing()
        pts, nrm = ls.surface(J, n, height, ls.grid())
        self.assertEqual(pts.shape, (1, TEXELS, 3))
        np.testing.assert_allclose(np.linalg.norm(nrm, axis=-1), 1.0, atol=1e-9)

    def test_front_of_the_torso_lies_in_front_of_the_axis(self):
        J, n, height = standing()
        cells = ls.grid()
        pts, nrm = ls.surface(J, n, height, cells)
        mid = (cells[0]["theta"] > -0.2) & (cells[0]["theta"] < 0.2) & (cells[0]["t"] > 0.2) & (cells[0]["t"] < 0.8)
        self.assertGreater(float(pts[0, :TORSO][mid, 0].min()), 0.05)
        self.assertGreater(float(nrm[0, :TORSO][mid, 0].min()), 0.9)

    def test_yaw_turns_only_the_torso(self):
        J, n, height = standing()
        cells = ls.grid()
        plain, _ = ls.surface(J, n, height, cells)
        turned, _ = ls.surface(J, n, height, cells, np.array([np.pi]))
        self.assertFalse(np.allclose(plain[:, :TORSO], turned[:, :TORSO]))
        np.testing.assert_allclose(plain[:, TORSO:], turned[:, TORSO:])
        full, _ = ls.surface(J, n, height, cells, np.array([2 * np.pi]))
        np.testing.assert_allclose(plain, full, atol=1e-9)


if __name__ == "__main__":
    unittest.main()
