import sys
import types
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)

for name in ("bpy", "bmesh", "mathutils"):      # template_garments runs inside Blender; clip does not need it
    if name not in sys.modules:
        sys.modules[name] = types.ModuleType(name)
        if name == "mathutils":
            sys.modules[name].Matrix = sys.modules[name].Vector = object
import template_cloth as tc
import template_garments as tg


def tube(bottom, top, radius=0.15, step=0.025, around=40, centre=(0.0, 0.0)):
    """An open tube (z up) of quads split into triangles: points and triangles, rings from `bottom` to `top`."""
    angles = np.linspace(-np.pi, np.pi, around, endpoint=False)
    zs = np.arange(bottom, top + 1e-9, step)
    pts = np.array([(centre[0] + radius * np.cos(a), centre[1] + radius * np.sin(a), z) for z in zs for a in angles])
    tri = []
    for i in range(len(zs) - 1):
        for j in range(around):
            a, b = i * around + j, i * around + (j + 1) % around
            c, d = b + around, a + around
            tri.extend([(a, b, c), (a, c, d)])
    return pts, np.array(tri)


def grid(step=0.025, size=0.3):
    """A flat square of quads split into triangles (z = 0): points, normals and triangles."""
    xs = np.arange(0.0, size + 1e-9, step)
    pts = np.array([(x, y, 0.0) for y in xs for x in xs])
    n = len(xs)
    tri = []
    for i in range(n - 1):
        for j in range(n - 1):
            a, b, c, d = i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j
            tri.extend([(a, b, c), (a, c, d)])
    return pts, np.tile([0.0, 0.0, 1.0], (len(pts), 1)), np.array(tri)


class MaximumDistance(unittest.TestCase):
    def test_is_zero_on_held_parts_and_ramps_along_the_surface_to_the_hem_value(self):
        pts, tri = tube(0.80, 1.40)
        reach = tc.max_distance(pts, tri, "shirt")
        hem_value, length = tc.MAX_DISTANCE["hem"]
        z = pts[:, 2]
        np.testing.assert_allclose(reach[np.isclose(z, 0.80)], hem_value)
        self.assertTrue((reach[z >= 0.80 + length - 1e-9] == 0).all())          # the collar and everything above the ramp is held
        rings = [reach[np.isclose(z, h)].mean() for h in np.arange(0.80, 0.80 + length, 0.025)]
        self.assertTrue(all(a > b for a, b in zip(rings, rings[1:])))           # falls steadily away from the hem

    def test_gives_the_sleeve_ends_their_own_value_and_holds_the_collar(self):
        trunk, t_tri = tube(0.80, 1.40)
        sleeve, s_tri = tube(1.20, 1.32, radius=0.05, step=0.02, around=16)
        sleeve = sleeve[:, [2, 1, 0]] + [0.0, 0.0, 1.0]                       # lying along x above the trunk hem
        sleeve[:, 0] -= 0.95
        pts = np.vstack([trunk, sleeve])
        tri = np.vstack([t_tri, s_tri + len(trunk)])
        reach = tc.max_distance(pts, tri, "shirt")
        end = np.isclose(sleeve[:, 0], sleeve[:, 0].max())
        np.testing.assert_allclose(reach[len(trunk):][end], tc.MAX_DISTANCE["sleeve"][0])
        hem = np.isclose(trunk[:, 2], trunk[:, 2].min())
        np.testing.assert_allclose(reach[:len(trunk)][hem], tc.MAX_DISTANCE["hem"][0])
        self.assertTrue((reach[:len(trunk)][np.isclose(trunk[:, 2], trunk[:, 2].max())] == 0).all())

    def test_holds_the_shorts_where_the_shirt_covers_them(self):
        pts, tri = tube(0.55, 0.95, radius=0.13)
        cover = (pts[:, 2] > 0.70).astype(float)
        reach = tc.max_distance(pts, tri, "shorts", covered=cover)
        self.assertTrue((reach[pts[:, 2] > 0.70] == 0).all())


class Covered(unittest.TestCase):
    def test_is_one_above_the_shirt_hem_and_zero_from_the_fade_below_it(self):
        shirt, _ = tube(0.80, 1.40, radius=0.17)
        shorts, _ = tube(0.55, 0.95, radius=0.13)
        c = tc.covered(shorts, shirt)
        z = shorts[:, 2]
        self.assertTrue((c[z >= 0.80] == 1).all())
        self.assertTrue((c[z <= 0.80 - tc.TUCK_FADE] == 0).all())
        between = (z > 0.80 - tc.TUCK_FADE) & (z < 0.80)
        self.assertTrue(((c[between] > 0) & (c[between] < 1)).all())


