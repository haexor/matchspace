"""The body model reads each player in its own camera over the whole lens image; a player off the image centre must still stand upright
and face the right way in the world (tools/body_pose.py: model_axes)."""
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import body_pose as bp
from tests.test_body_pose import NAMES, mhr_person

F = 1000.0
PP = np.array([1024.0, 512.0])


def pinhole_rays(cam, lens, pixels):
    """A distortion-free lens with the model's own camera, looking along world +y: pixel right = +x, pixel down = -z."""
    p = np.asarray(pixels, float).reshape(-1, 2)
    d = np.column_stack([(p[:, 0] - PP[0]) / F, np.ones(len(p)), -(p[:, 1] - PP[1]) / F])
    return d / np.linalg.norm(d, axis=1, keepdims=True)


def reading(at_pixel, depth=20.0, kp=None):
    """One reading of an upright person (model camera axes) placed so that its pelvis appears at at_pixel."""
    kp = mhr_person() if kp is None else kp
    t = np.array([*(np.asarray(at_pixel, float) - PP) / F * depth, depth])
    p = kp[0] + t
    kp2d = F * p[:, :2] / p[:, 2:3] + PP
    c = np.asarray(at_pixel, float)
    return {"ids": np.array(["a"]), "player": np.array([0]), "frame": np.array([0]), "lens": np.array([0]),
            "box": np.array([[c[0] - 30, c[1] - 60, c[0] + 30, c[1] + 60]]), "kp3d": kp, "kp2d": kp2d[None], "cam_t": t[None],
            "focal": np.array([F])}


def lean(out):
    """Angle of pelvis -> neck against the vertical (deg)."""
    up = out[0, NAMES.index("neck")]
    return float(np.degrees(np.arccos(up[2] / np.linalg.norm(up))))


class ModelCameraTest(unittest.TestCase):
    def test_principal_point_is_found_from_the_reading(self):
        r = reading((1700.0, 300.0))
        pp = bp.principal_point(r["kp3d"][0], r["kp2d"][0], r["cam_t"][0], F)
        np.testing.assert_allclose(pp, PP, atol=1e-6)

    def test_player_at_the_image_edge_stands_upright(self):
        for pixel in ((1024.0, 512.0), (1900.0, 512.0), (150.0, 900.0), (1900.0, 100.0)):
            out = bp.world_joints(reading(pixel), "a", 1, None, pinhole_rays, NAMES)
            self.assertLess(lean(out), 0.01, pixel)

    def test_without_the_correction_he_would_lean_by_the_angle_off_the_centre(self):
        r = reading((1900.0, 100.0))
        bare = {k: v for k, v in r.items() if k not in ("kp2d", "cam_t", "focal")}
        self.assertGreater(lean(bp.world_joints(bare, "a", 1, None, pinhole_rays, NAMES)), 10)

    def test_heading_is_kept_at_the_image_edge(self):
        out = bp.world_joints(reading((1900.0, 512.0)), "a", 1, None, pinhole_rays, NAMES)
        hips = out[0, NAMES.index("lHip")] - out[0, NAMES.index("rHip")]
        np.testing.assert_allclose(hips / np.linalg.norm(hips), (1, 0, 0), atol=1e-9)   # facing the camera as read, not turned

    def test_readings_without_the_model_camera_keep_the_crop_axes(self):
        r = reading((1024.0, 512.0))
        np.testing.assert_allclose(bp.model_axes({"kp3d": r["kp3d"]}, 0, np.array([1900.0, 100.0])), np.eye(3))


if __name__ == "__main__":
    unittest.main()
