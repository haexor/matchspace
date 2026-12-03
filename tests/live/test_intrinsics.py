import json
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from live.calib import intrinsics

SIZE = (1280, 960)
BOARD = (9, 6)                 # inner corners
SQUARE_MM = 25.0
K = np.array([[900.0, 0, 640.0], [0, 900.0, 480.0], [0, 0, 1]])
DIST = np.array([-0.12, 0.03, 0.0005, -0.0004, 0.0])


def board_image(rvec, tvec, k=K, dist=DIST, size=SIZE):
    """Draws the checkerboard through the camera model: every square is a polygon whose edges are projected point by point."""
    img = np.full((size[1], size[0], 3), 255, np.uint8)
    n = 8
    for i in range(BOARD[0] + 1):
        for j in range(BOARD[1] + 1):
            if (i + j) % 2:
                continue
            t = np.linspace(0, 1, n)
            x0, y0 = (i - 1) * SQUARE_MM / 1000, (j - 1) * SQUARE_MM / 1000
            s = SQUARE_MM / 1000
            edge = np.concatenate([
                np.column_stack([x0 + t * s, np.full(n, y0)]), np.column_stack([np.full(n, x0 + s), y0 + t * s]),
                np.column_stack([x0 + s - t * s, np.full(n, y0 + s)]), np.column_stack([np.full(n, x0), y0 + s - t * s])])
            pts3 = np.column_stack([edge, np.zeros(len(edge))])
            px, _ = cv2.projectPoints(pts3, rvec, tvec, k, dist)
            cv2.fillPoly(img, [np.round(px.reshape(-1, 2) * 16).astype(np.int32)], (0, 0, 0), lineType=cv2.LINE_AA, shift=4)
    return img


def views(count=14, seed=3):
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(count):
        rvec = np.array([rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), rng.uniform(-0.3, 0.3)])
        tvec = np.array([rng.uniform(-0.12, -0.05), rng.uniform(-0.09, -0.03), rng.uniform(0.35, 0.55)])
        out.append(board_image(rvec, tvec))
    return out


class IntrinsicsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.images = views()

    def test_finds_the_inner_corners(self):
        corners = intrinsics.find_corners(self.images[0], BOARD)
        self.assertIsNotNone(corners)
        self.assertEqual(corners.shape, (BOARD[0] * BOARD[1], 2))

    def test_no_board_gives_none(self):
        self.assertIsNone(intrinsics.find_corners(np.full((200, 200, 3), 128, np.uint8), BOARD))

    def test_calibration_recovers_the_camera(self):
        result = intrinsics.calibrate(self.images, board=BOARD, square_mm=SQUARE_MM, camera_serial="SN123")
        self.assertEqual(result.camera_serial, "SN123")
        self.assertEqual(result.image_size, SIZE)
        self.assertAlmostEqual(result.matrix[0][0], 900.0, delta=20.0)
        self.assertAlmostEqual(result.matrix[1][1], 900.0, delta=20.0)
        self.assertAlmostEqual(result.matrix[0][2], 640.0, delta=15.0)
        self.assertLess(result.rms_pixels, 1.0)
        self.assertLess(result.distortion[0], 0)                 # barrel distortion, as drawn

    def test_too_few_usable_images_is_an_error(self):
        blank = np.full((SIZE[1], SIZE[0], 3), 200, np.uint8)
        with self.assertRaises(intrinsics.IntrinsicsError):
            intrinsics.calibrate([self.images[0], blank, blank], board=BOARD, square_mm=SQUARE_MM)

    def test_images_of_different_sizes_are_an_error(self):
        with self.assertRaises(intrinsics.IntrinsicsError):
            intrinsics.calibrate(self.images[:6] + [cv2.resize(self.images[6], (640, 480))], board=BOARD, square_mm=SQUARE_MM)

    def test_save_and_load_round_trip_per_serial(self):
        result = intrinsics.calibrate(self.images, board=BOARD, square_mm=SQUARE_MM, camera_serial="SN123")
        with tempfile.TemporaryDirectory() as tmp:
            path = intrinsics.save(result, tmp)
            self.assertEqual(path.name, "intrinsics-SN123.json")
            self.assertEqual(json.loads(path.read_text())["cameraSerial"], "SN123")
            loaded = intrinsics.load(path)
        self.assertEqual(loaded.camera_serial, "SN123")
        np.testing.assert_allclose(loaded.camera_matrix(), result.camera_matrix())
        np.testing.assert_allclose(loaded.dist_coeffs(), result.dist_coeffs())

    def test_save_to_an_explicit_file(self):
        result = intrinsics.calibrate(self.images, board=BOARD, square_mm=SQUARE_MM)
        with tempfile.TemporaryDirectory() as tmp:
            path = intrinsics.save(result, Path(tmp) / "mine.json")
            self.assertEqual(path.name, "mine.json")


if __name__ == "__main__":
    unittest.main()
