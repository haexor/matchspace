import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import template_hem as th


def tube(hem_front, hem_side, top=0.6, radius=0.15, step=0.01, around=72):
    """A shirt-like tube (z up) whose hem lies at hem_front in front and back (y) and hangs down to hem_side at the sides (x)."""
    angles = np.linspace(-np.pi, np.pi, around, endpoint=False)
    points = []
    for a in angles:
        hem = hem_side + (hem_front - hem_side) * np.sin(a) ** 2
        for z in np.arange(hem, top + 1e-9, step):
            points.append((radius * np.cos(a), radius * np.sin(a), z))
    return np.array(points)


class AboveHem(unittest.TestCase):
    def test_height_is_taken_against_the_hem_in_the_points_direction(self):
        p = tube(hem_front=0.10, hem_side=0.05)
        h = th.above_hem(p)
        front = np.abs(p[:, 1]) > 0.149
        side = np.abs(p[:, 0]) > 0.149
        self.assertAlmostEqual(h[front].min(), 0.0, places=6)
        self.assertAlmostEqual(h[side].min(), 0.0, places=6)
        # a point at 0.10 m in front sits on its hem, one at 0.10 m at the side 5 cm above it
        self.assertAlmostEqual(h[front & np.isclose(p[:, 2], 0.10)].max(), 0.0, places=6)
        self.assertAlmostEqual(h[side & np.isclose(p[:, 2], 0.10)].min(), 0.05, places=6)


class TrunkShare(unittest.TestCase):
    def test_the_hem_keeps_the_legs_and_the_trunk_holds_everything_above(self):
        p = tube(hem_front=0.10, hem_side=0.10)
        share = th.trunk_share(p)
        at_hem = np.isclose(p[:, 2], 0.10)
        high = p[:, 2] >= 0.10 + th.HEM_RISE
        self.assertTrue(np.allclose(share[at_hem], 1 - th.HEM_LEGS))
        self.assertTrue(np.allclose(share[high], 1.0))

    def test_the_share_rises_steadily_from_the_hem(self):
        p = tube(hem_front=0.10, hem_side=0.10)
        front = (np.abs(p[:, 1]) > 0.149) & (p[:, 1] > 0)
        order = np.argsort(p[front, 2])
        self.assertTrue(np.all(np.diff(th.trunk_share(p)[front][order]) >= -1e-12))

    def test_shares_stay_between_zero_and_one(self):
        share = th.trunk_share(tube(hem_front=0.12, hem_side=0.04))
        self.assertTrue(np.all((share >= 0) & (share <= 1)))


class HemZone(unittest.TestCase):
    def test_zone_reaches_the_margin_above_the_rise(self):
        p = tube(hem_front=0.10, hem_side=0.10)
        zone = th.hem_zone(p)
        limit = 0.10 + th.HEM_RISE + th.SMOOTH_MARGIN
        self.assertTrue(np.all(zone[p[:, 2] <= limit - 1e-6]))
        self.assertFalse(np.any(zone[p[:, 2] >= limit + 0.01 - 1e-6]))


if __name__ == "__main__":
    unittest.main()
