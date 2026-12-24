"""White pitch lines in an image and how far projected pitch lines lie from them (chamfer distance). Independent of the camera model:
the callers project the model samples themselves (live/calib/extrinsics.py with a fixed lens, tools/broadcast_camera.py with a zooming
broadcast camera). Drawn out of live/calib/extrinsics.py (feature 032).

World coordinates as in tools/pitch_model.py: metres, origin at the centre spot, x along the pitch, y across, z up.
"""
import cv2
import numpy as np
from scipy.ndimage import distance_transform_edt, map_coordinates
from scipy.spatial import cKDTree

import pitch_model

CLIP_PX = 30.0          # a sample further than this from any line pixel counts as this much
LINE_SAMPLES = 400      # line pixels sampled for the side "line pixel -> nearest model sample"
MIN_SEEN = 30           # fewer visible model samples than this: no verdict
GRASS_FLOOR = 12.0      # grey levels: least top-hat brightness of a line on grass (faint lines under floodlight)


class NoLines(RuntimeError):
    """The image holds no pitch lines (or all of them are masked)."""


def grass(image):
    """Pixels of pitch grass (green hue, clearly saturated)."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    return (hsv[..., 0] > 30) & (hsv[..., 0] < 90) & (hsv[..., 1] > 60)


def line_mask(image, ignore=None, on_grass=False):
    """Pixels that belong to white pitch lines: bright in every colour channel and thin (white top-hat). ignore: pixels to leave out
    (graphics, players); on_grass: keep only line pixels with grass around them (drops advertising boards, stands and graphics), and take
    the brightness threshold from those pixels alone, so that white shirts and bright boards do not raise it above faint lines under
    floodlight."""
    white = image.min(axis=2) if image.ndim == 3 else image
    size = max(9, (image.shape[1] // 100) | 1)
    top = cv2.morphologyEx(white, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size)))
    allowed = np.ones(top.shape, bool)
    if on_grass and image.ndim == 3:
        allowed &= cv2.blur(grass(image).astype(np.float32), (3 * size, 3 * size)) > 0.4
    if ignore is not None:
        allowed &= ~ignore.astype(bool)
    if on_grass or ignore is not None:
        values = top[allowed]
        limit = max(GRASS_FLOOR, 0.4 * float(np.percentile(values, 99.8))) if values.size else np.inf
    else:
        limit = max(25.0, 0.4 * float(np.percentile(top, 99.8)))
    return (top > limit) & allowed


def centre_line(mask):
    """The centre of each line: pixels of the mask that are not closer to the background than a neighbour. Distances to the centre
    (not to the nearest line pixel) keep the fit centred on a thick line instead of anywhere inside it."""
    inner = distance_transform_edt(mask).astype(np.float32)
    return mask & (inner >= cv2.dilate(inner, np.ones((3, 3), np.uint8)) - 1e-6)


class Evidence:
    """Line evidence at one working size: distance of every pixel to the nearest line centre, and a sample of line pixels."""

    def __init__(self, mask, width):
        self.scale = min(1.0, width / mask.shape[1])
        small = cv2.resize(mask.astype(np.uint8) * 255, None, fx=self.scale, fy=self.scale, interpolation=cv2.INTER_AREA) > 30 if self.scale < 1 else mask
        if not small.any():
            raise NoLines("no pitch lines found in the image")
        self.size = (small.shape[1], small.shape[0])
        ridge = centre_line(small)
        self.dist = distance_transform_edt(~ridge).astype(np.float32)
        ys, xs = np.nonzero(ridge)
        pick = np.linspace(0, len(xs) - 1, min(len(xs), LINE_SAMPLES)).astype(int)
        self.line_pixels = np.column_stack([xs[pick], ys[pick]]).astype(float)

    def matrix(self, camera_matrix):
        """A camera matrix (3 × 3) of the full image, scaled to this working size."""
        scaled = np.array(camera_matrix, float)
        scaled[:2] *= self.scale
        return scaled


def model_points(length, width, step, crossbars=False):
    """Samples of all pitch lines (n, 3), step metres apart; the crossbars only on request (they are not on the ground)."""
    return np.concatenate([p for name, p in pitch_model.model_lines(length, width, step=step).items() if crossbars or not name.startswith("bar")])


def visible(pixels, depth, size):
    """Samples in front of the camera and inside the image."""
    return (depth > 0.5) & (pixels[:, 0] >= 0) & (pixels[:, 0] < size[0] - 1) & (pixels[:, 1] >= 0) & (pixels[:, 1] < size[1] - 1)


def chamfer_terms(pixels, depth, evidence):
    """The two sides of the chamfer distance for projected model samples (pixels at the working size of evidence): how far each visible
    sample is from the nearest line centre, and how far each line pixel is from the nearest visible sample. None when fewer than MIN_SEEN
    samples are in view."""
    seen = visible(pixels, depth, evidence.size)
    if seen.sum() < MIN_SEEN:
        return None
    to_image = np.minimum(map_coordinates(evidence.dist, [pixels[seen, 1], pixels[seen, 0]], order=1, mode="nearest"), CLIP_PX)
    to_model = np.minimum(cKDTree(pixels[seen]).query(evidence.line_pixels)[0], CLIP_PX)
    return to_image, to_model, seen


def chamfer_residuals(pixels, depth, evidence):
    """A residual vector of fixed length (one entry per model sample plus one per line pixel); samples out of view count as 0, and the
    two sides are weighted equally. Without the second side a view that sees more lines would always look better."""
    terms = chamfer_terms(pixels, depth, evidence)
    if terms is None:
        return np.full(len(pixels) + len(evidence.line_pixels), CLIP_PX)
    to_image, to_model, seen = terms
    out = np.zeros(len(pixels) + len(to_model))
    out[:len(pixels)][seen] = to_image * np.sqrt(len(to_model) / len(to_image))
    out[len(pixels):] = to_model
    return out


def chamfer_score(pixels, depth, evidence):
    """Mean distance of both sides (pixels at the working size); infinite when too little is in view."""
    terms = chamfer_terms(pixels, depth, evidence)
    return np.inf if terms is None else float(terms[0].mean() + terms[1].mean())
