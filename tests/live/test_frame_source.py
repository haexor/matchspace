import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from live.common import frame_source

S = 1_000_000_000


def make_video(path, frames=10, fps=10, size=(64, 48)):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), fps, size)
    for i in range(frames):
        img = np.full((size[1], size[0], 3), i * 20, np.uint8)
        writer.write(img)
    writer.release()


class FakeCapture:
    def __init__(self, frames):
        self.frames = list(frames)
        self.released = False
        self.set_calls = []

    def read(self):
        if not self.frames:
            return False, None
        return True, self.frames.pop(0)

    def set(self, prop, value):
        self.set_calls.append((prop, value))
        return True

    def release(self):
        self.released = True


class FileSourceTests(unittest.TestCase):
    def test_frames_are_numbered_and_timed(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "a.avi"
            make_video(video, frames=10, fps=10)
            with frame_source.FileSource(video, start_time_ns=100 * S) as source:
                frames = list(source)
        self.assertEqual([f.number for f in frames], list(range(10)))
        self.assertEqual(frames[0].time_ns, 100 * S)
        self.assertEqual(frames[5].time_ns, 100 * S + S // 2)
        self.assertEqual(frames[0].image.shape, (48, 64, 3))

    def test_index_times_override_the_nominal_rate(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "a.avi"
            make_video(video, frames=3, fps=10)
            index = [7 * S, 7 * S + 40_000_000, 7 * S + 90_000_000]
            with frame_source.FileSource(video, times_ns=index) as source:
                times = [f.time_ns for f in source]
        self.assertEqual(times, index)

    def test_missing_file_is_an_error(self):
        with self.assertRaises(FileNotFoundError):
            frame_source.FileSource("no-such-file.avi").open()


class CameraSourceTests(unittest.TestCase):
    def test_numbers_rise_and_times_come_from_the_clock(self):
        images = [np.zeros((4, 4, 3), np.uint8) for _ in range(3)]
        cap = FakeCapture(images)
        ticks = iter([10 * S, 11 * S, 12 * S])
        source = frame_source.CameraSource("/dev/video0", 4, 4, 30, capture_factory=lambda device: cap, clock=lambda: next(ticks))
        with source:
            frames = list(source)
        self.assertEqual([f.number for f in frames], [0, 1, 2])
        self.assertEqual([f.time_ns for f in frames], [10 * S, 11 * S, 12 * S])
        self.assertTrue(cap.released)

    def test_requests_mjpeg_size_and_rate(self):
        cap = FakeCapture([])
        source = frame_source.CameraSource("/dev/video0", 3840, 2160, 30, capture_factory=lambda device: cap)
        source.open()
        props = dict(cap.set_calls)
        self.assertEqual(props[cv2.CAP_PROP_FRAME_WIDTH], 3840)
        self.assertEqual(props[cv2.CAP_PROP_FRAME_HEIGHT], 2160)
        self.assertEqual(props[cv2.CAP_PROP_FPS], 30)
        self.assertEqual(props[cv2.CAP_PROP_FOURCC], cv2.VideoWriter_fourcc(*"MJPG"))
        source.close()

    def test_raw_mode_passes_the_mjpeg_bytes_on(self):
        packet = np.frombuffer(b"\xff\xd8jpegdata\xff\xd9", np.uint8).reshape(1, -1)
        cap = FakeCapture([packet])
        source = frame_source.CameraSource("/dev/video0", 4, 4, 30, capture_factory=lambda device: cap, raw=True)
        with source:
            frame = source.read()
        self.assertEqual(frame.jpeg, b"\xff\xd8jpegdata\xff\xd9")
        self.assertIsNone(frame.image)
        self.assertEqual(dict(cap.set_calls)[cv2.CAP_PROP_CONVERT_RGB], 0)

    def test_read_before_open_is_an_error(self):
        source = frame_source.CameraSource("/dev/video0", 4, 4, 30, capture_factory=lambda device: FakeCapture([]))
        with self.assertRaises(RuntimeError):
            source.read()


if __name__ == "__main__":
    unittest.main()
