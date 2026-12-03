"""check_motion.balance: a foot on its toe with the heel up supports the body; the pipeline's lean keeps the older ankle rule (023 US2)."""
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import check_motion
import pose_limits
from synth_poses import NAMES

I = {n: i for i, n in enumerate(NAMES)}
FPS = 25


class SoleSupportTest(unittest.TestCase):
    def test_a_foot_on_its_toe_supports_with_the_sole_rule_only(self):
        T = 30
        d = np.zeros((T, 20, 3))
        d[:, :, 2] = -1.0                                   # every bone hangs down: a straight standing figure
        for up in ("neck", "head", "nose"):
            d[:, I[up]] = (0, 0, 1.0)
        for side, y in (("l", 1.0), ("r", -1.0)):
            d[:, I[side + "Hip"]] = (0, y, 0)
            d[:, I[side + "Shoulder"]] = (0, y, 0)
            d[:, I[side + "Toe"]] = (1.0, 0, 0)
        j = pose_limits.build(d, pose_limits.bone_lengths(1.75))
        j[:, I["rAnkle"], 2] = j[:, I["rHeel"], 2] = j[:, I["rToe"], 2] = 0.5    # the right foot is lifted
        j[:, I["lAnkle"], 2] += 0.12                                              # the left one stands on its toe, heel up
        j[:, I["lHeel"], 2] += 0.12
        xy = np.zeros((T, 1, 2))
        sole, _ = check_motion.balance(j[:, None].copy(), I, xy, FPS)
        ankle, _ = check_motion.balance(j[:, None].copy(), I, xy, FPS, sole=False)
        self.assertTrue(np.isfinite(sole[2:-2]).all())             # (the ends have no acceleration)
        self.assertTrue(np.isnan(ankle).all())               # no foot counts: no support point


if __name__ == "__main__":
    unittest.main()
