"""Lens intrinsics from checkerboard images (data-model.md Intrinsics): matrix, distortion, RMS in pixels, stored per camera serial."""
import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import cv2
import numpy as np

from live.common import files

MIN_VIEWS = 6


class IntrinsicsError(ValueError):
    pass


@dataclass
class Intrinsics:
    camera_serial: str
    image_size: tuple                 # (width, height)
    matrix: list                      # 3 x 3
    distortion: list                  # k1, k2, p1, p2, k3
    rms_pixels: float
    date: str = field(default_factory=lambda: date.today().isoformat())

    def camera_matrix(self):
        return np.array(self.matrix, float)

    def dist_coeffs(self):
        return np.array(self.distortion, float)


def find_corners(image, board):
    """Inner corners of a checkerboard (board = corners across, down) refined to sub-pixel, shape (n, 2); None when it is not found."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    found, corners = cv2.findChessboardCorners(gray, board, cv2.CALIB_CB_ADAPTIVE_THRESH | cv2.CALIB_CB_NORMALIZE_IMAGE)
    if not found:
        return None
    corners = cv2.cornerSubPix(gray, corners, (11, 11), (-1, -1), (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 40, 0.001))
    return corners.reshape(-1, 2)


def calibrate(images, board=(9, 6), square_mm=25.0, camera_serial=""):
    """Calibrates from images that all have the same size; at least MIN_VIEWS must show the whole board."""
    if len(board) != 2 or any(not isinstance(n, (int, np.integer)) or isinstance(n, bool) or n < 2 for n in board):
        raise IntrinsicsError("the checkerboard needs at least 2 inner corners in each direction")
    if not np.isfinite(square_mm) or square_mm <= 0:
        raise IntrinsicsError("checkerboard square size must be finite and positive")
    sizes = {(im.shape[1], im.shape[0]) for im in images}
    if len(sizes) != 1:
        raise IntrinsicsError("all images must have the same size")
    size = sizes.pop()
    grid = np.zeros((board[0] * board[1], 3), np.float32)
    grid[:, :2] = np.mgrid[0:board[0], 0:board[1]].T.reshape(-1, 2) * (square_mm / 1000.0)
    points, corners = [], []
    for image in images:
        found = find_corners(image, board)
        if found is not None:
            points.append(grid)
            corners.append(found.astype(np.float32).reshape(-1, 1, 2))
    if len(points) < MIN_VIEWS:
        raise IntrinsicsError(f"the board was found in {len(points)} images, at least {MIN_VIEWS} are needed")
    rms, matrix, dist, _, _ = cv2.calibrateCamera(points, corners, size, None, None)
    return Intrinsics(camera_serial, size, matrix.tolist(), dist.reshape(-1)[:5].tolist(), float(rms))


def save(result, target):
    """Writes the intrinsics as JSON: into the folder `target` as `intrinsics-<serial>.json`, or to the file `target`. Returns the path."""
    target = Path(target)
    if target.suffix != ".json":
        target = target / f"intrinsics-{result.camera_serial or 'unknown'}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    files.write_json(target, {
        "cameraSerial": result.camera_serial, "imageSize": list(result.image_size), "matrix": result.matrix,
        "distortion": result.distortion, "rmsPixels": result.rms_pixels, "date": result.date}, indent=2)
    return target


def load(path):
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return Intrinsics(raw["cameraSerial"], tuple(raw["imageSize"]), raw["matrix"], raw["distortion"], raw["rmsPixels"], raw["date"])
