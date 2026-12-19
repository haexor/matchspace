"""Camera pose in pitch coordinates (extrinsics) from the pitch lines (R7).

Pitch coordinates are those of the offline pipeline: metres, origin at the centre spot, x along the pitch, y across, z up. The pose
maps pitch points into the camera (x right, y down, z forward). Two ways in:

* solve_landmarks: known pitch points found in the image (corners, circle points, goal posts), perspective-n-point with outlier rejection;
* estimate / refine: no landmarks. The white lines are found in the image and the pitch model is moved until its projected lines lie on
  them (chamfer distance, robust loss). estimate also starts from a grid of camera positions behind the touchlines.

The line geometry comes from tools/pitch_model.py, the part of the offline line fit (tools/veo_camera.py) that is independent of the panorama lens.
"""
from dataclasses import dataclass

import cv2
import numpy as np
from scipy.ndimage import map_coordinates
from scipy.optimize import least_squares

from live.common import repo_tools

repo_tools.use_tools()
import pitch_lines   # noqa: E402
import pitch_model   # noqa: E402

WORK_WIDTHS = (480, 960, 1920)     # coarse to fine, pixels across
MODEL_STEP = 0.25                  # metres between the samples of a model line
CLIP_PX = pitch_lines.CLIP_PX       # a line sample further than this from any line pixel counts as this much
GRID_CANDIDATES = 8                # best grid starts that are pulled onto the lines at the smallest size
TOP_STARTS = 2                     # of those, the ones refined at full size


class ExtrinsicsError(RuntimeError):
    pass


@dataclass
class Pose:
    rvec: np.ndarray            # rotation vector, pitch -> camera
    tvec: np.ndarray            # translation, pitch -> camera

    def rotation(self):
        return cv2.Rodrigues(np.asarray(self.rvec, float))[0]

    def position(self):
        """The camera centre in pitch coordinates."""
        return -self.rotation().T @ np.asarray(self.tvec, float).reshape(3)

    def to_dict(self):
        return {"rotation": [float(v) for v in np.asarray(self.rvec).reshape(3)], "translation": [float(v) for v in np.asarray(self.tvec).reshape(3)]}

    @classmethod
    def from_dict(cls, raw):
        return cls(np.array(raw["rotation"], float), np.array(raw["translation"], float))


def look_at_pose(eye, target):
    """The pose of a camera at eye looking at target, with the pitch's z axis up (no roll)."""
    eye, target = np.asarray(eye, float), np.asarray(target, float)
    forward = target - eye
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, [0.0, 0.0, 1.0])
    right /= np.linalg.norm(right)
    down = np.cross(forward, right)
    rotation = np.array([right, down, forward])
    return Pose(cv2.Rodrigues(rotation)[0].reshape(3), (-rotation @ eye).reshape(3))


def project(pose, camera_matrix, dist_coeffs, points):
    """Pixels (n, 2) and depths (n,) of pitch points; a point with depth <= 0 is behind the camera."""
    points = np.asarray(points, float).reshape(-1, 3)
    depth = (pose.rotation() @ points.T).T[:, 2] + np.asarray(pose.tvec, float).reshape(3)[2]
    pixels, _ = cv2.projectPoints(points, np.asarray(pose.rvec, float), np.asarray(pose.tvec, float), camera_matrix, np.asarray(dist_coeffs, float))
    return pixels.reshape(-1, 2), depth


def ground_position(pose, camera_matrix, dist_coeffs, pixels, height=0.0):
    """Pitch coordinates (n, 3) of the points where the rays through the pixels meet the horizontal plane z = height; NaN where a ray points away from it."""
    pixels = np.asarray(pixels, float).reshape(-1, 1, 2)
    normal = cv2.undistortPoints(pixels, np.asarray(camera_matrix, float), np.asarray(dist_coeffs, float)).reshape(-1, 2)
    rays = np.column_stack([normal, np.ones(len(normal))]) @ pose.rotation()        # camera rays in pitch directions
    centre = pose.position()
    with np.errstate(divide="ignore", invalid="ignore"):
        t = (height - centre[2]) / rays[:, 2]
    t = np.where(t > 0, t, np.nan)
    return centre + rays * t[:, None]


