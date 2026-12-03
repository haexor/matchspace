import unittest

import numpy as np

from live.calib import extrinsics
from live.fusion import triangulate
from tests.live.synthetic import K, NO_DIST

EYES = [(0.0, -42.0, 5.0), (0.0, 42.0, 5.0), (-62.0, 0.0, 5.0), (62.0, 0.0, 5.0), (-30.0, -42.0, 5.0), (30.0, 42.0, 5.0)]


def cameras(count):
    return [triangulate.Camera(K, NO_DIST, extrinsics.look_at_pose(eye, (0.0, 0.0, 0.0)), width=1920) for eye in EYES[:count]]


def observe(cams, point, noise_px=0.0, seed=0):
    rng = np.random.default_rng(seed)
    out = []
    for cam in cams:
        pixel, _ = extrinsics.project(cam.pose, cam.camera_matrix, cam.dist_coeffs, point)
        out.append((cam, pixel[0] + rng.normal(0, noise_px, 2)))
    return out


class TriangulateTest(unittest.TestCase):
    def test_two_views_exact(self):
        point = np.array([12.0, -7.0, 1.2])
        got = triangulate.triangulate(observe(cameras(2), point))
        np.testing.assert_allclose(got.point, point, atol=1e-3)
        self.assertLess(got.error_px, 0.01)
        self.assertEqual(got.inliers, (0, 1))

    def test_six_views_with_noise_are_accurate(self):
        point = np.array([-20.0, 15.0, 0.9])
        errors = [np.linalg.norm(triangulate.triangulate(observe(cameras(6), point, noise_px=1.0, seed=s)).point - point) for s in range(20)]
        self.assertLess(np.median(errors), 0.1)

    def test_an_outlier_view_is_dropped(self):
        point = np.array([5.0, 3.0, 1.0])
        obs = observe(cameras(5), point, noise_px=0.5)
        obs[2] = (obs[2][0], obs[2][1] + np.array([120.0, -80.0]))      # a different person in view 2
        got = triangulate.triangulate(obs)
        np.testing.assert_allclose(got.point, point, atol=0.2)
        self.assertNotIn(2, got.inliers)
        self.assertEqual(len(got.inliers), 4)

    def test_views_that_do_not_agree_give_nothing(self):
        obs = observe(cameras(2), np.array([5.0, 3.0, 1.0]))
        obs[1] = (obs[1][0], obs[1][1] + np.array([200.0, 0.0]))
        self.assertIsNone(triangulate.triangulate(obs))

    def test_one_view_gives_nothing(self):
        self.assertIsNone(triangulate.triangulate(observe(cameras(1), np.array([1.0, 1.0, 1.0]))))
        self.assertIsNone(triangulate.triangulate([]))

    def test_parallel_views_give_nothing(self):
        cam = cameras(1)[0]
        pixel = (960.0, 540.0)
        self.assertIsNone(triangulate.triangulate([(cam, pixel), (cam, pixel)]))

    def test_threshold_scales_with_image_width(self):
        obs = observe(cameras(3), np.array([5.0, 3.0, 1.0]))
        obs[1] = (obs[1][0], obs[1][1] + np.array([5.0, 0.0]))          # 5 px off in a 1920 px image = 10 px at 3840
        self.assertNotIn(1, triangulate.triangulate(obs, threshold_px=8.0).inliers)
        self.assertIn(1, triangulate.triangulate(obs, threshold_px=14.0).inliers)


if __name__ == "__main__":
    unittest.main()
