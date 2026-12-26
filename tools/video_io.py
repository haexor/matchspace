"""Opening a video for the tools. An unreadable file must stop a tool: OpenCV otherwise returns no frames without an error, and the tool
writes an empty result or cache that later runs take for real."""
import subprocess
from collections.abc import Iterable
from itertools import chain

import cv2
import numpy as np

VIDEO_FPS = 30000 / 1001   # frame rate of the Veo videos (29.97 Hz)
SCENE_FPS = 25             # frame rate of the scenes; scene_positions.OUT_FPS is the same number (video_io cannot import it: cycle via veo_camera)


def frame_rate(path) -> float:
    """Frame rate of the video file; the Veo rate when the file does not state a usable one."""
    cap = open_video(path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    cap.release()
    return float(fps) if 1.0 <= fps <= 240.0 else VIDEO_FPS


def write_video(path, frames: Iterable[np.ndarray], fps, crf=12) -> None:
    """Writes BGR frames (all the same size, at least one) as H.264 at `fps`; a low crf keeps the picture close to the source for the later steps.
    frames may be a generator, so a long video never lies in memory as a whole."""
    frames = iter(frames)
    first = next(frames)
    h, w = first.shape[:2]
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
                           "-c:v", "libx264", "-crf", str(crf), "-preset", "medium", "-pix_fmt", "yuv420p", "-an", str(path)], stdin=subprocess.PIPE)
    for image in chain([first], frames):
        ff.stdin.write(image.tobytes())
    ff.stdin.close()
    if ff.wait() != 0:
        raise OSError(f"ffmpeg could not write {path}")


def open_video(path) -> cv2.VideoCapture:
    """The opened video; OSError if it cannot be read (wrong path, missing codec)."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise OSError(f"Video cannot be read: {path}")
    return cap
