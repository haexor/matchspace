"""One interface for frames, two sources: a V4L2 camera and a recorded file for replay. Every frame has a number and a capture time."""
import math
import time
from dataclasses import dataclass

import cv2


@dataclass
class Frame:
    number: int
    time_ns: int
    image: object                 # BGR array
    jpeg: bytes | None = None     # the camera's own MJPEG bytes when a source can provide them


class FrameSource:
    """Iterate to get frames; use as a context manager or call open() and close()."""

    def open(self):
        raise NotImplementedError

    def read(self):
        """Returns the next Frame or None at the end of the source."""
        raise NotImplementedError

    def close(self):
        raise NotImplementedError

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, *exc):
        self.close()

    def __iter__(self):
        while True:
            frame = self.read()
            if frame is None:
                return
            yield frame


class _CvSource(FrameSource):
    def __init__(self, capture_factory):
        self._factory = capture_factory
        self._cap = None
        self._number = 0

    def _opened(self):
        if self._cap is None:
            raise RuntimeError("source is not open")
        return self._cap

    def close(self):
        if self._cap is not None:
            self._cap.release()
            self._cap = None


class FileSource(_CvSource):
    """Replays a video file. Times come from times_ns (one per frame, e.g. a recorder's frame-time index) or, without it,
    from start_time_ns plus frame number divided by the file's frame rate."""

    def __init__(self, path, start_time_ns=0, times_ns=None):
        super().__init__(lambda p: cv2.VideoCapture(str(p)))
        self.path = path
        self.start_time_ns = start_time_ns
        self.times_ns = times_ns
        self._fps = 0.0

    def open(self):
        import os
        if not os.path.exists(self.path):
            raise FileNotFoundError(self.path)
        self._cap = self._factory(self.path)
        if hasattr(self._cap, "isOpened") and not self._cap.isOpened():
            self.close()
            raise OSError(f"cannot open {self.path}")
        self._fps = self._cap.get(cv2.CAP_PROP_FPS) or 0.0
        if self.times_ns is None and (not math.isfinite(self._fps) or self._fps <= 0):
            self.close()
            raise OSError(f"video has no valid frame rate: {self.path}")
        self._number = 0

    def read(self):
        ok, image = self._opened().read()
        if not ok:
            return None
        number = self._number
        self._number += 1
        if self.times_ns is not None:
            t = self.times_ns[number]
        else:
            t = self.start_time_ns + round(number * 1e9 / self._fps)
        return Frame(number, t, image)


class CameraSource(_CvSource):
    """A V4L2 camera asked for MJPEG at width x height and fps. A frame's capture time is the clock reading right after the grab.
    With raw=True the camera's MJPEG bytes are passed on undecoded in Frame.jpeg (image is None), which is what the recorder copies."""

    def __init__(self, device, width, height, fps, capture_factory=None, clock=time.time_ns, raw=False):
        super().__init__(capture_factory or (lambda d: cv2.VideoCapture(d, cv2.CAP_V4L2)))
        self.device = device
        self.width, self.height, self.fps = width, height, fps
        self.raw = raw
        self._clock = clock

    def open(self):
        cap = self._factory(self.device)
        if hasattr(cap, "isOpened") and not cap.isOpened():
            cap.release()
            raise OSError(f"cannot open camera {self.device}")
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        cap.set(cv2.CAP_PROP_FPS, self.fps)
        if self.raw:
            cap.set(cv2.CAP_PROP_CONVERT_RGB, 0)       # V4L2 then returns the compressed frame as a 1 x N byte array
        self._cap = cap
        self._number = 0

    def read(self):
        ok, image = self._opened().read()
        if not ok:
            return None
        t = self._clock()
        number = self._number
        self._number += 1
        if self.raw:
            return Frame(number, t, None, jpeg=bytes(image.reshape(-1)))
        return Frame(number, t, image)
