"""tools/veo_camera.py: per-frame broadcast camera (at, views, lens_names) next to the fixed Veo panorama (032 foundation)."""
from pathlib import Path
import sys
import unittest

import numpy as np
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import frame_camera  # noqa: E402
import veo_camera  # noqa: E402


def look_at(position, target):
    """World -> camera rotation (x right, y down, z forward) for a camera at `position` looking at `target`."""
    z = np.asarray(target, float) - np.asarray(position, float)
    z /= np.linalg.norm(z)
    x = np.cross(z, [0.0, 0.0, 1.0])
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    return np.stack([x, y, z])


def broadcast(frames):
    """A broadcast camera 30 m behind the near touchline, 20 m up, one view per frame."""
    return veo_camera.prepare({
        "kind": "broadcast", "pitch": {"length": 105.0, "width": 68.0, "assumed": True},
        "position": [0.0, -64.0, 20.0], "lensSize": [1280, 720], "firstFrame": 0, "fps": 25.0,
        "frames": [{"R": look_at([0.0, -64.0, 20.0], target).tolist(), "K": [fx, fx, 640.0, 360.0], "dist": [0.0] * 6,
                    "inferred": False, "fitPx": 1.0} for target, fx in frames],
    })


class Views(unittest.TestCase):
    def test_veo_frame_splits_into_two_lens_halves(self):
        cam = {"lenses": {"left": {}, "right": {}}}
        image = np.arange(8 * 4).reshape(8, 4)
        views = frame_camera.views(cam, image)
        self.assertEqual([name for name, _ in views], ["left", "right"])
        np.testing.assert_array_equal(views[0][1], image[:4])
        np.testing.assert_array_equal(views[1][1], image[4:])
        self.assertEqual(frame_camera.lens_names(cam), ("left", "right"))

    def test_broadcast_frame_is_one_view(self):
        cam = broadcast([([0.0, 0.0, 0.0], 1500.0)])
        image = np.zeros((720, 1280, 3), np.uint8)
        views = frame_camera.views(cam, image)
        self.assertEqual(len(views), 1)
        self.assertEqual(views[0][0], frame_camera.BROADCAST_LENS)
        self.assertIs(views[0][1], image)
        self.assertEqual(frame_camera.lens_names(cam), (frame_camera.BROADCAST_LENS,))

    def test_veo_camera_is_the_same_for_every_frame(self):
        cam = {"kind": "panorama"}
        self.assertIs(frame_camera.at(cam, 0), cam)
        self.assertIs(frame_camera.at(cam, 999), cam)


class BroadcastProjection(unittest.TestCase):
    def setUp(self):
        self.cam = broadcast([([0.0, 0.0, 0.0], 1500.0), ([20.0, 5.0, 0.0], 2500.0)])

    def test_the_target_of_a_frame_lands_in_the_image_centre(self):
        lens = frame_camera.BROADCAST_LENS
        np.testing.assert_allclose(veo_camera.project(frame_camera.at(self.cam, 0), lens, [[0.0, 0.0, 0.0]]), [[640.0, 360.0]], atol=1e-6)
        np.testing.assert_allclose(veo_camera.project(frame_camera.at(self.cam, 1), lens, [[20.0, 5.0, 0.0]]), [[640.0, 360.0]], atol=1e-6)

    def test_to_ground_inverts_project_in_every_frame(self):
        lens = frame_camera.BROADCAST_LENS
        points = np.array([[3.0, -4.0, 0.0], [25.0, 10.0, 0.0], [18.0, 0.0, 0.0]])
        for frame in (0, 1):
            cam = frame_camera.at(self.cam, frame)
            pixels = veo_camera.project(cam, lens, points)
            ground, distance = veo_camera.to_ground(cam, lens, pixels)
            np.testing.assert_allclose(ground, points[:, :2], atol=1e-6)
            self.assertTrue(np.all(distance > 0))

    def test_a_longer_focal_length_magnifies(self):
        lens = frame_camera.BROADCAST_LENS
        wide = broadcast([([0.0, 0.0, 0.0], 1000.0)])
        tight = broadcast([([0.0, 0.0, 0.0], 2000.0)])
        point = [[2.0, 0.0, 0.0]]
        du_wide = veo_camera.project(frame_camera.at(wide, 0), lens, point)[0, 0] - 640.0
        du_tight = veo_camera.project(frame_camera.at(tight, 0), lens, point)[0, 0] - 640.0
        self.assertAlmostEqual(du_tight / du_wide, 2.0, places=6)

    def test_every_frame_shares_the_camera_position(self):
        lens = frame_camera.BROADCAST_LENS
        for frame in (0, 1):
            np.testing.assert_allclose(frame_camera.at(self.cam, frame)["lenses"][lens]["centre"], [0.0, -64.0, 20.0])

    def test_a_frame_outside_the_camera_is_an_error(self):
        with self.assertRaises(IndexError):
            frame_camera.at(self.cam, 2)
        with self.assertRaises(IndexError):
            frame_camera.at(self.cam, -1)

    def test_the_rotation_of_a_frame_is_kept(self):
        expected = Rotation.from_matrix(look_at([0.0, -64.0, 20.0], [20.0, 5.0, 0.0])).as_matrix()
        np.testing.assert_allclose(frame_camera.at(self.cam, 1)["lenses"][frame_camera.BROADCAST_LENS]["W"], expected, atol=1e-9)


if __name__ == "__main__":
    unittest.main()


class FrameHelpers(unittest.TestCase):
    """Helpers that let frame-by-frame code take either camera: groups, of, by_output_frame, lens_images."""

    def setUp(self):
        self.cam = broadcast([([0.0, 0.0, 0.0], 1500.0), ([10.0, 0.0, 0.0], 1800.0), ([20.0, 0.0, 0.0], 2100.0)])

    def test_veo_camera_serves_all_rows_at_once(self):
        cam = {"kind": "panorama"}
        (view, rows), = list(frame_camera.groups(cam, [5, 3, 5]))
        self.assertIs(view, cam)
        np.testing.assert_array_equal(rows, [0, 1, 2])

    def test_broadcast_rows_are_split_by_video_frame(self):
        parts = list(frame_camera.groups(self.cam, [2, 0, 2, 1]))
        self.assertEqual([sorted(rows.tolist()) for _, rows in parts], [[1], [3], [0, 2]])
        self.assertIs(parts[2][0], frame_camera.at(self.cam, 2))
        self.assertEqual(frame_camera.lens_names(parts[0][0]), (frame_camera.BROADCAST_LENS,))

    def test_of_takes_a_camera_or_a_function(self):
        cam = {"kind": "panorama"}
        self.assertIs(frame_camera.of(cam, 7), cam)
        self.assertIs(frame_camera.of(lambda f: frame_camera.at(self.cam, f), 1), frame_camera.at(self.cam, 1))

    def test_output_frames_map_to_video_frames(self):
        follow = frame_camera.by_output_frame(self.cam)   # camera at 25 fps, output at 25 fps: frame for frame, clamped at the end
        self.assertIs(follow(1), frame_camera.at(self.cam, 1))
        self.assertIs(follow(50), frame_camera.at(self.cam, 2))
        veo = {"kind": "panorama"}
        self.assertIs(frame_camera.by_output_frame(veo), veo)

    def test_lens_images_split_a_stack(self):
        image = np.arange(6 * 2).reshape(6, 2)
        two = frame_camera.lens_images(image, 2)
        np.testing.assert_array_equal(two[1], image[3:])
        np.testing.assert_array_equal(frame_camera.lens_images(image, 1)[0], image)
