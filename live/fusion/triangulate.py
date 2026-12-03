"""Robust triangulation of one point seen by several calibrated units (R8, used by the evaluation now and by fusion later).

Every observation is a pixel in one camera. For each pair of views the point nearest to both rays is found; the pair whose point
reprojects within a threshold in the most views wins (RANSAC over pairs, a unit sees a point from at most a handful of views), and the
inliers are refined together by minimising the reprojection error. Observations that disagree (a wrong person, a false ball) are dropped.
"""
from dataclasses import dataclass
from itertools import combinations

import cv2
import numpy as np
from scipy.optimize import least_squares

from live.calib import extrinsics

REPROJECTION_PX = 8.0        # an observation is an inlier when the point reprojects this close (at 3840 px image width)
MIN_RAY_ANGLE_DEG = 2.0      # rays closer to parallel than this give no usable depth


@dataclass(frozen=True)
class Camera:
    camera_matrix: np.ndarray
    dist_coeffs: np.ndarray
    pose: extrinsics.Pose
    width: int = 3840        # image width in pixels, scales the reprojection threshold


@dataclass(frozen=True)
class Triangulated:
    point: np.ndarray        # pitch coordinates in metres
    error_px: float          # median reprojection error over the inliers, scaled to 3840 px width
    inliers: tuple           # indices of the observations used


def _ray(camera, pixel):
    """Origin and unit direction of the ray through a pixel, in pitch coordinates."""
    normal = cv2.undistortPoints(np.asarray(pixel, float).reshape(1, 1, 2), np.asarray(camera.camera_matrix, float),
                                 np.asarray(camera.dist_coeffs, float)).reshape(2)
    direction = np.array([normal[0], normal[1], 1.0]) @ camera.pose.rotation()      # camera ray in pitch directions
    return camera.pose.position(), direction / np.linalg.norm(direction)


def _midpoint(rays):
    """The point nearest to all rays in the least-squares sense, or None when they are (nearly) parallel."""
    a = np.zeros((3, 3))
    b = np.zeros(3)
    for origin, direction in rays:
        m = np.eye(3) - np.outer(direction, direction)
        a += m
        b += m @ origin
    if np.linalg.cond(a) > 1e8:
        return None
    return np.linalg.solve(a, b)


def _errors(cameras, pixels, point):
    """Reprojection error in pixels of point in every view; inf where the point is behind a camera. Scaled to 3840 px width."""
    errors = []
    for camera, pixel in zip(cameras, pixels):
        projected, depth = extrinsics.project(camera.pose, camera.camera_matrix, camera.dist_coeffs, point)
        err = np.linalg.norm(projected[0] - np.asarray(pixel, float)) * 3840.0 / camera.width
        errors.append(err if depth[0] > 0 else np.inf)
    return np.array(errors)


def triangulate(observations, threshold_px=REPROJECTION_PX):
    """observations: [(Camera, (u, v)), ...] with at most one per unit. Returns Triangulated, or None when fewer than two views agree."""
    cameras = [c for c, _ in observations]
    pixels = [np.asarray(p, float) for _, p in observations]
    if len(observations) < 2:
        return None
    rays = [_ray(c, p) for c, p in zip(cameras, pixels)]
    best = None
    for i, j in combinations(range(len(observations)), 2):
        if np.degrees(np.arccos(np.clip(np.dot(rays[i][1], rays[j][1]), -1, 1))) < MIN_RAY_ANGLE_DEG:
            continue
        point = _midpoint([rays[i], rays[j]])
        if point is None:
            continue
        errors = _errors(cameras, pixels, point)
        inliers = np.flatnonzero(errors <= threshold_px)
        if len(inliers) < 2:
            continue
        key = (len(inliers), -float(np.median(errors[inliers])))
        if best is None or key > best[0]:
            best = (key, point, inliers)
    if best is None:
        return None
    _, point, inliers = best
    point = _refine(point, [cameras[k] for k in inliers], [pixels[k] for k in inliers])
    errors = _errors(cameras, pixels, point)
    inliers = np.flatnonzero(errors <= threshold_px)      # the refined point may have gained or lost a view
    if len(inliers) < 2:
        return None
    return Triangulated(point, float(np.median(errors[inliers])), tuple(int(k) for k in inliers))


def _refine(point, cameras, pixels):
    def residuals(x):
        out = []
        for camera, pixel in zip(cameras, pixels):
            projected, _ = extrinsics.project(camera.pose, camera.camera_matrix, camera.dist_coeffs, x)
            out.extend((projected[0] - pixel) * 3840.0 / camera.width)
        return out
    return least_squares(residuals, point, loss="soft_l1", f_scale=2.0).x
