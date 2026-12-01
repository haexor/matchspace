import math
import unittest

import numpy as np
from scipy.spatial.transform import Rotation

from tests import helpers  # noqa: F401  (makes tools/ importable)
import fidelity_camera as fc
import veo_camera


def synthetic_camera(tilt_deg=20.0, dist=(0.12, 0.01, 0.0, 0.0, 0.0, 0.0), kink=(700.0, 1.4)):
    """A lens 5.5 m high behind the near touchline, looking across the pitch (+y) and down; rational distortion and a kink row."""
    t = math.radians(tilt_deg)
    x = np.array([1.0, 0, 0])
    z = np.array([0.0, math.cos(t), -math.sin(t)])
    y = np.cross(z, x)
    to_camera = np.stack([x, y, z])
    cam = {"position": [0.0, -37.0, 5.5], "rotation": Rotation.from_matrix(to_camera).as_rotvec().tolist(),
           "lenses": {"left": {"R": np.eye(3).tolist(), "t": [0.0, 0.0, 0.0], "K": [1000.0, 1000.0, 1024.0, 512.0], "dist": list(dist),
                               "map": [0.0, 1.0, 0.0, 1.0, kink[0], kink[1]]}}}
    return veo_camera._prepare(cam)


BOX = (500, 300, 900, 506)


class RegionViewTest(unittest.TestCase):
    def setUp(self):
        self.cam = synthetic_camera()
        self.view = fc.region_view(self.cam, "left", BOX)

    def test_ray_through_a_region_pixel_lands_where_its_world_point_projects(self):
        rng = np.random.default_rng(1)
        pixels = np.column_stack([rng.uniform(BOX[0], BOX[0] + BOX[2] - 1, 50), rng.uniform(BOX[1], BOX[1] + BOX[3] - 1, 50)])
        ground, _ = veo_camera.to_ground(self.cam, "left", pixels)
        world = np.column_stack([ground, np.zeros(len(ground))])
        back = veo_camera.project(self.cam, "left", world)
        np.testing.assert_allclose(back, pixels, atol=0.05)          # the synthetic lens is consistent
        from_rays = fc.render_pixels(self.view, veo_camera.rays(self.cam, "left", pixels))
        from_points = fc.render_pixels(self.view, world - self.view.eye)
        self.assertLess(np.abs(from_rays - from_points).max(), 0.1)

    def test_no_roll_against_the_lens_up(self):
        right = self.view.axes[0]
        lens_right = self.cam["lenses"]["left"]["W"][0]
        self.assertAlmostEqual(float(np.cross(right, lens_right) @ self.view.axes[2]), 0.0, places=9)
        self.assertGreater(float(right @ lens_right), 0.9)

    def test_frustum_covers_the_region_plus_margin(self):
        border = fc._border(BOX, 4)
        px = fc.render_pixels(self.view, veo_camera.rays(self.cam, "left", border))
        self.assertGreater(px[:, 0].min(), 0)
        self.assertGreater(px[:, 1].min(), 0)
        self.assertLess(px[:, 0].max(), self.view.width - 1)
        self.assertLess(px[:, 1].max(), self.view.height - 1)
        span_x = px[:, 0].max() - px[:, 0].min()
        self.assertLess(self.view.width, span_x * (1 + 2 * fc.MARGIN) + 4)   # no more than the margin around the region

    def test_render_size_is_scale_times_the_lens_pixels(self):
        self.assertAlmostEqual(self.view.width / (BOX[2] * (1 + 2 * fc.MARGIN)), fc.SCALE, delta=0.08)

    def test_remap_tables_match_the_rays(self):
        mx, my = fc.remap_tables(self.cam, "left", BOX, self.view)
        self.assertEqual(mx.shape, (BOX[3], BOX[2]))
        u, v = BOX[0] + 123, BOX[1] + 45
        expect = fc.render_pixels(self.view, veo_camera.rays(self.cam, "left", [[u, v]]))[0]
        np.testing.assert_allclose([mx[45, 123], my[45, 123]], expect, atol=1e-3)


class HookTest(unittest.TestCase):
    def test_to_three_maps_pitch_width_to_minus_z(self):
        np.testing.assert_allclose(fc.to_three([[1.0, 2.0, 3.0]]), [[1.0, 3.0, -2.0]])

    def test_hook_view_looks_along_the_forward_axis_with_up_up(self):
        view = fc.region_view(synthetic_camera(), "left", BOX)
        hook = view.to_hook()
        q = Rotation.from_quat(hook["quaternion"])
        np.testing.assert_allclose(q.apply([0, 0, -1]), fc.TO_THREE @ view.axes[2], atol=1e-9)
        np.testing.assert_allclose(q.apply([0, 1, 0]), fc.TO_THREE @ -view.axes[1], atol=1e-9)
        f = hook["frustum"]
        self.assertLess(f["left"], f["right"])
        self.assertGreater(f["top"], f["bottom"])
        self.assertAlmostEqual((f["right"] - f["left"]) / (f["top"] - f["bottom"]), hook["width"] / hook["height"], places=9)

    def test_quaternion_of_rotations(self):
        for rv in ([0.3, -1.2, 0.5], [math.pi - 0.01, 0, 0], [0, 0, 0]):
            m = Rotation.from_rotvec(rv).as_matrix()
            got = Rotation.from_quat(fc.quaternion(m)).as_matrix()
            np.testing.assert_allclose(got, m, atol=1e-9)


if __name__ == "__main__":
    unittest.main()
