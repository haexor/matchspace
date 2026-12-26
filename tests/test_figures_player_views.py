import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from tests import figures_scene as fs
import veo_camera
from figures import player_views as pv
from figures import scene_file


class PathTest(unittest.TestCase):
    def test_gaps_are_bridged_and_ends_held(self):
        xy = np.array([[np.nan, np.nan], [1, 0], [np.nan, np.nan], [3, 0], [np.nan, np.nan]])
        np.testing.assert_allclose(pv.path_at(xy, np.arange(5.0), np.array([0, 2, 2.5, 4]))[:, 0], [1, 2, 2.5, 3])

    def test_smoothing_keeps_a_straight_walk(self):
        times = np.arange(100) / 25
        smooth = pv.path_at(fs.line((0, 0), (10, 5)), times, times, sigma=8)
        np.testing.assert_allclose(smooth[40:60], fs.line((0, 0), (10, 5))[40:60], atol=1e-6)


class CameraTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        fs.write_scene(Path(folder.name) / "s", {"runner": fs.line((-25, 0), (25, 10)), "ball": fs.line((0, -29), (0, -29))})
        self.scene, self.cam = scene_file.read_scene(Path(folder.name) / "s"), fs.camera()

    def followed(self, i):
        return pv.path_at(self.scene.path("runner"), self.scene.times, self.scene.times[[i]], pv.FOLLOW)[0]

    def test_the_player_stays_in_the_middle_at_one_size(self):
        _, view = pv.player_cameras(self.cam, self.scene, "runner", self.scene.times)
        for i in (0, 50, 99):
            place = np.array([*self.followed(i), 0])
            local = (place + [[0, 0, pv.AIM], [0, 0, 0], [0, 0, pv.PLAYER_METRES]] - view.C[i]) @ view.W[i].T
            pixels = local[:, :2] / local[:, 2:] * view.K[i, :2] + view.K[i, 2:]
            np.testing.assert_allclose(pixels[0], [192, 256], atol=1e-6)
            self.assertAlmostEqual(pixels[1, 1] - pixels[2, 1], pv.PLAYER_HEIGHT, delta=15)
        self.assertEqual((view.lens[0], view.lens[-1]), (0, 1))     # from the left half of the panorama to the right one
        self.assertEqual(np.count_nonzero(np.diff(view.lens)), 1)

    def test_the_ball_camera_does_not_look_out_of_the_pitch(self):
        view = pv.ball_camera(self.cam, self.scene)
        direction = view.W[0][2] / view.W[0][2, 2]
        target = view.C[0] - direction * (view.C[0, 2] - pv.TV_AIM)
        self.assertAlmostEqual(target[1], pv.TV_MARGIN - 30, places=4)

    def test_the_picture_shows_the_panorama_at_the_place_of_the_player(self):
        panorama = np.zeros((2048, 2048, 3), np.uint8)
        for k, lens in enumerate(veo_camera.LENSES):
            u, v = veo_camera.project(self.cam, lens, [[*self.followed(0), pv.AIM]])[0]
            if 0 <= u < 2048 and 0 <= v < 1024:
                cv2.circle(panorama, (round(u), round(v) + 1024 * k), 6, (0, 0, 255), -1)
        _, view = pv.player_cameras(self.cam, self.scene, "runner", self.scene.times)
        rows, columns = np.nonzero(pv.render(self.cam, panorama, view, 0, pv.VIEW)[..., 2] > 128)
        self.assertLess(np.hypot(rows.mean() - 256, columns.mean() - 192), 6)     # half a pixel of the panorama is about four here


if __name__ == "__main__":
    unittest.main()
