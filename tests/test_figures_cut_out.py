import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
from figures import cut_out, photo_pose

GRASS, SKIN, WHITE, GREEN = (90, 130, 50), (200, 150, 120), (235, 235, 235), (20, 150, 60)


def picture(shirt=WHITE, shorts=WHITE, legs=SKIN):
    """A person (rows 10 to 189, columns 40 to 79) in front of a wall and grass, with a patch of grass left between hand and shorts. Returns RGB and alpha."""
    image, alpha = np.full((200, 120, 3), 120, np.uint8), np.zeros((200, 120))
    image[100:] = GRASS
    alpha[10:190, 40:80] = 1
    image[10:40, 40:80], image[40:100, 40:80], image[100:130, 40:80], image[130:190, 40:80] = SKIN, shirt, shorts, legs
    image[118:126, 42:50] = GRASS
    return image, alpha


class GrassTest(unittest.TestCase):
    def test_grass_beside_the_shorts_becomes_transparent(self):
        image, alpha = picture()
        out = cut_out.without_grass(image, image, alpha)
        self.assertTrue((out[118:126, 42:50, 3] == 0).all())
        self.assertTrue((out[60:90, 45:75, 3] == 255).all())
        self.assertEqual(out[150, 60].tolist(), [*SKIN, 255])

    def test_a_green_shirt_stays_and_keeps_its_green(self):
        image, alpha = picture(GREEN)
        out = cut_out.without_grass(image, image, alpha)
        self.assertEqual(out[80, 60].tolist(), [*GREEN, 255])
        self.assertTrue((out[118:126, 42:50, 3] == 0).all())

    def test_a_yellow_green_shirt_stays(self):
        image, alpha = picture((50, 150, 30))
        out = cut_out.without_grass(image, image, alpha)
        self.assertEqual([out[row, 60].tolist() for row in (50, 80)], [[50, 150, 30, 255]] * 2)
        self.assertTrue((out[118:126, 42:50, 3] == 0).all())

    def test_green_socks_stay(self):
        image, alpha = picture(legs=(42, 77, 35))
        out = cut_out.without_grass(image, image, alpha)
        self.assertEqual(out[150, 60].tolist(), [42, 77, 35, 255])
        self.assertTrue((out[118:126, 42:50, 3] == 0).all())

    def test_green_light_on_white_cloth_is_taken_out(self):
        image, alpha = picture(shorts=(180, 210, 180))
        self.assertEqual(cut_out.without_grass(image, image, alpha)[110, 60].tolist(), [180, 183, 180, 255])

    def test_an_empty_picture_is_an_error(self):
        image, alpha = picture()
        with self.assertRaisesRegex(ValueError, "nobody"):
            cut_out.without_grass(image, image, alpha * 0)


class PicturesTest(unittest.TestCase):
    def test_a_replaced_picture_deletes_what_was_made_from_the_old_one(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            for view in cut_out.VIEWS:
                (folder / f"{view}.png").write_bytes(b"one")
            current = cut_out.checksums(folder)
            self.assertTrue(cut_out.forget_old_pictures(folder, current))
            for name in (*cut_out.MADE_FROM_PICTURES, "body.npz"):
                (folder / name).touch()
            (folder / "pictures.json").write_text(json.dumps(current))
            self.assertFalse(cut_out.forget_old_pictures(folder, current))
            (folder / "back.png").write_bytes(b"two")
            self.assertTrue(cut_out.forget_old_pictures(folder, cut_out.checksums(folder)))
            self.assertEqual(sorted(p.name for p in folder.iterdir()), ["back.png", "body.npz", "front.png", "pictures.json"])

    def test_another_shape_deletes_movement_figure_and_ball(self):
        with tempfile.TemporaryDirectory() as folder:
            player = Path(folder) / "a"
            player.mkdir()
            for path in (*(player / name for name in cut_out.MADE_FROM_SHAPE), player / "learned.npz", player.parent / "ball.npy"):
                path.touch()
            cut_out.forget_old_shape(player)
            self.assertEqual([p.name for p in player.parent.rglob("*") if p.is_file()], ["learned.npz"])

    def test_the_box_of_the_person_has_a_margin(self):
        self.assertEqual(photo_pose.person_box(picture()[1] * 255), [20, -10, 99, 209])


if __name__ == "__main__":
    unittest.main()
