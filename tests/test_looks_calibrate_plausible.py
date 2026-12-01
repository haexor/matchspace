"""A calibrated tint must stay plausible for its attribute (tools/looks_calibrate.py; 019 T044)."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import looks_calibrate as lc  # noqa: E402


class Plausible(unittest.TestCase):
    def test_skin(self):
        for rgb in ([182, 131, 112], [120, 80, 60], [70, 45, 35], [230, 190, 170]):
            self.assertTrue(lc.plausible("skin", rgb), rgb)
        for rgb in ([142, 148, 80], [123, 110, 92], [114, 0, 0], [40, 40, 40]):       # yellow-green, grey, kit red, shadow
            self.assertFalse(lc.plausible("skin", rgb), rgb)

    def test_hair_and_boots(self):
        self.assertTrue(lc.plausible("hair", [55, 44, 30]))
        self.assertFalse(lc.plausible("hair", [40, 70, 30]))
        self.assertTrue(lc.plausible("boots", [30, 200, 40]))

    def test_implausible_step_keeps_the_old_tint(self):
        meta = {"looks": {"skin": {"a": [180, 126, 103]}}}
        changed = lc.apply_steps(meta, {("a", "skin"): np.array([0.6, 1.2, 0.5])})
        self.assertEqual(changed, [])
        self.assertEqual(meta["looks"]["skin"]["a"], [180, 126, 103])


if __name__ == "__main__":
    unittest.main()
