"""A synthetic pitch image for the calibration tests: lines drawn white through a known camera."""
import cv2
import numpy as np

from live.calib import extrinsics
from live.common import repo_tools

repo_tools.use_tools()
import pitch_model   # noqa: E402

SIZE = (1920, 1080)
K = np.array([[2250.0, 0, 960.0], [0, 2250.0, 540.0], [0, 0, 1]])
NO_DIST = np.zeros(5)
TRUE_POSE = extrinsics.look_at_pose((6.0, -42.0, 6.0), (0.0, -8.0, 0.0))


def render_pitch(pose, k=K, dist=NO_DIST, size=SIZE, length=105.0, width=68.0, seed=0):
    """A grass-coloured image with the pitch lines drawn white through the camera model."""
    rng = np.random.default_rng(seed)
    img = np.empty((size[1], size[0], 3), np.uint8)
    img[:] = (45, 125, 55)
    img = np.clip(img.astype(int) + rng.integers(-12, 13, img.shape), 0, 255).astype(np.uint8)
    for pts in pitch_model.model_lines(length, width, step=0.04).values():
        if pts[0, 2] > 0:
            continue                                   # crossbars are not drawn in this image
        px, _ = cv2.projectPoints(pts, pose.rvec, pose.tvec, k, dist)
        px = px.reshape(-1, 2)
        depth = (cv2.Rodrigues(pose.rvec)[0] @ pts.T).T[:, 2] + pose.tvec[2]
        for (u, v), z in zip(px, depth):
            if z > 0 and 0 <= u < size[0] and 0 <= v < size[1]:
                cv2.circle(img, (int(round(u)), int(round(v))), max(1, int(round(0.06 * k[0, 0] / z))), (240, 240, 240), -1)
    return img
