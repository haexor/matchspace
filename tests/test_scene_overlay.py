"""Overlay of a scene on its video (tools/scene_overlay.py): what cannot be drawn is said, not a crash."""
import sys
import unittest
from unittest import mock

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import scene_overlay

META = {"frames": 10, "entities": [{"id": "ball", "kind": "ball"}]}


class NothingToDrawTest(unittest.TestCase):
    def test_a_time_past_the_end_of_the_video_gives_no_tile(self):
        cap = mock.Mock()
        cap.read.return_value = (False, None)
        with mock.patch.object(scene_overlay.video_io, "open_video", return_value=cap), \
                mock.patch.object(scene_overlay.video_io, "frame_rate", return_value=25.0):
            self.assertIsNone(scene_overlay.draw("scene", META, np.zeros((10, 1, 3)), {}, "clip.mp4", 9.0, None, 100))
        cap.release.assert_called_once()

    def test_no_tile_at_all_ends_with_a_message(self):
        with mock.patch.object(sys, "argv", ["scene_overlay", "scene", "cam", "clip", "out.png", "1.0"]), \
                mock.patch.object(scene_overlay, "load_scene", return_value=(META, None)), \
                mock.patch.object(scene_overlay.veo_camera, "load"), mock.patch.object(scene_overlay, "draw", return_value=None):
            with self.assertRaisesRegex(SystemExit, "No crop"):
                scene_overlay.main()


if __name__ == "__main__":
    unittest.main()
