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
        self.assertEqual(fv.PANORAMA, (video_io.VIDEO_FPS, 2))
        self.assertEqual(fv.layout(BROADCAST), (25.0, 1))

    def test_broadcast_clip_frame_is_the_scene_frame(self):
        self.assertEqual(fv.video_frames(40, fv.layout(BROADCAST).fps), (40, 41))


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
