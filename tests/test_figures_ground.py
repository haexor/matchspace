import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
from figures import ground_picture

GRASS, LINE, GREY = (40, 110, 50), (220, 220, 220), (130, 130, 130)
MARGIN = {"left": 2, "right": 2, "far": 2, "near": 2}
PITCH = {"length": 40, "width": 20, "texture": {"margin": MARGIN}}
SCALE = 20


def picture():
    """The pitch from above with a halfway line, 20 pixels per metre."""
    image = np.zeros((24 * SCALE, 44 * SCALE, 3), np.float32) + GRASS
    image[:, 438:442] = LINE
    return image.astype(np.float32)


class GroundTest(unittest.TestCase):
    def test_dark_seams_beside_a_line_go_and_the_line_stays(self):
        image = picture()
        image[:, 443:446] = (20, 60, 25)
        out = ground_picture.without_seams(image)
        np.testing.assert_allclose(out[200, 444], GRASS, atol=3)
        np.testing.assert_allclose(out[200, 440], LINE)

    def test_what_lies_on_the_verge_becomes_grass(self):
        image = picture()
        image[455:475, 200:230] = GREY
        out = ground_picture.clean_verge(image, MARGIN, 40)
        np.testing.assert_allclose(out[465, 215], GRASS, atol=3)
        np.testing.assert_array_equal(out[:440], image[:440])

    def test_only_the_grass_follows_the_light(self):
        out = ground_picture.in_light(picture(), 0.5)
        np.testing.assert_allclose(out[200, 100], np.array(GRASS) / 2)
        self.assertGreater(out[200, 440].min(), 170)

    def test_grass_in_bright_sun_is_no_line(self):
        image = np.zeros((40, 40, 3), np.float32) + (120, 180, 125)
        np.testing.assert_allclose(ground_picture.in_light(image, 1.3)[20, 20], np.array((120, 180, 125)) * 1.3)

    def test_the_light_is_read_at_the_same_places_of_the_video(self):
        height, turn = 30.0, np.diag([1.0, -1, -1])                   # looks straight down, x to the right
        camera = {"C": np.array([[0, 0, height]]), "W": turn[None], "K": np.array([[300.0, 300, 200, 100]])}
        frame = (np.zeros((200, 400, 3)) + np.array(GRASS) * 1.3).astype(np.uint8)
        self.assertAlmostEqual(ground_picture.light_of_the_clip(picture(), PITCH, [(0, frame)], camera), 1.3, delta=0.02)
        self.assertEqual(ground_picture.light_of_the_clip(picture(), PITCH, [(0, frame * 0)], camera), 1)


if __name__ == "__main__":
    unittest.main()
