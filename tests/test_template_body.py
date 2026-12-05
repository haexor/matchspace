import json
import unittest
from pathlib import Path

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import body_model as bm
import template_body as tb
from synth_poses import I, NAMES

RNG = np.random.default_rng(3)


def tube(a, b, r0, r1, n=4000):
    """Points on the surface of a cone frustum from a (radius r0) to b (radius r1)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    axis = (b - a) / np.linalg.norm(b - a)
    side = np.cross(axis, [1.0, 0, 0] if abs(axis[0]) < 0.9 else [0, 1.0, 0])
    side /= np.linalg.norm(side)
    up = np.cross(axis, side)
    s, angle = RNG.uniform(0, 1, n), RNG.uniform(0, 2 * np.pi, n)
    r = r0 + s * (r1 - r0)
    return a + np.outer(s, b - a) + (r * np.cos(angle))[:, None] * side + (r * np.sin(angle))[:, None] * up


class LimbTest(unittest.TestCase):
    def test_a_calf_bulge_is_followed_by_more_stations(self):
        a, b = np.array([0, 0, 0.5]), np.array([0, 0, 0.1])
        bulge = np.concatenate([tube(a, a + 0.5 * (b - a), 0.04, 0.06), tube(a + 0.5 * (b - a), b, 0.06, 0.03)])
        shares, radius, _ = tb.fit_limb(bulge, a, b, 3)
        self.assertEqual(len(shares), 3)
        self.assertGreater(radius[1], radius[0])
        self.assertGreater(radius[1], radius[2])
        self.assertEqual(shares, sorted(shares))

    def test_a_calf_behind_the_bone_moves_the_stations_behind_it(self):
        a, b = np.array([0, 0, 0.5]), np.array([0, 0, 0.1])
        calf = tube(a + (0, 0.03, 0), b + (0, 0.03, 0), 0.05, 0.05)                      # flesh centred 3 cm behind the bone (front is -y)
        _, radius, offset = tb.fit_limb(calf, a, b, 3, frame=(np.array([0, -1.0, 0]), np.array([1.0, 0, 0])))
        for (forward, side), r in zip(offset, radius):
            self.assertAlmostEqual(forward, -0.03, delta=0.004)                           # behind: negative forward
            self.assertAlmostEqual(side, 0.0, delta=0.004)
            self.assertAlmostEqual(r, 0.05, delta=0.004)

    def test_a_cylinder_gives_a_capsule_of_its_radius(self):
        share, radius, _ = tb.fit_limb(tube([0, 0, 1], [0, 0, 0.6], 0.05, 0.05), [0, 0, 1], [0, 0, 0.6])
        np.testing.assert_allclose(radius, [0.05, 0.05], atol=0.002)
        self.assertAlmostEqual(share[0], 0.05 / 0.4, delta=0.02)          # the round end reaches the cylinder's end
        self.assertAlmostEqual(share[1], 1 - 0.05 / 0.4, delta=0.02)

    def test_a_cone_gives_a_tapered_capsule(self):
        _, radius, _ = tb.fit_limb(tube([0, 0, 1], [0, 0, 0.6], 0.08, 0.04), [0, 0, 1], [0, 0, 0.6])
        self.assertGreater(radius[0], radius[1] + 0.02)
        self.assertLess(radius[0], 0.08 + 0.002)
        self.assertGreater(radius[1], 0.04)

    def test_a_hand_beyond_the_wrist_gets_shares_above_one(self):
        share, _, _ = tb.fit_limb(tube([0.5, 0, 1], [0.6, 0, 1], 0.03, 0.03), [0.25, 0, 1], [0.5, 0, 1])
        self.assertGreater(share[0], 1.0)
        self.assertGreater(share[1], share[0])


class TrunkHeadTest(unittest.TestCase):
    def test_an_oval_trunk_gives_capsules_of_half_its_depth_reaching_its_sides(self):
        z = RNG.uniform(0.9, 1.5, 20000)
        angle = RNG.uniform(0, 2 * np.pi, 20000)
        points = np.stack([0.16 * np.cos(angle), 0.10 * np.sin(angle), z], axis=1)       # half-width 0.16, half-depth 0.10
        frame, radius = tb.fit_trunk(points, [0, 0, 0.9], [0, 0, 1.5], 0.1, 0.2, 0.5)
        self.assertAlmostEqual(radius[0], 0.10, delta=0.005)
        half = 0.5 * 0.1 + 0.5 * 0.2
        self.assertAlmostEqual(frame["left"] * half + radius[0], 0.16, delta=0.005)    # the round end reaches the side
        self.assertAlmostEqual(frame["right"], frame["left"], delta=0.02)
        self.assertAlmostEqual(frame["forward"], 0.0, delta=0.005)

    def test_an_upright_skull_gives_an_upright_capsule_above_the_neck(self):
        z = RNG.uniform(1.53, 1.77, 8000)                                                  # 24 cm high, 9 cm round, 2 cm in front of the neck
        angle = RNG.uniform(0, 2 * np.pi, 8000)
        points = np.stack([0.09 * np.cos(angle), -0.02 + 0.09 * np.sin(angle), z], axis=1)
        ends, radius = tb.fit_head(points, [0, 0, 1.5])
        self.assertEqual(len(ends), 2)
        for (left, up, forward), r in zip(ends, radius):
            self.assertAlmostEqual(left, 0.0, delta=0.005)
            self.assertAlmostEqual(forward, 0.02, delta=0.005)                             # in front of the neck
            self.assertAlmostEqual(r, 0.09, delta=0.005)
        self.assertGreater(ends[1][1], ends[0][1] + 0.03)                                    # upright, above the neck


class ReportTest(unittest.TestCase):
    def test_the_fit_report_measures_the_skin_against_the_volume(self):
        points = tube([0, 0, 1], [0, 0, 0.6], 0.05, 0.05)
        self.assertEqual(tb.fit_report(points, [[0, 0, 1]], [[0, 0, 0.6]], [[0.05, 0.05]])["within1cm"], 1.0)
        fat = tb.fit_report(points, [[0, 0, 1]], [[0, 0, 0.6]], [[0.07, 0.07]])
        self.assertEqual(fat["within1cm"], 0.0)
        self.assertAlmostEqual(fat["outward95"], 0.02, delta=0.001)


class RestTest(unittest.TestCase):
    def test_parts_overlapping_at_rest_shrink_until_they_only_touch(self):
        model = json.loads((Path(__file__).parent / "fixtures" / "body-model.json").read_text())["model"]
        rest = np.zeros((len(NAMES), 3))
        for name, xyz in json.loads((Path(__file__).parent / "fixtures" / "body-model.json").read_text())["cases"][0]["joints"].items():
            rest[I[name]] = xyz
        shrunk = tb.clear_at_rest(model, rest)                     # the fixture's thighs overlap by 2 cm
        self.assertIn("thigh.l", shrunk)
        depth = bm.depths(bm.place(model, rest[None], 1.0), bm.forbidden(model))[0]
        self.assertLessEqual(depth.max(), 1e-4)


if __name__ == "__main__":
    unittest.main()
