import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import ball_gapfill as g

NAN = np.nan


def track(n, known, step=4.0):
    """Ball that moves by `step` pixels per frame in u; only the frames in `known` are set."""
    pix = np.full((n, 3), NAN)
    for f in known:
        pix[f] = (0, 100.0 + step * f, 200.0)
    return pix


class VelocityTest(unittest.TestCase):
    def spot(self, known_frames, f):
        pix = track(40, known_frames)
        return g.expected(pix, ~np.isnan(pix[:, 0]), f)

    def test_velocity_from_the_adjacent_find(self):
        self.assertAlmostEqual(self.spot([9, 10], 12)[1], 100.0 + 4.0 * 12)

    def test_velocity_reaches_over_a_gap_of_unseen_frames_up_to_VEL_FRAMES(self):
        for back in range(2, g.VEL_FRAMES + 1):
            self.assertAlmostEqual(self.spot([10 - back, 10], 12)[1], 100.0 + 4.0 * 12, msg=f"{back} frames back")

    def test_a_find_further_back_than_VEL_FRAMES_gives_no_velocity(self):
        self.assertAlmostEqual(self.spot([10 - g.VEL_FRAMES - 1, 10], 12)[1], 100.0 + 4.0 * 10)   # stays where it was last seen

    def test_the_nearest_find_wins(self):
        pix = track(40, [7, 9, 10])
        pix[7, 1] = 0.0                                  # an older, wrong find must not be used when a nearer one exists
        self.assertAlmostEqual(g.expected(pix, ~np.isnan(pix[:, 0]), 12)[1], 100.0 + 4.0 * 12)

    def test_after_the_gap_the_velocity_comes_from_the_find_behind(self):
        pix = track(40, [20, 22])
        got = g.expected(pix, ~np.isnan(pix[:, 0]), 18)   # backwards: x = 20, nearest find behind it in time is 22
        self.assertAlmostEqual(got[1], 100.0 + 4.0 * 18)

    def test_other_lens_gives_no_velocity(self):
        pix = track(40, [8, 10])
        pix[8, 0] = 1
        got = g.expected(pix, ~np.isnan(pix[:, 0]), 12)
        self.assertAlmostEqual(got[1], 100.0 + 4.0 * 10)


if __name__ == "__main__":
    unittest.main()
