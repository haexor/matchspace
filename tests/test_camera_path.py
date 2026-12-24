"""tools/camera_path.py: the viewer camera of each scene frame shows a pitch point where the broadcast camera shows it (032 US2)."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import camera_path  # noqa: E402
import fidelity_camera  # noqa: E402
import frame_camera  # noqa: E402
import veo_camera  # noqa: E402
from tests.test_views import broadcast  # noqa: E402


def three_pixel(values, point, width, height):
    """Pixel of a Three point as a three.js PerspectiveCamera with this position, quaternion and vertical field of view draws it."""
    position, q, fovy = np.asarray(values[:3], float), values[3:7], values[7]
    local = Rotation.from_quat(q).inv().apply(np.asarray(point, float) - position)   # camera looks along -z, y up
    f = height / 2 / np.tan(np.radians(fovy) / 2)
    return np.array([width / 2 + f * local[0] / -local[2], height / 2 - f * local[1] / -local[2]])


class CameraPath(unittest.TestCase):
    def setUp(self):
        self.cam = broadcast([([0.0, 0.0, 0.0], 1500.0), ([20.0, 10.0, 0.0], 2400.0)])

    def test_viewer_camera_matches_the_broadcast_view(self):
        values = camera_path.path(self.cam, 2, 25.0)
        for frame in (0, 1):
            at = frame_camera.at(self.cam, frame)
            for point in ([0.0, 0.0, 0.0], [10.0, 5.0, 1.8], [25.0, 12.0, 0.0]):
                expected = veo_camera.project(at, frame_camera.BROADCAST_LENS, [point])[0]
                seen = three_pixel(values[frame], fidelity_camera.to_three([point])[0], 1280, 720)
                np.testing.assert_allclose(seen, expected, atol=0.5)

    def test_scene_frames_take_the_nearest_video_frame(self):
        values = camera_path.path(self.cam, 4, 25.0)
        np.testing.assert_array_equal(values[1], values[3])   # past the camera's end the last frame holds
        self.assertGreater(values[0, 7], values[1, 7])        # longer focal length: narrower field of view

    def test_scene_gets_the_file_and_meta_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            scene, cam_file = Path(tmp) / "scene", Path(tmp) / "camera.json"
            scene.mkdir()
            (scene / "meta.json").write_text(json.dumps({"fps": 25, "frames": 3}))
            cam_file.write_text(json.dumps({k: v for k, v in self.cam.items() if not k.startswith("_")}, default=lambda a: a.tolist()))
            camera_path.main(cam_file, scene)
            meta = json.loads((scene / "meta.json").read_text())
            data = np.fromfile(scene / "camera-path.bin", "<f4").reshape(-1, 8)
        self.assertEqual(meta["cameraPath"], {"file": "camera-path.bin", "frames": 3, "fps": 25, "format": "pos3-quat4-fovy1-f32"})
        self.assertEqual(data.shape, (3, 8))


if __name__ == "__main__":
    unittest.main()
