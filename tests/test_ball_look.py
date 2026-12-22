import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import ball_look as bl


def patch(colour, ball=None):
    img = np.zeros((60, 60, 3), np.uint8)
    img[:] = (30, 70, 30)                          # grass (BGR)
    if ball:
        img[ball[0]:ball[1], ball[0]:ball[1]] = colour
    return img


class WhiteShareTest(unittest.TestCase):
    def test_white_ball_scores_high(self):
        self.assertGreater(bl.white_share(patch((235, 235, 235), (26, 36)), 31, 31), bl.MIN_WHITE * 3)

    def test_orange_marker_scores_zero(self):
        self.assertLess(bl.white_share(patch((0, 120, 255), (26, 36)), 31, 31), bl.MIN_WHITE)

    def test_bare_grass_scores_zero(self):
        self.assertEqual(bl.white_share(patch((0, 0, 0)), 30, 30), 0.0)

    def test_edge_of_image_does_not_fail(self):
        self.assertEqual(bl.white_share(patch((0, 0, 0)), 0, 0), 0.0)
        self.assertEqual(bl.white_share(patch((0, 0, 0)), 500, 500), 0.0)


class BallColourTest(unittest.TestCase):
    YELLOW = (60, 240, 215)   # BGR of a yellow-green match ball under floodlight

    def test_yellow_ball_is_yellow_and_not_white(self):
        img = patch(self.YELLOW, (26, 36))
        self.assertGreater(bl.yellow_share(img, 31, 31), bl.MIN_WHITE * 3)
        self.assertLess(bl.white_share(img, 31, 31), bl.MIN_WHITE)

    def test_grass_white_ball_and_orange_marker_are_not_yellow(self):
        grass = np.full((60, 60, 3), (40, 130, 100), np.uint8)
        for img in (grass, patch((235, 235, 235), (26, 36)), patch((0, 120, 255), (26, 36))):
            self.assertLess(bl.yellow_share(img, 31, 31), bl.MIN_WHITE)
        self.assertEqual(bl.yellow_share(grass, 500, 500), 0.0)

    def test_sure_hits_decide_the_colour(self):
        ball, spot = [0, 1, 1, 0.7, 0.0, 0.3], [0, 9, 9, 0.4, 0.3, 0.0]
        self.assertEqual(bl.ball_colour([[ball, spot], [ball]]), "yellow")
        self.assertEqual(bl.ball_colour([[spot], [ball, spot, spot]]), "white")

    def test_weak_hits_have_no_say(self):
        self.assertEqual(bl.ball_colour([[[0, 1, 1, 0.1, 0.0, 0.5]]] * 20), "white")
        self.assertEqual(bl.ball_colour([[], []]), "white")


if __name__ == "__main__":
    unittest.main()
