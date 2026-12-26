import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

from tools.figures import read_bodies


class ReadPlayerTest(unittest.TestCase):
    def read(self, count, distance, missing=None):
        """Readings of a player with `count` pictures, picture n filled with n, by a model that says how bright a picture is. Also the sizes of the batches."""
        sizes = []

        def model(_, pictures, focal):
            sizes.append(len(pictures))
            self.assertEqual(len(focal), len(pictures))
            bright = np.array([picture.mean() for picture in pictures])
            return {"kp3d": bright, "kp2d": focal[:, 0], "cam_t": bright}
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / "view").mkdir()
            for number in range(count):
                if number != missing:
                    cv2.imwrite(str(folder / "view" / f"{number:04d}.jpg"), np.full((16, 16, 3), number, np.uint8))
            np.savez(folder / "view.npz", vK=np.arange(count)[:, None] * np.ones(4), vd=np.full(count, distance))
            with mock.patch.object(read_bodies, "read_pictures", model):
                return read_bodies.read_player(None, folder), sizes

    def test_every_picture_of_a_near_player_is_read_in_order(self):
        rows, sizes = self.read(2 * read_bodies.TOGETHER + 3, read_bodies.NEAR - 1)
        self.assertEqual(sizes, [read_bodies.TOGETHER, read_bodies.TOGETHER, 3])
        np.testing.assert_array_equal(rows["frame"], np.arange(2 * read_bodies.TOGETHER + 3))
        np.testing.assert_allclose(rows["kp3d"], rows["frame"], atol=1)
        np.testing.assert_array_equal(rows["kp2d"], rows["frame"])

    def test_every_second_picture_of_a_distant_player(self):
        rows, _ = self.read(7, read_bodies.NEAR + 1)
        np.testing.assert_array_equal(rows["frame"], [0, 2, 4, 6])
        np.testing.assert_array_equal(rows["kp2d"], [0, 2, 4, 6])

    def test_a_missing_picture_is_an_error(self):
        with self.assertRaisesRegex(OSError, "picture 3 "):
            self.read(5, read_bodies.NEAR - 1, missing=3)


if __name__ == "__main__":
    unittest.main()
