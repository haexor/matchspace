import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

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
    def player(self, output, name, pictures=b"one", made=()):
        """Folder of a player with the files `made` from `pictures`; each file holds the name of the player."""
        folder = output / name
        folder.mkdir(parents=True)
        for file in made:
            (folder / file).write_text(name)
        if made:
            (folder / "pictures.json").write_text(json.dumps({view: hashlib.sha256(pictures).hexdigest() for view in cut_out.VIEWS}))
        return folder

    def run_step(self, output, pictures=b"one"):
        """The step for the player new/a, whose pictures hold `pictures`. Returns the players that were really cut out."""
        photos = output / "photos/a"
        photos.mkdir(parents=True, exist_ok=True)
        for view in cut_out.VIEWS:
            (photos / f"{view}.png").write_bytes(pictures)
        scene, done = SimpleNamespace(photos=photos.parent, player_dir=lambda player: output / "new" / player), []

        def cut(photos, folder, session):
            done.append(folder.name)
            for view in cut_out.VIEWS:
                (folder / f"cut_{view}.png").write_text("cut")
        with mock.patch.object(cut_out.scene_file, "load", return_value=scene), mock.patch.object(cut_out.scene_file, "OUTPUT", output), \
                mock.patch.object(cut_out, "cut", cut), mock.patch.dict(sys.modules, rembg=mock.Mock()), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cut_out.main(["scene.json", "--players", "a"]), 0)
        return done

    def test_a_replaced_picture_deletes_what_was_made_from_the_old_one(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            player = self.player(output, "new/a", b"one", (*cut_out.MADE_FROM_PICTURES, "body.npz"))
            self.assertEqual(self.run_step(output, b"one"), [])
            self.assertEqual(self.run_step(output, b"two"), ["a"])
            self.assertEqual(sorted(p.name for p in player.iterdir()), ["body.npz", "cut_back.png", "cut_front.png", "pictures.json"])

    def test_a_missing_cut_is_made_again_even_when_another_scene_has_one(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            self.player(output, "old/b", made=cut_out.MADE_FROM_PICTURES)
            self.player(output, "new/a", made=("figure.npz",))
            self.assertEqual(self.run_step(output), ["a"])

    def test_the_same_pictures_bring_the_figure_of_another_scene(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            self.player(output, "early/b", made=("cut_front.png", "cut_back.png"))
            old = self.player(output, "old/b", made=(*cut_out.MADE_FROM_PICTURES, *cut_out.PREVIEWS, "motion.npz"))
            self.player(output, "other/a", b"two", cut_out.MADE_FROM_PICTURES)
            player = self.player(output, "new/a")
            (player / "motion.npz").write_text("made with another shape")
            self.assertEqual(self.run_step(output), [])
            self.assertEqual(sorted(p.name for p in player.iterdir()), sorted((*cut_out.MADE_FROM_PICTURES, *cut_out.PREVIEWS, "pictures.json")))
            self.assertTrue(player.joinpath("figure.npz").samefile(old / "figure.npz"))
            self.assertFalse(player.joinpath("turn.png").samefile(old / "turn.png"))

    def test_a_finished_figure_is_preferred_to_one_that_still_has_its_network(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            self.player(output, "a/b", made=[name for name in cut_out.MADE_FROM_PICTURES if name != "figure.npz"])
            self.player(output, "old/b", made=[name for name in cut_out.MADE_FROM_PICTURES if name != "network.pt"])
            self.assertEqual(self.run_step(output), [])
            self.assertEqual((output / "new/a/figure.npz").read_text(), "old/b")

    def test_a_disk_without_hard_links_gets_copies(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            self.player(output, "old/b", made=cut_out.MADE_FROM_PICTURES)
            with mock.patch.object(cut_out.os, "link", side_effect=OSError):
                self.assertEqual(self.run_step(output), [])
            self.assertEqual((output / "new/a/figure.npz").read_text(), "old/b")

    def test_a_stopped_exchange_leaves_no_note_of_the_old_pictures(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            self.player(output, "old/b", b"two", cut_out.MADE_FROM_PICTURES)
            player = self.player(output, "new/a", b"one", cut_out.MADE_FROM_PICTURES)
            with mock.patch.object(cut_out, "take_over", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                self.run_step(output, b"two")
            self.assertFalse((player / "pictures.json").exists())

    def test_without_a_shape_the_movement_stays(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            self.player(output, "old/b", made=("cut_front.png", "cut_back.png"))
            player = self.player(output, "new/a")
            (player / "motion.npz").touch()
            self.assertEqual(self.run_step(output), [])
            self.assertTrue((player / "motion.npz").exists())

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