class MeshQuality(unittest.TestCase):
    def test_snapped_cut_leaves_no_short_edges_or_thin_triangles(self):
        pos, nor, tri = grid()

        def cut(f):
            p, n, faces = tg.clip(pos, nor, tri, f)
            p, _, faces = tc.weld(p, n, np.array(faces))
            return tc.quality(p, faces)
        f = 0.1012 - pos[:, 0]                                                   # the cut passes 1.2 mm beside a row of points
        self.assertLess(cut(f)[0], tc.MIN_EDGE)                                 # without snapping it leaves slivers
        for line in (0.1012, 0.1238, 0.151, 0.1749):                            # cut lines beside a row of points and between rows
            shortest, smallest = cut(tc.snap(line - pos[:, 0] - 0.3 * pos[:, 1]))
            self.assertGreaterEqual(shortest, tc.MIN_EDGE)
            self.assertGreaterEqual(smallest, tc.MIN_ANGLE)

    def test_short_edges_of_the_body_mesh_are_collapsed(self):
        pos, _, tri = grid()
        pos = pos.copy()
        pos[[20, 21]] += [[0.0, 0.0, 0.0], [-0.022, 0.0, 0.0]]                   # point 21 moved to 3 mm from point 20
        self.assertLess(tc.quality(pos, tri)[0], tc.MIN_EDGE)
        p, faces, kept = tc.collapse_short(pos, tri)
        self.assertGreaterEqual(tc.quality(p, faces)[0], tc.MIN_EDGE)
        self.assertEqual(len(p), len(pos) - 1)
        np.testing.assert_allclose(p[list(kept).index(0)], pos[0])              # boundary points stay where they are

    def test_short_edge_collapse_preserves_the_manifold_link(self):
        pts = np.array([[0, 0, 0], [0.001, 0, 0], [0, 1, 0], [0, -1, 0],
                        [0.0005, 0.5, 0], [-1, 0.5, 0], [1, -0.5, 0]], float)
        faces = np.array([[0, 1, 2], [1, 0, 3], [0, 4, 5], [1, 4, 6]])
        p, collapsed, kept = tc.collapse_short(pts, faces)
        self.assertEqual(len(kept), len(pts))
        np.testing.assert_array_equal(collapsed, faces)

    def test_rejects_moving_meshes_below_quality_limits(self):
        pts = np.array([[0, 0, 0], [0.02, 0, 0], [0.001, 0.001, 0]], float)
        with self.assertRaisesRegex(RuntimeError, "moving mesh quality"):
            tc.quality(pts, np.array([[0, 1, 2]]), label="shirt")

    def test_thin_triangles_get_the_other_diagonal(self):
        pts = np.array([[0, 0, 0], [0.04, 0, 0], [0.02, -0.002, 0], [0.02, 0.03, 0]], float)   # point 2 lies just under the edge 0-1
        faces = np.array([[0, 2, 1], [0, 1, 3]])                               # the thin one shares its longest edge 0-1 with the other
        self.assertLess(tc.quality(pts, faces)[1], tc.MIN_ANGLE)
        flipped = tc.flip_thin(pts, faces)
        self.assertEqual(sorted(map(sorted, flipped.tolist())), [[0, 2, 3], [1, 2, 3]])
        self.assertGreater(tc.quality(pts, flipped)[1], tc.quality(pts, faces)[1])
        normals = np.cross(pts[flipped[:, 1]] - pts[flipped[:, 0]], pts[flipped[:, 2]] - pts[flipped[:, 0]])
        self.assertTrue((normals[:, 2] > 0).all())                              # same side as before: nothing folded

    def test_weld_merges_shared_points_and_drops_collapsed_faces(self):
        pts = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 0, 0], [5, 5, 5]], float)
        p, _, faces = tc.weld(pts, np.zeros_like(pts), np.array([[0, 1, 2], [1, 3, 2]]))
        self.assertEqual(len(p), 3)
        self.assertEqual(faces.tolist(), [[0, 1, 2]])

    def test_finds_the_boundary_loops_of_a_tube(self):
        pts, tri = tube(0.0, 0.2)
        loops = tc.boundary_loops(len(pts), tri)
        self.assertEqual(sorted(len(loop) for loop in loops), [40, 40])


if __name__ == "__main__":
    unittest.main()
