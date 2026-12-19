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
import video_io

BROADCAST_LENS = "main"                          # the one lens of a broadcast frame (key in det.json, like "left"/"right" for Veo)
IDENTITY_MAP = (0.0, 1.0, 0.0, 1.0, 1e9, 1.0)   # sensor = image: no offset, no scale, no kink row
FRAME_KIND = "broadcast-frame"                   # kind of the camera of one broadcast frame, as at() returns it


def is_broadcast(data):
    """True for a broadcast camera file or the detections of a broadcast clip."""
    return isinstance(data, dict) and data.get("kind") == "broadcast"


def lens_names(data):
    """The lenses of one frame, from a camera, the camera of one frame (at) or a detection file: the two halves of the Veo panorama, or
    the one broadcast view."""
    return (BROADCAST_LENS,) if isinstance(data, dict) and data.get("kind") in ("broadcast", FRAME_KIND) else veo_camera.LENSES


def views(data, image):
    """The lens images of one video frame as (lens, image): Veo stacks two lenses (top: left, bottom: right), a broadcast frame is one view."""
    if is_broadcast(data):
        return [(BROADCAST_LENS, image)]
    half = image.shape[0] // 2
    return [(veo_camera.LENSES[0], image[:half]), (veo_camera.LENSES[1], image[half:])]


def lens_images(image, count):
    """The lens images of a video frame that holds `count` lens images stacked (2: Veo panorama, 1: broadcast), e.g. the lens count of a
    keypoint index."""
    h = image.shape[0] // count
    return [image[i * h:(i + 1) * h] for i in range(count)]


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
        view = {"kind": FRAME_KIND, "pitch": cam["pitch"], "position": cam["position"], "lensSize": cam["lensSize"],
                "rotation": Rotation.from_matrix(np.asarray(f["R"], float)).as_rotvec(),
                "lenses": {BROADCAST_LENS: {"R": np.eye(3), "t": np.zeros(3), "K": f["K"], "dist": f["dist"], "map": IDENTITY_MAP}}}
        cache[frame] = veo_camera.prepare(view)
    return cache[frame]


def of(cam, frame):
    """cam itself, or for a function frame -> camera (a moving camera handed to code that works frame by frame) its camera of `frame`."""
    return cam(frame) if callable(cam) else cam


def by_output_frame(cam):
    """cam for the Veo panorama; for a broadcast camera a function output frame (video_io.SCENE_FPS) -> camera of the nearest video frame."""
    if not is_broadcast(cam):
        return cam
    ratio, last = float(cam["fps"]) / video_io.SCENE_FPS, len(cam["frames"]) - 1
    return lambda f: at(cam, min(int(round(f * ratio)), last))


def groups(cam, frames):
    """Splits rows by the camera they need: yields (camera, rows) with `frames` the video frame of each row. A Veo camera serves all rows
    at once; a broadcast camera one video frame at a time."""
    frames = np.asarray(frames)
    if not is_broadcast(cam):
        yield cam, np.arange(len(frames))
        return
    for f in np.unique(frames):
        yield at(cam, f), np.flatnonzero(frames == f)
