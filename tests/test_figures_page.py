import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
from figures import ball_look, page_scene

GRASS, WHITE, RED = (40, 110, 50), (240, 240, 230), (210, 20, 20)           # RGB
RADIUS = 10


def ball_picture():
    """A ball of 10 pixels at (60, 50) on grass, a quarter of it red. BGR."""
    y, x = np.mgrid[:100, :120]
    disc = np.hypot(y - 50, x - 60) < RADIUS
    image = np.zeros((100, 120, 3), np.uint8) + np.uint8(GRASS)
    image[disc], image[np.hypot(y - 50, x - 60) < RADIUS / 2] = WHITE, RED
    return image[..., ::-1]


class BallTest(unittest.TestCase):
    camera = {"C": np.zeros((12, 3)), "W": np.tile(np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.0]]), (12, 1, 1)), "K": np.tile([1000.0, 1000, 60, 50], (12, 1))}
    ball = np.tile([0, 11.0, -0.11], (12, 1))

    def read(self, players):
        return ball_look.read(((i, ball_picture()) for i in range(12)), self.ball, self.camera, np.tile(np.array(players, float)[:, None], (1, 12, 1)))

    def test_both_colours_are_read(self):
        look = self.read([[9, 9]])
        np.testing.assert_allclose([look["light"], look["second"]], [WHITE, RED], atol=2)
        self.assertTrue(0.2 < look["share"] < 0.4)

    def test_a_ball_at_a_foot_is_not_read(self):
        self.assertIsNone(self.read([[0.5, 11]]))

    def test_a_ball_outside_the_picture_is_not_read(self):
        for u, v in ((60, -30), (-30, 50), (60, 130), (150, 50)):
            self.assertIsNone(ball_look.ball_pixels(ball_picture(), u, v, RADIUS))


    def test_a_ball_without_a_light_pixel_has_no_colours(self):
        self.assertIsNone(ball_look.colours([np.full((50, 3), 30.0)] * ball_look.FEWEST))


class DescriptionTest(unittest.TestCase):
    def test_positions_are_those_of_the_viewer(self):
        self.assertEqual(page_scene.to_viewer(np.array([[1, 2, 3], [np.nan] * 3])), [[1, 3, -2], None])

    def test_a_number_nobody_read_is_not_guessed(self):
        meta = {"teams": {"own": {"name": "Own"}}, "entities": [{"id": "ball", "kind": "ball"}, {"id": "own-7", "kind": "player", "team": "own", "number": 7},
                                                                {"id": "own-1001", "kind": "player", "team": "own", "number": None}]}
        self.assertEqual(page_scene.names(meta), {"own-7": "Own 7", "own-1001": "Own ? (own-1001)"})

    def test_the_camera_file_holds_eight_values_per_frame(self):
        with tempfile.TemporaryDirectory() as folder:
            note = page_scene.recording_camera(BallTest.camera, 100, 25, Path(folder))
            values = np.fromfile(Path(folder) / note["file"], "<f4").reshape(-1, 8)
        self.assertEqual((len(values), note["frames"]), (12, 12))
        self.assertAlmostEqual(values[0, 7], np.degrees(2 * np.arctan(0.05)), places=4)

    def test_the_link_never_replaces_another_scene(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(page_scene, "PAGES", Path(folder) / "data"):
            web = Path(folder) / "web"
            web.mkdir()
            page_scene.link(web, "a")
            page_scene.link(web, "a")
            self.assertEqual((page_scene.PAGES / "a").resolve(), web.resolve())
            (page_scene.PAGES / "b").mkdir()
            with self.assertRaises(FileExistsError):
                page_scene.link(web, "b")

    def test_a_player_without_a_figure_is_named(self):
        with tempfile.TemporaryDirectory() as folder:
            out, scene = Path(folder), Path(folder) / "scene"
            (out / "web").mkdir()
            (out / "web/own-7.json").touch()
            np.savez(out / "tvcam.npz", **BallTest.camera)
            np.save(out / "ball.npy", BallTest.ball)
            pitch = {"length": 90, "width": 55, "texture": {"file": "g"}, "backdrop": {"walls": []}}
            entities = [{"id": f"own-{n}", "kind": "player", "team": "own", "number": n} for n in (7, 8)]
            meta = {"teams": {"own": {"name": "Own"}}, "entities": entities, "pitch": pitch, "fps": 25}
            read = SimpleNamespace(meta=meta, frames=12, players=["own-7", "own-8"], path=lambda _: np.zeros((12, 2)))
            config = SimpleNamespace(out=out, scene=scene, rail={"y": -30, "height": 1, "post": 2, "first": 0})
            with mock.patch.object(page_scene.scene_file, "read_scene", return_value=read), mock.patch.object(page_scene, "ground", return_value={}), \
                    mock.patch.object(page_scene, "around", return_value={"walls": []}):
                result = page_scene.describe(config, ["own-7", "own-8"])
        self.assertEqual(result["missing"], [{"id": "own-8", "name": "Own 8"}])
        self.assertEqual([p["id"] for p in result["players"]], ["own-7"])
        self.assertEqual(result["surroundings"]["rail"]["y"], 30)
        self.assertIsNone(result["ballLook"])
        json.dumps(result)


if __name__ == "__main__":
    unittest.main()
