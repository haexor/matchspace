import math
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import pose_limits as pl
from synth_poses import I
from tests.test_motion_signals import standing, tilt_pelvis


def pelvis_tilt(d):
    """Hip line against the plane square to the trunk (deg)."""
    hips = d[:, I["lHip"]] - d[:, I["rHip"]]
    hips /= np.linalg.norm(hips, axis=1, keepdims=True)
    return np.degrees(np.arcsin((hips * d[:, I["neck"]]).sum(-1)))


def with_legs(d):
    d = d.copy()
    for s in "lr":
        d[:, I[s + "Knee"]] = d[:, I[s + "Ankle"]] = (0, 0, -1)
        d[:, I[s + "Heel"]], d[:, I[s + "Toe"]] = (0, -0.6, -0.8), (0, 1, 0)
        d[:, I[s + "Elbow"]] = d[:, I[s + "Wrist"]] = (0, 0, -1)
    d[:, I["head"]], d[:, I["nose"]] = (0, 0, 1), (0, 0.95, -0.3)
    return d


class PelvisTiltTest(unittest.TestCase):
    def test_a_hip_drop_within_the_human_range_is_kept(self):
        d = with_legs(tilt_pelvis(standing(3), np.array([0.0, 12.0, -8.0])))
        np.testing.assert_allclose(pelvis_tilt(pl.limit_directions(d)), [0, 12, -8], atol=1e-6)

    def test_a_tilt_beyond_the_range_is_capped(self):
        d = with_legs(tilt_pelvis(standing(2), np.array([30.0, -45.0])))
        np.testing.assert_allclose(pelvis_tilt(pl.limit_directions(d)), [20, -20], atol=1e-6)

    def test_hips_stay_opposite_unit_vectors(self):
        out = pl.limit_directions(with_legs(tilt_pelvis(standing(1), np.array([10.0]))))
        np.testing.assert_allclose(out[:, I["lHip"]], -out[:, I["rHip"]])
        self.assertAlmostEqual(float(np.linalg.norm(out[0, I["lHip"]])), 1.0)

    def test_tilt_is_measured_against_a_leaning_trunk(self):
        d = with_legs(standing(1))
        r = math.radians(15)
        d[:, I["neck"]] = (math.sin(r), 0, math.cos(r))      # trunk leans sideways, hips stay level in the world
        tilt = pelvis_tilt(pl.limit_directions(d))
        self.assertAlmostEqual(abs(float(tilt[0])), 15.0, delta=0.5)   # level hips under a trunk leaning 15° = 15° against the trunk


if __name__ == "__main__":
    unittest.main()
