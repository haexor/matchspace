import unittest

import numpy as np

from live.calib import extrinsics
from live.common import repo_tools
from tests.live.synthetic import K, NO_DIST, SIZE, TRUE_POSE, render_pitch

repo_tools.use_tools()
import pitch_model   # noqa: E402


class PoseTests(unittest.TestCase):
    def test_look_at_points_the_camera_at_the_target(self):
        pose = extrinsics.look_at_pose((0, -40, 5), (0, 0, 0))
        np.testing.assert_allclose(pose.position(), (0, -40, 5), atol=1e-9)
        pixels, depth = extrinsics.project(pose, K, NO_DIST, np.array([[0.0, 0.0, 0.0], [0.0, -20.0, 0.0]]))
        self.assertGreater(depth[0], 0)
        self.assertAlmostEqual(pixels[0, 0], 960.0, delta=1e-6)           # the target is on the optical axis horizontally
        self.assertGreater(pixels[1, 1], pixels[0, 1])                    # a ground point nearer to the camera is lower in the image

    def test_pose_dictionary_round_trip(self):
        again = extrinsics.Pose.from_dict(TRUE_POSE.to_dict())
        np.testing.assert_allclose(again.position(), TRUE_POSE.position())


class GroundTests(unittest.TestCase):
    def test_ground_position_inverts_the_projection(self):
        world = np.array([[3.0, -10.0, 0.0], [-8.0, -2.0, 0.0], [0.0, -20.0, 0.0]])
        pixels, _ = extrinsics.project(TRUE_POSE, K, NO_DIST, world)
        np.testing.assert_allclose(extrinsics.ground_position(TRUE_POSE, K, NO_DIST, pixels), world, atol=1e-6)

    def test_ground_position_at_a_height(self):
        world = np.array([[3.0, -10.0, 1.7]])
        pixels, _ = extrinsics.project(TRUE_POSE, K, NO_DIST, world)
        np.testing.assert_allclose(extrinsics.ground_position(TRUE_POSE, K, NO_DIST, pixels, height=1.7), world, atol=1e-6)

    def test_ground_position_through_a_distorting_lens(self):
        dist = np.array([-0.1, 0.02, 0.0, 0.0, 0.0])
        world = np.array([[3.0, -10.0, 0.0], [-8.0, -2.0, 0.0]])
        pixels, _ = extrinsics.project(TRUE_POSE, K, dist, world)
        np.testing.assert_allclose(extrinsics.ground_position(TRUE_POSE, K, dist, pixels), world, atol=1e-3)

    def test_a_ray_that_never_reaches_the_plane_is_nan(self):
        sky = np.array([[960.0, 100.0]])                      # above the horizon for this camera
        self.assertTrue(np.isnan(extrinsics.ground_position(TRUE_POSE, K, NO_DIST, sky)).all())


class LandmarkTests(unittest.TestCase):
    def test_pnp_recovers_the_pose_and_ignores_an_outlier(self):
        rng = np.random.default_rng(2)
        world = np.array([[-5, -34, 0], [5, -34, 0], [0, -34, 0], [0, 0, 0], [0, 9.15, 0], [9.15, 0, 0], [-9.15, 0, 0], [0, -9.15, 0], [10, -20, 0], [-12, -10, 0]], float)
        pixels, _ = extrinsics.project(TRUE_POSE, K, NO_DIST, world)
        pixels = pixels + rng.normal(0, 0.3, pixels.shape)
        pixels[3] += (150, -90)                                           # one wrong click
        pose, rms = extrinsics.solve_landmarks(world, pixels, K, NO_DIST)
        self.assertLess(np.linalg.norm(pose.position() - TRUE_POSE.position()), 0.3)
        self.assertLess(rms, 1.5)

    def test_too_few_points_is_an_error(self):
        with self.assertRaises(extrinsics.ExtrinsicsError):
            extrinsics.solve_landmarks(np.zeros((3, 3)), np.zeros((3, 2)), K, NO_DIST)


class LineFitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image = render_pitch(TRUE_POSE)

    def test_line_evidence_finds_the_lines_and_not_the_grass(self):
        mask = extrinsics.line_mask(self.image)
        self.assertTrue(0.002 < mask.mean() < 0.08)
        pixels, depth = extrinsics.project(TRUE_POSE, K, NO_DIST, pitch_model.model_lines(105, 68, step=0.5)["half"])
        inside = [(int(u), int(v)) for (u, v), z in zip(pixels, depth) if z > 0 and 0 <= u < SIZE[0] and 0 <= v < SIZE[1]]
        self.assertGreater(len(inside), 20)
        self.assertGreater(np.mean([mask[v, u] for u, v in inside]), 0.9)

    def test_refine_pulls_a_perturbed_start_back(self):
        start = extrinsics.look_at_pose(TRUE_POSE.position() + (1.0, 0.8, 0.4), (0.0, -8.0, 0.0) + np.array([1.5, -1.0, 0.0]))
        pose = extrinsics.refine(self.image, K, NO_DIST, start, length=105.0, width=68.0)
        self.assertLess(np.linalg.norm(pose.position() - TRUE_POSE.position()), 0.2)
        self.assertLess(extrinsics.angle_between(pose, TRUE_POSE), 0.3)

    def test_estimate_from_scratch_with_the_grid_start(self):
        pose = extrinsics.estimate(self.image, K, NO_DIST, length=105.0, width=68.0, side=-1)
        self.assertLess(np.linalg.norm(pose.position() - TRUE_POSE.position()), 0.5)
        self.assertLess(extrinsics.angle_between(pose, TRUE_POSE), 0.5)

    def test_estimate_through_a_distorting_lens(self):
        dist = np.array([-0.10, 0.02, 0.0, 0.0, 0.0])
        image = render_pitch(TRUE_POSE, dist=dist)
        pose = extrinsics.estimate(image, K, dist, length=105.0, width=68.0, side=-1)
        self.assertLess(np.linalg.norm(pose.position() - TRUE_POSE.position()), 0.7)

    def test_the_side_hint_decides_between_the_two_symmetric_answers(self):
        pose = extrinsics.estimate(self.image, K, NO_DIST, length=105.0, width=68.0, side=1)
        self.assertGreater(pose.position()[1], 0)             # the pitch looks the same from the other touchline, so the answer follows the hint
        pose = extrinsics.estimate(self.image, K, NO_DIST, length=105.0, width=68.0, side=-1)
        self.assertLess(pose.position()[1], 0)

    def test_along_hint_keeps_the_estimate_near_the_mast(self):
        pose = extrinsics.estimate(self.image, K, NO_DIST, length=105.0, width=68.0, side=-1, along=5.0)
        self.assertLess(abs(pose.position()[0] - 5.0), 5.0)

    def test_an_image_without_lines_is_an_error(self):
        grass = np.full((SIZE[1], SIZE[0], 3), (45, 125, 55), np.uint8)
        with self.assertRaises(extrinsics.ExtrinsicsError):
            extrinsics.estimate(grass, K, NO_DIST)


if __name__ == "__main__":
    unittest.main()
