import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import fidelity_video as fv
import scene_reference
import video_io

BROADCAST = {"kind": "broadcast", "fps": 25.0, "lensSize": [1280, 720], "frames": []}


class FakeCapture:
    def __init__(self, image):
        self.image, self.pos = image, 0

    def set(self, prop, value):
        self.pos = int(value)

    def read(self):
        return True, self.image


class LayoutTest(unittest.TestCase):
    def test_panorama_and_broadcast_layouts(self):
        self.assertEqual(fv.layout({"lensSize": [2048, 1536]}), fv.PANORAMA)
        self.assertEqual(fv.PANORAMA[:2], (video_io.VIDEO_FPS, 2))
        self.assertEqual(fv.layout(BROADCAST)[:2], (25.0, 1))

    def test_broadcast_clip_frame_is_the_scene_frame(self):
        self.assertEqual(fv.video_frames(40, fv.layout(BROADCAST).fps), (40, 41))

    def test_the_scene_does_not_reach_past_the_end_of_the_clip(self):
        clip = fv.Layout(24.0, 1, 48)                  # 2 s at 24 fps: the last scene frames round to clip frame 48
        self.assertEqual(fv.used_frame(49, clip), 47)
        self.assertEqual(fv.used_frame(25, clip), 24)
        self.assertEqual(fv.used_frame(49, fv.Layout(24.0, 1)), 47 if fv.video_frames(49, 24.0)[0] == 47 else 48)


class ReadRegionTest(unittest.TestCase):
    def setUp(self):
        self.image = np.zeros((8, 4, 3), np.uint8)
        self.image[:4] = 10
        self.image[4:] = 200

    def test_panorama_takes_the_lens_half(self):
        crop = fv.read_region(FakeCapture(self.image), 0, 1, (0, 0, 4, 4))
        self.assertEqual(crop.shape, (4, 4, 3))
        self.assertTrue((crop == 200).all())

    def test_broadcast_frame_is_one_view(self):
        crop = fv.read_region(FakeCapture(self.image), 0, 0, (0, 2, 4, 4), lenses=1)
        self.assertEqual(crop.shape, (4, 4, 3))
        self.assertEqual(int(crop[0, 0, 0]), 10)
        self.assertEqual(int(crop[3, 0, 0]), 200)


class RegionsTest(unittest.TestCase):
    def test_broadcast_region_is_the_whole_frame(self):
        tracks = np.full((10, 2, 2), np.nan)
        self.assertEqual(scene_reference.regions({}, tracks, BROADCAST, 90), [(0, 0, 0, 1280, 720)])


if __name__ == "__main__":
    unittest.main()
