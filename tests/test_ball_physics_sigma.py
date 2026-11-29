import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import ball_physics as bp
from tests.test_ball_physics import flight, rays_to

NOISE = 2e-4          # rad per axis perpendicular to the viewing ray, well above bp.NOISE_FLOOR_RAD


def expected_sigma(origins, dirs, t, ranges, noise: float) -> float:
    """Largest height uncertainty over the times that the known noise gives: sigma^2 (A^T A)^-1 propagated to the height."""
    t0 = float(t.mean())
    A, _ = bp._equations(origins, dirs, t, ranges, "flight", t0)
    cov = noise ** 2 * np.linalg.pinv(A.T @ A)
    return float(np.sqrt(np.maximum([cov[2, 2] + (ti - t0) ** 2 * cov[5, 5] + 2 * (ti - t0) * cov[2, 5] for ti in t], 0.0)).max())


class HeightUncertaintyTest(unittest.TestCase):
    """Each observation gives two independent equations (the ray direction has two degrees of freedom), not three: the flight has 6 unknowns."""

    def estimate(self, n: int) -> tuple:
        t, pts = flight([5, -15, 0.11], [8, 3, 8], n)
        exact = rays_to(pts)
        want = expected_sigma(exact[0], exact[1], t, exact[2], NOISE)
        got = [bp.fit(*rays_to(pts, noise=NOISE, seed=s)[:2], t, exact[2], "flight") for s in range(60)]
        return float(np.mean([f.z_sigma for f in got])), want

    def test_estimated_sigma_matches_the_noise_that_went_in(self):
        for n in (12, 20, 40):
            got, want = self.estimate(n)
            self.assertAlmostEqual(got / want, 1.0, delta=0.08, msg=f"n={n}")

    def test_few_observations_are_not_flattered(self):
        got, want = self.estimate(12)                     # 24 equations for 6 unknowns: 18 degrees of freedom, not 30
        self.assertGreater(got / want, 0.9)


if __name__ == "__main__":
    unittest.main()
