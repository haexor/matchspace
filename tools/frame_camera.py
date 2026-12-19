"""Cameras that move: a broadcast camera has one position for the whole shot and its own rotation and focal length in every frame
(feature 032). Each frame is handed to the camera maths of tools/veo_camera.py as a camera with one lens, so project, rays and to_ground
work unchanged; the fixed Veo panorama is the same camera in every frame and keeps its two lenses.

Broadcast camera file (data-model.md of 032): kind "broadcast", pitch {length, width, assumed}, position [x, y, z], lensSize [w, h],
firstFrame (video frame of frame 0), fps, frames [{R (world -> camera, 3 × 3), K [fx, fy, cx, cy], dist [6], inferred, fitPx}].
Detections of a broadcast clip carry kind "broadcast" and one lens per frame, BROADCAST_LENS.
"""
import numpy as np
from scipy.spatial.transform import Rotation

import veo_camera

BROADCAST_LENS = "main"                          # the one lens of a broadcast frame (key in det.json, like "left"/"right" for Veo)
IDENTITY_MAP = (0.0, 1.0, 0.0, 1.0, 1e9, 1.0)   # sensor = image: no offset, no scale, no kink row


def is_broadcast(data):
    """True for a broadcast camera file or the detections of a broadcast clip."""
    return data.get("kind") == "broadcast"


def lens_names(data):
    """The lenses of one frame, from a camera or a detection file: the two halves of the Veo panorama, or the one broadcast view."""
    return (BROADCAST_LENS,) if is_broadcast(data) else veo_camera.LENSES


def views(data, image):
    """The lens images of one video frame as (lens, image): Veo stacks two lenses (top: left, bottom: right), a broadcast frame is one view."""
    if is_broadcast(data):
        return [(BROADCAST_LENS, image)]
    half = image.shape[0] // 2
    return [(veo_camera.LENSES[0], image[:half]), (veo_camera.LENSES[1], image[half:])]


def lens_height(data, image_height):
    """Height of one lens image in a video frame of this height."""
    return image_height if is_broadcast(data) else image_height // 2


def at(cam, frame):
    """The camera of video frame `frame` of the clip, in the form project/rays/to_ground take. A Veo camera is the same for every frame."""
    if not is_broadcast(cam):
        return cam
    frame = int(frame)
    if not 0 <= frame < len(cam["frames"]):
        raise IndexError(f"frame {frame} is outside the camera (0..{len(cam['frames']) - 1})")
    cache = cam.setdefault("_at", {})
    if frame not in cache:
        f = cam["frames"][frame]
        view = {"kind": "broadcast-frame", "pitch": cam["pitch"], "position": cam["position"], "lensSize": cam["lensSize"],
                "rotation": Rotation.from_matrix(np.asarray(f["R"], float)).as_rotvec(),
                "lenses": {BROADCAST_LENS: {"R": np.eye(3), "t": np.zeros(3), "K": f["K"], "dist": f["dist"], "map": IDENTITY_MAP}}}
        cache[frame] = veo_camera.prepare(view)
    return cache[frame]