def angle_between(a, b):
    """Angle in degrees between the viewing directions of two poses."""
    cos = np.dot(a.rotation()[2], b.rotation()[2])
    return float(np.degrees(np.arccos(np.clip(cos, -1, 1))))


def solve_landmarks(world_points, pixels, camera_matrix, dist_coeffs, reprojection_px=8.0):
    """Perspective-n-point from at least 4 known pitch points and their pixels; wrong points are rejected. Returns (pose, rms of the inliers in pixels)."""
    world_points = np.asarray(world_points, float).reshape(-1, 3)
    pixels = np.asarray(pixels, float).reshape(-1, 2)
    if len(world_points) < 4:
        raise ExtrinsicsError("at least 4 landmarks are needed")
    ok, rvec, tvec, inliers = cv2.solvePnPRansac(world_points, pixels, camera_matrix, dist_coeffs, flags=cv2.SOLVEPNP_SQPNP,
                                                 reprojectionError=reprojection_px, iterationsCount=500)
    if not ok or inliers is None or len(inliers) < 4:
        raise ExtrinsicsError("the landmarks do not agree on one camera pose")
    idx = inliers.reshape(-1)
    rvec, tvec = cv2.solvePnPRefineLM(world_points[idx], pixels[idx], camera_matrix, dist_coeffs, rvec, tvec)
    pose = Pose(rvec.reshape(3), tvec.reshape(3))
    back, _ = project(pose, camera_matrix, dist_coeffs, world_points[idx])
    return pose, float(np.sqrt(np.mean(np.sum((back - pixels[idx]) ** 2, axis=1))))


def line_mask(image):
    """Pixels that belong to white pitch lines: bright in every colour channel and thin (white top-hat)."""
    return pitch_lines.line_mask(image)


def _levels(image, camera_matrix, dist_coeffs, widths):
    if np.any(np.asarray(dist_coeffs, float) != 0):
        image = cv2.undistort(image, np.asarray(camera_matrix, float), np.asarray(dist_coeffs, float))     # the pose stays valid for the distorting lens
    mask = line_mask(image)
    try:
        return [pitch_lines.Evidence(mask, w) for w in widths]
    except pitch_lines.NoLines as error:
        raise ExtrinsicsError(str(error)) from error


def _model_points(length, width, step):
    return pitch_lines.model_points(length, width, step, crossbars=True)


def _visible(pixels, depth, size):
    return pitch_lines.visible(pixels, depth, size)


def _terms(pose, level, camera_matrix, points):
    """The two sides of the chamfer distance at one working size (tools/pitch_lines.py). None when fewer than 30 samples are in view."""
    terms = pitch_lines.chamfer_terms(*project(pose, level.matrix(camera_matrix), np.zeros(5), points), level)
    return None if terms is None else terms[:2]


def _residuals(pose, level, camera_matrix, points):
    """A residual vector of fixed length (one entry per model sample plus one per line pixel); samples out of view count as 0, and the
    two sides are weighted equally. Without the second side a pose that sees more lines would always look better."""
    return pitch_lines.chamfer_residuals(*project(pose, level.matrix(camera_matrix), np.zeros(5), points), level)


def deviations(image, camera_matrix, dist_coeffs, pose, length=105.0, width=68.0, step=0.25):
    """For every pitch line (not the crossbars) the distances in pixels, at the full size of the image, between the projected samples that lie
    in the image and the centre of the nearest line pixel there. A line that is not in view is left out. Raises ExtrinsicsError when the image has no lines."""
    level = _levels(image, camera_matrix, dist_coeffs, (image.shape[1],))[0]
    out = {}
    for name, points in pitch_model.model_lines(length, width, step=step).items():
        if name.startswith("bar"):
            continue
        pixels, depth = project(pose, level.matrix(camera_matrix), np.zeros(5), points)
        seen = _visible(pixels, depth, level.size)
        if seen.any():
            out[name] = map_coordinates(level.dist, [pixels[seen, 1], pixels[seen, 0]], order=1, mode="nearest")
    return out


