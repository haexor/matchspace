"""Opening a video (tools/video_io.py)."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import video_io

REAL_POPEN = subprocess.Popen


class OpenVideoTest(unittest.TestCase):
    def test_a_missing_or_unreadable_file_is_an_error_not_an_empty_video(self):
        with tempfile.TemporaryDirectory() as tmp:
            broken = Path(tmp) / "broken.mp4"
            broken.write_bytes(b"not a video")
            for path in (Path(tmp) / "missing.mp4", broken):
                with self.subTest(path=path.name), self.assertRaises(OSError) as caught:
                    video_io.open_video(path)
                self.assertIn(path.name, str(caught.exception))

    def test_a_readable_video_gives_its_frames(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "two.avi"
            writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 25, (32, 32))
            for value in (10, 200):
                writer.write(np.full((32, 32, 3), value, np.uint8))
            writer.release()
            cap = video_io.open_video(path)
            self.addCleanup(cap.release)
            self.assertTrue(cap.read()[0] and cap.read()[0])
            self.assertFalse(cap.read()[0])

    def test_a_failing_source_ends_the_encoder(self):
        def frames():
            yield np.zeros((32, 32, 3), np.uint8)
            raise ValueError("no picture")
        started = []

        def start(_, **options):      # stands in for ffmpeg, which is not installed everywhere: reads until its input ends
            started.append(REAL_POPEN([sys.executable, "-c", "import sys; sys.stdin.buffer.read()"], **options))
            return started[-1]
        with mock.patch.object(video_io.subprocess, "Popen", start), self.assertRaisesRegex(ValueError, "no picture"):
            video_io.write_video("x.mp4", frames(), 25)
        self.assertIsNotNone(started[0].returncode)


if __name__ == "__main__":
    unittest.main()
