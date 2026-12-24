"""tools/broadcast_fit.py: camera model and line fit of a panning, zooming broadcast camera on rendered pitches (032 US1)."""
from pathlib import Path
import sys
import unittest

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import broadcast_fit as bf  # noqa: E402
import pitch_lines  # noqa: E402
import pitch_model  # noqa: E402

SIZE = (640, 360)
FULL = 640
CAMERA = np.array([2.0, -70.0, 22.0])


def render(position, q, size=SIZE):
    """Green turf with the pitch lines drawn from view q (a stand of dark grey above the far touchline is left plain)."""
    img = np.zeros((size[1], size[0], 3), np.uint8)
    img[:] = (40, 130, 40)
    for name, pts in pitch_model.model_lines(105.0, 68.0, step=0.2).items():
        if name.startswith("bar"):
            continue
        pix, depth = bf.project(pts, position, q, size)
        ok = depth > 0.5
        for a, b in zip(pix[:-1][ok[:-1] & ok[1:]], pix[1:][ok[:-1] & ok[1:]]):
            if np.all(np.abs(a) < 5000) and np.all(np.abs(b) < 5000):
                cv2.line(img, tuple(np.round(a).astype(int)), tuple(np.round(b).astype(int)), (235, 235, 235), 2)
    return img


def evidence(img, width):
    return pitch_lines.Evidence(pitch_lines.line_mask(img), width)


class Model(unittest.TestCase):
    def test_look_puts_the_target_in_the_centre(self):
        q = bf.look(CAMERA, (20.0, 5.0, 0.0), 1500.0)
        pix, depth = bf.project([[20.0, 5.0, 0.0]], CAMERA, q, (1280, 720))
        np.testing.assert_allclose(pix, [[640.0, 360.0]], atol=1e-6)
        self.assertGreater(depth[0], 0)

    def test_rotation_is_orthonormal_with_roll(self):
        r = bf.rotation([0.3, 0.4, 0.05, 7.0])
        np.testing.assert_allclose(r @ r.T, np.eye(3), atol=1e-12)
        self.assertAlmostEqual(np.linalg.det(r), 1.0, places=12)

    def test_plus_x_is_to_the_right(self):
        q = bf.look(CAMERA, (0.0, 0.0, 0.0), 1500.0)
        pix, _ = bf.project([[-10.0, 0.0, 0.0], [10.0, 0.0, 0.0]], CAMERA, q, (1280, 720))
        self.assertLess(pix[0, 0], pix[1, 0])


class Fit(unittest.TestCase):
    def test_one_frame_is_found_from_the_grid(self):
        truth = bf.look(CAMERA, (28.0, 4.0, 0.0), 700.0)
        img = render(CAMERA, truth)
        points_coarse = pitch_lines.model_points(105.0, 68.0, 1.0)
        points = pitch_lines.model_points(105.0, 68.0, 0.5)
        levels = [evidence(img, 320), evidence(img, 640)]
        best = None
        for s, c, q in bf.grid_start(levels[0], points_coarse, FULL, keep=6):
            q2, c2 = bf.refine_one(levels, points, c, q, FULL, free_position=True)
            s2 = bf.score(levels[-1], points, c2, q2, FULL)
            if best is None or s2 < best[0]:
                best = (s2, c2, q2)
        s, c, q = best
        self.assertLess(s, 2.0)
        # the view of the pitch must agree: the penalty spot and a box corner land on the same pixels
        check = np.array([[41.5, 0.0, 0.0], [36.0, 20.16, 0.0]])
        np.testing.assert_allclose(bf.project(check, c, q, SIZE)[0], bf.project(check, CAMERA, truth, SIZE)[0], atol=3.0)

    def test_a_pan_and_zoom_is_followed_with_one_position(self):
        targets = [(10.0 + 2.0 * k, 3.0, 0.0) for k in range(8)]
        focals = [650.0 * (1.0 + 0.02 * k) for k in range(8)]
        truth = [bf.look(CAMERA, t, f) for t, f in zip(targets, focals)]
        points = pitch_lines.model_points(105.0, 68.0, 0.5)
        levels = [evidence(render(CAMERA, q), 640) for q in truth]
        start_c = CAMERA + [3.0, -4.0, 2.0]
        views = [bf.refine_one([lv], points, start_c, q + [0.01, -0.01, 0.0, 0.03], FULL)[0] for lv, q in zip(levels, truth)]
        c, found = bf.shot_position(levels, points, start_c, views, FULL)
        self.assertEqual(found.shape, (8, 3))
        self.assertLess(np.linalg.norm(c - CAMERA), 2.0)
        qs = [bf.refine_one([lv], points, c, q, FULL)[0] for lv, q in zip(levels, views)]
        check = np.array([[36.0, 20.16, 0.0], [52.5, -9.16, 0.0]])
        for lv, q_fit, q_true in zip(levels, qs, truth):
            self.assertLess(bf.score(lv, points, c, q_fit, FULL), 2.2)
            np.testing.assert_allclose(bf.project(check, c, q_fit, SIZE)[0], bf.project(check, CAMERA, q_true, SIZE)[0], atol=2.5)

    def test_neighbour_prior_is_the_midpoint(self):
        views = [np.array([0.0, 0.1, 0.0, 7.0]), np.array([0.5, 0.1, 0.0, 7.2]), np.array([0.2, 0.3, 0.0, 7.4])]
        np.testing.assert_allclose(bf.neighbour_prior(views, 1), [0.1, 0.2, 0.0, 7.2])
        np.testing.assert_allclose(bf.neighbour_prior(views, 0), views[0])

    def test_prior_holds_a_frame_without_lines_in_place(self):
        img = np.zeros((360, 640, 3), np.uint8)
        img[:] = (40, 130, 40)
        img[200:203, 300:303] = 235   # a single speck: almost no line evidence
        lv = evidence(img, 640)
        prior = bf.look(CAMERA, (5.0, 0.0, 0.0), 700.0)
        q, _ = bf.refine_one([lv], pitch_lines.model_points(105.0, 68.0, 0.5), CAMERA, prior + [0.02, 0.0, 0.0, 0.0], FULL, prior=prior, prior_weight=2000.0)
        self.assertLess(np.abs(q - prior).max(), 0.01)

if __name__ == "__main__":
    unittest.main()