def refine(image, camera_matrix, dist_coeffs, start, length=105.0, width=68.0, widths=WORK_WIDTHS):
    """Moves the pose from start until the projected pitch lines lie on the lines of the image, coarse to fine."""
    return _refine(_levels(image, camera_matrix, dist_coeffs, widths), camera_matrix, start, length, width)


def _refine(levels, camera_matrix, start, length, width):
    points = _model_points(length, width, MODEL_STEP)
    x = np.concatenate([np.asarray(start.rvec, float).reshape(3), np.asarray(start.tvec, float).reshape(3)])
    for level in levels:
        x = least_squares(lambda p: _residuals(Pose(p[:3], p[3:]), level, camera_matrix, points), x, diff_step=1e-3, x_scale=[0.01] * 3 + [0.5] * 3, ftol=1e-10, xtol=1e-10, gtol=1e-10, max_nfev=200).x
    return Pose(x[:3], x[3:])


def _grid_starts(length, width, side=None, along=None):
    """Camera positions behind the touchlines (masts 4 to 8 m out, 3 to 7 m high), looking across the pitch. side (-1 or +1) is the
    touchline the camera stands behind and along an approximate position along it; without them the whole grid is used."""
    for side in (-1, 1) if side is None else (side,):
        for position_along in np.linspace(-0.4 * length, 0.4 * length, 5) if along is None else along + np.array([-8.0, 0.0, 8.0]):
            for back in (4.0, 6.0, 8.0):
                for height in (3.0, 5.0, 7.0):
                    eye = (position_along, side * (width / 2 + back), height)
                    for shift in (-15.0, 0.0, 15.0):
                        for depth in (6.0, 18.0, 30.0, 40.0):
                            yield look_at_pose(eye, (position_along + shift, side * (width / 2 - depth), 0.0))


def _score(pose, level, camera_matrix, points):
    terms = _terms(pose, level, camera_matrix, points)
    return np.inf if terms is None else float(terms[0].mean() + terms[1].mean())


def estimate(image, camera_matrix, dist_coeffs, length=105.0, width=68.0, start=None, side=None, along=None):
    """The pose of the camera in pitch coordinates from the lines in image. With start the search is a refinement of it, otherwise a grid of
    camera positions behind the touchlines is scored first and the best few are refined. The pitch size is taken as given (measure it).
    The pitch markings look the same from both touchlines, so give side (-1 or +1: the touchline the camera stands behind) whenever you
    know it; along (metres, the mast's approximate position along the touchline) narrows the search further."""
    levels = _levels(image, camera_matrix, dist_coeffs, WORK_WIDTHS)
    if start is not None:
        return _refine(levels, camera_matrix, start, length, width)
    coarse = levels[0]
    points = _model_points(length, width, 1.0)
    scored = sorted(((_score(p, coarse, camera_matrix, points), i, p) for i, p in enumerate(_grid_starts(length, width, side, along))), key=lambda t: t[:2])
    # the grid is coarse, so the best candidates are first pulled onto the lines at the smallest size and only the best of those are refined fully
    pulled = []
    for score, _, pose in scored[:GRID_CANDIDATES]:
        if np.isfinite(score):
            near = _refine([coarse], camera_matrix, pose, length, width)
            pulled.append((_score(near, coarse, camera_matrix, points), len(pulled), near))
    fine_points = _model_points(length, width, MODEL_STEP)
    best, best_cost = None, np.inf
    for _, _, pose in sorted(pulled, key=lambda t: t[:2])[:TOP_STARTS]:
        refined = _refine(levels, camera_matrix, pose, length, width)
        cost = _score(refined, levels[-1], camera_matrix, fine_points)
        if cost < best_cost:
            best, best_cost = refined, cost
    if best is None:
        raise ExtrinsicsError("no camera position puts the pitch lines on the lines of the image")
    return best
