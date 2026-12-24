import sys
import types
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)

for name in ("bpy", "bmesh", "mathutils"):      # template_garments runs inside Blender; its numeric functions do not need it
    if name not in sys.modules:
        sys.modules[name] = types.ModuleType(name)
        if name == "mathutils":
            sys.modules[name].Matrix = sys.modules[name].Vector = object
import template_garments as tg
import template_profile


def box(half_x, half_y, top, step=0.02):
    """Closed box body (x across, y front-back, z up from 0) as vertices and triangles, finely divided so that triangles away from the sides exist."""
    xs, ys, zs = (np.arange(-half_x, half_x + 1e-9, step), np.arange(-half_y, half_y + 1e-9, step), np.arange(0.0, top + 1e-9, step))
    verts, index = [], {}
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            for k, z in enumerate(zs):
                if i in (0, len(xs) - 1) or j in (0, len(ys) - 1) or k in (0, len(zs) - 1):
                    index[(i, j, k)] = len(verts)
                    verts.append((x, y, z))
    tris = []

    def quad(a, b, c, d):
        tris.extend([(a, b, c), (a, c, d)])
    for j in range(len(ys) - 1):
        for k in range(len(zs) - 1):
            for i in (0, len(xs) - 1):
                quad(index[(i, j, k)], index[(i, j + 1, k)], index[(i, j + 1, k + 1)], index[(i, j, k + 1)])
    for i in range(len(xs) - 1):
        for k in range(len(zs) - 1):
            for j in (0, len(ys) - 1):
                quad(index[(i, j, k)], index[(i + 1, j, k)], index[(i + 1, j, k + 1)], index[(i, j, k + 1)])
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            for k in (0, len(zs) - 1):
                quad(index[(i, j, k)], index[(i + 1, j, k)], index[(i + 1, j + 1, k)], index[(i, j + 1, k)])
    return np.array(verts), np.array(tris)


LANDMARKS = {"pelvis": 0.95, "hip": 0.93, "knee": 0.5, "ankle": 0.08, "neck": 1.5, "shoulderX": 0.2, "shoulderZ": 1.4, "wristX": 0.65,
             "upperArm": 0.3, "elbowX": 0.35, "crotch": 0.83}


class ShortsProfileTest(unittest.TestCase):
    def test_leg_profile_covers_hips_wider_than_the_trunk_filter(self):
        """Hips reaching past 0.95 of the shoulder joint's distance (adult proportions) lay outside the leg profile: the skin came through the side."""
        half = 0.21
        self.assertGreater(half, 0.95 * LANDMARKS["shoulderX"])
        pos, tri = box(half, 0.1, 1.0)
        _, legs = tg.shorts_profiles(pos, tri, LANDMARKS)
        zs, centres, radius, _ = legs[0]                                  # the leg of x > 0
        row = int(np.argmin(np.abs(zs - 0.75)))
        angles = np.linspace(0.0, 2 * np.pi, radius.shape[1], endpoint=False)
        reach = (centres[row, 0] + radius[row] * np.cos(angles)).max()
        self.assertGreaterEqual(reach, half + tg.PAD["shorts"] - template_profile.PROFILE_SLACK - 1e-3)


def leaning_trunk(back):
    """Trunk of elliptical slices (half width 0.15, half depth 0.1) from z = 0.85 to 1.4 whose middle is at y = back(z)."""
    zs, n = np.arange(0.85, 1.4001, 0.01), 64
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    pos = np.concatenate([np.stack([0.15 * np.cos(a), back(z) + 0.1 * np.sin(a), np.full(n, z)], axis=1) for z in zs])
    k, j = np.meshgrid(np.arange(len(zs) - 1), np.arange(n), indexing="ij")
    p, q = (k * n + j).ravel(), (k * n + (j + 1) % n).ravel()
    return pos, np.concatenate([np.stack([p, q, q + n], axis=1), np.stack([p, q + n, p + n], axis=1)])


class ShirtProfileTest(unittest.TestCase):
    """Owner, 2026-12-22: the adult's shirt had a ledge across the chest and stood off the back like an elephant's rear."""

    def shirt(self, back):
        pos, tri = leaning_trunk(back)
        profile = template_profile.hanging_profile(pos, tri, np.ones(len(tri), bool), 1.28, 0.86, 0.02)
        return pos, tri, profile

    def test_the_back_does_not_drift_off_a_body_that_leans(self):
        back = lambda z: 0.05 * (1.4 - z) / 0.55  # noqa: E731
        _, _, (zs, centres, radius, _) = self.shirt(back)
        rear = centres[:, 1] + radius[:, radius.shape[1] // 4]
        body = np.array([back(z) + 0.1 for z in zs])
        self.assertLess((rear - body)[:-1].max(), 0.02 + 0.012)
        self.assertGreater((rear - body)[:-1].min(), 0.0)

    def test_the_blend_ends_without_a_ledge(self):
        pos, tri, profile = self.shirt(lambda z: 0.0)
        wide = (profile[0], profile[1], profile[2] + 0.05, profile[3])                # far from the body: a ledge would be 5 cm wide
        out = template_profile.relax_on_profile(template_profile.onto_profile(pos, wide), tri, wide)
        ring = np.array([np.hypot(*out[np.abs(pos[:, 2] - z) < 1e-6][:, :2].T).mean() for z in np.arange(1.18, 1.3001, 0.01)])
        self.assertLess(np.abs(np.diff(ring)).max(), 0.02)


class ElbowPadTest(unittest.TestCase):
    def test_extra_distance_peaks_at_the_elbow_and_eases_out(self):
        x = np.array([0.35, -0.35, 0.35 + tg.ELBOW[1], 0.35 - tg.ELBOW[1], 0.2, 0.6])
        pad = tg.elbow_pad(x, LANDMARKS)
        self.assertAlmostEqual(pad[0], tg.ELBOW[0])
        self.assertAlmostEqual(pad[1], tg.ELBOW[0])                       # both arms
        np.testing.assert_allclose(pad[2:], 0.0, atol=1e-12)
        near = tg.elbow_pad(np.array([0.35 + 0.5 * tg.ELBOW[1]]), LANDMARKS)[0]
        self.assertTrue(0.0 < near < tg.ELBOW[0])


if __name__ == "__main__":
    unittest.main()
