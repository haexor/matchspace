import tempfile
import unittest
from pathlib import Path

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import face_atlas as fa


def face_points(centre, radius):
    """468 synthetic face points: the face oval on a circle (starting at the top, clockwise), the brows above the middle, the rest inside."""
    rng = np.random.default_rng(1)
    pts = np.zeros((468, 2), np.float32)
    inner = rng.uniform(-0.6, 0.6, (468, 2)) * radius
    pts[:] = centre + inner
    for k, i in enumerate(fa.FACE_OVAL):
        a = -np.pi / 2 + 2 * np.pi * k / len(fa.FACE_OVAL)
        pts[i] = centre + radius * np.array([np.cos(a), np.sin(a)])
    for i, dx in zip(fa.BROWS, (-0.3, 0.3)):
        pts[i] = centre + radius * np.array([dx, -0.35])
    return pts


class WarpTest(unittest.TestCase):
    def setUp(self):
        self.src_pts = face_points(np.array([100.0, 100.0]), 60)
        self.dst_pts = self.src_pts * 2 + np.array([50.0, 30.0], np.float32)       # the texture holds the face twice as large, shifted
        y, x = np.mgrid[0:220, 0:220]
        self.image = np.dstack([x, y, np.full_like(x, 77)]).astype(np.uint8)       # each pixel knows where it is

    def test_points_land_on_their_targets(self):
        rgba, (x0, y0, x1, y1) = fa.warp_face(self.image, self.src_pts, self.dst_pts, (512, 512))
        for i in (4, 100, 300):                                   # inner points: the texture pixel there shows the source pixel of the point
            u, v = np.round(self.dst_pts[i]).astype(int)
            px = rgba[v - y0, u - x0]
            self.assertLessEqual(abs(int(px[0]) - self.src_pts[i][0]), 1.5)
            self.assertLessEqual(abs(int(px[1]) - self.src_pts[i][1]), 1.5)

    def test_colours_unchanged_and_mask_inside(self):
        rgba, (x0, y0, _, _) = fa.warp_face(self.image, self.src_pts, self.dst_pts, (512, 512))
        centre = np.round(np.array([100.0, 115.0]) * 2 + [50, 30]).astype(int)    # below the brows: full face
        self.assertEqual(rgba[centre[1] - y0, centre[0] - x0, 2], 77)
        self.assertEqual(rgba[centre[1] - y0, centre[0] - x0, 3], 255)
        self.assertEqual(rgba[0, 0, 3], 0)                        # corner of the rectangle: outside the oval
        top = np.round(self.dst_pts[fa.TOP] + [0, 6]).astype(int)                # just below the top of the forehead: faded out
        self.assertEqual(rgba[top[1] - y0, top[0] - x0, 3], 0)

    def test_points_on_the_eyeball_are_left_out(self):
        dst = self.dst_pts.copy()
        dst[[5, 6, 7]] = np.nan
        rgba, _ = fa.warp_face(self.image, self.src_pts, dst, (512, 512))
        self.assertGreater(rgba[..., 3].mean(), 50)


class SkinTest(unittest.TestCase):
    def test_median_of_the_cheeks(self):
        image = np.zeros((200, 200, 3), np.uint8)
        image[:] = (10, 20, 30)                                   # BGR
        pts = face_points(np.array([100.0, 100.0]), 60)
        for i in fa.CHEEKS:
            x, y = np.round(pts[i]).astype(int)
            image[y - 6:y + 6, x - 6:x + 6] = (90, 120, 200)
        self.assertEqual(fa.skin_colour(image, pts), [200, 120, 90])


class RasteriseTest(unittest.TestCase):
    def test_texture_coordinates_per_pixel(self):
        pos = np.array([[-1, -1, 0], [1, -1, 0], [-1, 1, 0]], np.float32)
        nrm = np.tile([0, 0, 1], (3, 1)).astype(np.float32)
        uv = np.array([[0, 1], [1, 1], [0, 0]], np.float32)
        tex = np.full((4, 4, 3), 200, np.uint8)
        _, uvs = fa.rasterise([(pos, nrm, uv, np.array([[0, 1, 2]]), tex, True)], (-1, -1, 1, 1), 10)
        self.assertTrue(np.isnan(uvs[0, 9]).all())                # the corner outside the triangle
        np.testing.assert_allclose(uvs[9, 0], [0.05, 0.95], atol=0.06)    # bottom left pixel: near the corner with uv (0, 1)


class ViewTest(unittest.TestCase):
    def test_front_view_names(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "own-5").mkdir()
            self.assertIsNone(fa.view_file(d, "own-5"))
            (Path(d) / "own-5" / "vorn.png").write_bytes(b"")
            self.assertEqual(fa.view_file(d, "own-5").name, "vorn.png")


class CloseupFaceTest(unittest.TestCase):
    def closeups(self, confirmed=True):
        face = lambda frontal, width, crop: {"box": [0, 0, 1, 1], "frontal": frontal, "widthPx": width, "crop": crop}  # noqa: E731
        return {"items": [{"id": "033-02", "face": face(0.4, 134, "a.png")}, {"id": "027-03", "face": face(0.95, 150, "b.png")},
                          {"id": "033-06", "face": face(0.6, 149, "c.png")}, {"id": "033-08", "face": None}],
                "links": [{"scene": "broadcast-den-nor-51", "player": "opponent-2", "items": ["033-02", "027-03", "033-08"],
                           "confirmed": confirmed},
                          {"scene": "broadcast-den-nor-51", "player": "opponent-3", "items": ["033-06"], "confirmed": confirmed},
                          {"scene": "broadcast-rma-ala-229", "player": "own-9", "items": ["033-06"], "confirmed": True}]}

    def test_most_frontal_large_face_of_the_confirmed_links_of_the_scene(self):
        self.assertEqual(fa.closeup_faces(self.closeups(), "broadcast-den-nor-51"), {"opponent-2": "b.png", "opponent-3": "c.png"})

    def test_unconfirmed_links_are_not_used(self):
        self.assertEqual(fa.closeup_faces(self.closeups(confirmed=False), "broadcast-den-nor-51"), {})


class FaceImageTest(unittest.TestCase):
    def test_version_follows_the_content(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "faces").mkdir()
            name, first = fa.write_face_image(d, "own-6", b"face one")
            self.assertEqual(name, "faces/own-6.png")
            self.assertEqual((Path(d) / name).read_bytes(), b"face one")
            self.assertRegex(first, r"^[0-9a-f]{12}$")
            self.assertEqual(fa.write_face_image(d, "own-6", b"face one")[1], first)       # unchanged image: same cache entry in the viewer
            _, second = fa.write_face_image(d, "own-6", b"face two")                       # rewritten at the same path
            self.assertNotEqual(second, first)
            self.assertEqual((Path(d) / name).read_bytes(), b"face two")


if __name__ == "__main__":
    unittest.main()
