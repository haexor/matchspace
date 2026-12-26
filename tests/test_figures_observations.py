import tempfile
import unittest
from pathlib import Path

import numpy as np

from tests import figures_scene as fs
from tests import helpers
from figures import observations as ob
from figures import player_views as pv
from figures import scene_file
from synth_poses import I

RATE = 30.0
TIMES = np.arange(120) / RATE


def body_points() -> np.ndarray:
    """A standing body as MHR70 points around the hip centre; points without a scene joint lie in the hip centre."""
    points, joints = np.zeros((ob.POINTS, 3)), helpers.standing(1)[0]
    for name, point in ob.SCENE_POINTS.items():
        points[point] = joints[I[name]]
    return points - points[ob.HIPS].mean(axis=0)


class ObserveTest(unittest.TestCase):
    """Two players cross; perfect readings of their bodies are made from the paths and must come back."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.paths = {"a": fs.line((-8, 0), (8, 0)), "b": fs.line((8, 2), (-8, 2)), "ball": fs.line((0, 0), (0, 0))}
        fs.write_scene(Path(folder.name) / "s", self.paths)
        self.scene, self.cam = scene_file.read_scene(Path(folder.name) / "s"), fs.camera()

    def readings(self, player, seen_as=None, frames=None):
        """body.npz and view.npz of `player`; from the frames where seen_as is true the body read is the one of player b."""
        at_video, at_scene = pv.player_cameras(self.cam, self.scene, player, TIMES)
        frames = np.arange(len(TIMES)) if frames is None else frames
        world = np.empty((len(frames), ob.POINTS, 3))
        for i, f in enumerate(frames):
            who = "b" if seen_as is not None and seen_as[f] else player
            world[i] = body_points() + [*pv.path_at(self.scene.path(who), self.scene.times, TIMES[[f]])[0], 0.95]
        camera = ob.View(at_video.W, at_video.C, at_video.K).at(frames)
        kp2d, _ = camera.project(world)
        return ({"frame": frames, "kp2d": kp2d, "kp3d": np.einsum("nki,nji->nkj", world - camera.C[:, None], camera.W)},
                {**at_video.fields("v"), **at_scene.fields("s"), "fps": RATE})

    def test_readings_come_back_in_pitch_axes_at_the_scene_frames(self):
        result, _ = ob.observe(self.scene, "a", *self.readings("a"))
        self.assertGreater(np.mean(~np.isnan(result["occluded"])), 0.95)
        np.testing.assert_allclose(result["rel"][50], body_points(), atol=1e-6)
        hip = result["k2"][50, ob.HIPS].mean(axis=0)
        expected, _ = ob.View(result["W"], result["C"], result["K"]).at(np.array([50])).project(np.array([[[*self.scene.path("a")[50], 0.95]]]))
        self.assertLess(np.linalg.norm(hip - expected[0, 0]), 0.5)

    def test_who_stands_in_front_covers_the_one_behind(self):
        behind, _ = ob.observe(self.scene, "b", *self.readings("b"))
        front, _ = ob.observe(self.scene, "a", *self.readings("a"))
        self.assertGreater(np.nanmax(behind["occluded"]), 0.5)
        self.assertEqual(np.nanmax(front["occluded"]), 0)

    def test_a_reading_of_somebody_else_is_not_taken(self):
        wrong = (TIMES > 1) & (TIMES < 1.5)
        result, _ = ob.observe(self.scene, "a", *self.readings("a", wrong))
        self.assertTrue(np.isnan(result["occluded"][29:35]).all())
        self.assertFalse(np.isnan(result["occluded"][45:80]).any())

    def test_a_long_gap_stays_empty(self):
        frames = np.r_[0:40, 60:120]
        result, _ = ob.observe(self.scene, "a", *self.readings("a", frames=frames))
        self.assertTrue(np.isnan(result["rel"][35:49]).all())

    def test_the_pose_of_the_scene_is_kept_for_what_nobody_saw(self):
        result, _ = ob.observe(self.scene, "a", *self.readings("a"))
        np.testing.assert_allclose(result["syn"][50, ob.bp.L_KNEE], body_points()[ob.bp.L_KNEE], atol=2e-3)


class PoseRuleTest(unittest.TestCase):
    def setUp(self):
        self.points = np.repeat(body_points()[None], 100, axis=0)

    def test_someone_who_stands_gets_straight_legs(self):
        bent = self.points.copy()
        bent[:, [ob.bp.L_KNEE, ob.bp.R_KNEE], 1] -= 0.2
        hip, knee, ankle = (ob.stand_upright(bent, np.zeros((100, 2)))[50, p] for p in (ob.bp.L_HIP, ob.bp.L_KNEE, ob.bp.L_ANKLE))
        thigh, shank = knee - hip, ankle - knee
        self.assertGreater(thigh @ shank / np.linalg.norm(thigh) / np.linalg.norm(shank), np.cos(np.radians(10)))
        np.testing.assert_array_equal(ob.stand_upright(bent, fs.line((0, 0), (20, 0))), bent)     # someone who runs keeps their pose

    def test_a_missing_place_leaves_the_frames_around_it_alone(self):
        path = np.zeros((100, 2))
        path[50] = np.nan
        self.assertFalse(np.isnan(ob.stand_upright(self.points, path)).any())

    def test_a_scene_may_be_shorter_than_the_margin_of_a_fall(self):
        np.testing.assert_array_equal(ob.without_falls(self.points[:9]), self.points[:9])

    def test_a_reading_at_the_edge_of_a_gap_counts(self):
        *_, allowed = ob.at_moments(np.array([0, 0.04, 0.24, 0.28]), np.array([0.04, 0.12, 0.24]))
        self.assertEqual(allowed.tolist(), [True, False, True])

    def test_a_reading_all_by_itself_does_not_count(self):
        *_, allowed = ob.at_moments(np.array([0.04, 0.6, 0.64]), np.array([0.04, 0.6, 0.64]))
        self.assertEqual(allowed.tolist(), [False, True, True])

    def test_a_fall_is_left_out(self):
        fallen = self.points.copy()
        fallen[40:50] *= [1, 1, 0.3]
        result = ob.without_falls(fallen)
        self.assertTrue(np.isnan(result[32:58]).all())
        self.assertFalse(np.isnan(result[:30]).any())

    def test_a_few_frames_with_a_jump_in_height_belong_to_somebody_else(self):
        self.points[48:50], self.points[53:56] = np.nan, np.nan
        self.assertEqual(ob.of_somebody_else(self.points), [])
        self.points[50:53] *= 0.2
        self.assertEqual(ob.of_somebody_else(self.points), [50, 51, 52])


if __name__ == "__main__":
    unittest.main()
