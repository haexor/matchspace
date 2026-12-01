"""Light from the players' shadows (tools/light_estimate.py; 019 T049)."""
import math
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import light_estimate as le  # noqa: E402


def synthetic(azimuth_shadow_deg, length, width=0.3, ramp=0.2, contrast=0.6):
    """Ground disc around a foot point: a shadow strip from the foot in direction azimuth_shadow_deg, `length` long and `width` wide, whose
    darkening falls linearly to nothing over `ramp` m at its sides and its tip. Returns offsets, mask, ratio."""
    offsets = le.disc()
    a = math.radians(azimuth_shadow_deg)
    axis = np.array([math.cos(a), math.sin(a)])
    along, across = offsets @ axis, offsets @ np.array([-axis[1], axis[0]])
    side = np.clip((width / 2 + ramp / 2 - np.abs(across)) / ramp, 0, 1)
    tip = np.clip((length + ramp / 2 - along) / ramp, 0, 1) * (along >= 0)
    ratio = 1.0 - (1.0 - contrast) * side * tip
    seen = np.stack([ratio * 100, ratio * 120, ratio * 80], axis=1)
    background = np.tile([100.0, 120.0, 80.0], (len(offsets), 1))
    mask, r = le.shadow_mask(seen, background)
    return offsets, mask, r


class ShadowShape(unittest.TestCase):
    def test_azimuth_elevation_and_penumbra(self):
        offsets, mask, ratio = synthetic(azimuth_shadow_deg=30.0, length=2.0)
        s = le.shadow_shape(offsets, mask, ratio, height=1.6)
        self.assertFalse(s["contact"])
        self.assertAlmostEqual(s["sunAzimuthDeg"], 210.0, delta=3.0)           # the sun stands opposite the shadow
        self.assertAlmostEqual(s["lengthM"], 2.0, delta=0.08)
        self.assertAlmostEqual(s["elevationDeg"], math.degrees(math.atan2(1.6, 2.0)), delta=1.5)
        self.assertAlmostEqual(s["penumbraM"], 0.8 * 0.2, delta=0.06)            # 10-90 % of a linear ramp of 0.2 m
        self.assertAlmostEqual(s["contrast"], 0.6, delta=0.02)

    def test_round_contact_shadow_has_no_direction(self):
        offsets = le.disc()
        r = np.hypot(offsets[:, 0], offsets[:, 1])
        ratio = np.where(r < 0.35, 0.82, 1.0)
        s = le.shadow_shape(offsets, ratio < 0.9, ratio, 1.6)
        self.assertEqual(s, {"contact": True, "contrast": 0.82})

    def test_other_colour_is_not_shadow(self):
        seen = np.array([[60.0, 60.0, 60.0]])                       # darker but grey on green grass: a dark sock, not a shadow
        mask, _ = le.shadow_mask(seen, np.array([[100.0, 120.0, 80.0]]))
        self.assertFalse(mask[0])

    def test_sky_share_from_contrast(self):
        # A / (A + S sin e) = c: with A = 0.4, S = 1, e = 30° the contrast is 0.4 / 0.9
        self.assertAlmostEqual(le.sky_share(0.4 / (0.4 + math.sin(math.radians(30)))), 0.4 / 0.9)
        self.assertEqual(le.sky_share(1.3), 1.0)


def shape(azimuth, elevation=40.0):
    return {"contact": False, "contrast": 0.6, "sunAzimuthDeg": azimuth, "elevationDeg": elevation, "lengthM": 1.9, "penumbraM": 0.15}


class Aggregate(unittest.TestCase):
    def test_overcast_without_enough_shadows(self):
        shapes = [shape(200.0)] * (le.MIN_SHADOW_FRAMES - 1) + [{"contact": True, "contrast": 0.84}] * 50 + [None] * 5
        light = le.aggregate(shapes, frames=50)
        self.assertEqual(light["source"], "default")
        self.assertIsNone(light["sun"])
        self.assertEqual(light["reason"], "no shadows found: overcast")
        self.assertEqual(light["evidence"]["playerShadows"], le.MIN_SHADOW_FRAMES - 1)
        self.assertEqual(le.validate(light), [])

    def test_measured_sun_across_north(self):
        shapes = [shape(355.0)] * 15 + [shape(5.0)] * 15                  # the circular mean of 355° and 5° is 0°, not 180°
        light = le.aggregate(shapes, frames=40, goal={"sunAzimuthDeg": 2.0, "elevationDeg": 38.0})
        self.assertEqual(light["source"], "measured")
        self.assertLess(min(light["sun"]["azimuthDeg"], 360 - light["sun"]["azimuthDeg"]), 0.5)
        self.assertAlmostEqual(light["sun"]["spreadDeg"], 5.0, delta=0.3)
        self.assertEqual(light["sun"]["samples"], 30)
        self.assertAlmostEqual(light["ambient"]["share"], 0.6)
        self.assertEqual(light["evidence"]["goalShadow"]["sunAzimuthDeg"], 2.0)
        self.assertEqual(le.validate(light), [])

    def test_validation(self):
        bad = {"source": "measured", "sun": {"azimuthDeg": 360.0, "elevationDeg": 90.0}, "ambient": {"share": 1.2}}
        self.assertEqual(len(le.validate(bad)), 3)


class Grade(unittest.TestCase):
    def test_fit_recovers_a_grade_despite_outliers(self):
        rng = np.random.default_rng(1)
        render = rng.uniform(0.1, 0.9, (5000, 3))
        m = np.array([[1.05, 0.02, 0.0], [0.0, 0.95, 0.03], [0.01, 0.0, 0.9]])
        video = render @ m.T + np.array([0.02, -0.01, 0.03])
        video[:250] = rng.uniform(0, 1, (250, 3))                            # players in the video only
        g = le.fit_grade(render, video)
        np.testing.assert_allclose(g["matrix"], m, atol=0.01)
        np.testing.assert_allclose(g["offset"], [0.02, -0.01, 0.03], atol=0.01)

    def test_grade_only_above_the_tolerance(self):
        self.assertFalse(le.needs_grade(le.PITCH_DE - 0.1))
        self.assertTrue(le.needs_grade(le.PITCH_DE + 0.1))
        self.assertFalse(le.needs_grade(None))


if __name__ == "__main__":
    unittest.main()
