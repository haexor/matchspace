"""tools/video_io.py: frame rate read from the file, Veo rate as fallback (032)."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import video_io  # noqa: E402


def write_clip(path, fps):
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), fps, (64, 48))
    for i in range(5):
        out.write(np.full((48, 64, 3), i * 40, np.uint8))
    out.release()


class FrameRate(unittest.TestCase):
    def test_rate_of_the_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            for fps in (25.0, 50.0):
                path = Path(tmp) / f"clip{int(fps)}.avi"
                write_clip(path, fps)
                self.assertAlmostEqual(video_io.frame_rate(path), fps, places=3)

    def test_unusable_rate_falls_back_to_veo(self):
        fake = mock.Mock()
        fake.isOpened.return_value = True
        fake.get.return_value = 0.0
        with mock.patch.object(video_io.cv2, "VideoCapture", return_value=fake):
            self.assertAlmostEqual(video_io.frame_rate("any.mp4"), video_io.VIDEO_FPS)

    def test_unreadable_file_is_an_error(self):
        with self.assertRaises(OSError):
            video_io.frame_rate("/nonexistent/clip.mp4")


if __name__ == "__main__":
    unittest.main()
