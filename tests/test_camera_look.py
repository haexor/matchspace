"""tools/camera_look.py: the measures on synthetic pictures and the choice of the look (022 US4, SC-004)."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import camera_look as cl  # noqa: E402


def lines(size=(200, 300), every=25, width=2, low=0.35, high=0.75):
    """Turf with sharp bright lines across and down."""
    img = np.full(size, low, np.float32)
    for x in range(10, size[1], every):
        img[:, x:x + width] = high
    for y in range(12, size[0], every):
        img[y:y + width, :] = high
    return img


FULL = np.ones((200, 300), bool)


class Measures(unittest.TestCase):
    def test_sharpness_falls_with_blur_and_ignores_contrast(self):
        sharp = lines()
        values = [cl.sharpness(cv2.GaussianBlur(sharp, (0, 0), s) if s else sharp, FULL) for s in (0, 0.8, 1.5)]
        self.assertTrue(values[0] > values[1] > values[2])
        dim = lines(low=0.45, high=0.6)
        self.assertAlmostEqual(cl.sharpness(dim, FULL), values[0], delta=0.02 * values[0])

    def test_noise_recovers_known_grain_within_10_percent(self):
        base = np.full((300, 300), 0.4, np.float32)
        for sd in (0.01, 0.03):
            noisy = cl.apply_look(base, noise_sd=sd, seed=3)
            measured = cl.noise(noisy, np.ones_like(base, bool))
            # the median residual of uniform noise is a fixed share of its sd: calibrate on one and check the other
            if sd == 0.01:
                share = measured / sd
            else:
                self.assertAlmostEqual(measured / share, sd, delta=0.1 * sd)

    def test_flat_mask_leaves_out_the_lines(self):
        img = lines()
        flat = cl.flat_mask(img, FULL)
        self.assertLess(img[flat].mean(), img.mean())

    def test_falloff_recovers_the_corner_darkening(self):
        render = np.full((120, 200), 0.5, np.float32)
        video = cl.apply_look(render, vignette=0.2) * 0.9
        self.assertAlmostEqual(cl.falloff(video, render, np.ones(render.shape, bool)), 0.2, delta=0.01)
        self.assertEqual(cl.falloff(render * (1 + 0.1 * cl.radius2(render.shape)), render, np.ones(render.shape, bool)), 0.0)


class Choice(unittest.TestCase):
    def test_picks_softness_and_grain_within_25_percent(self):
        render = lines()
        video = cl.apply_look(render, softness_px=1.0, noise_sd=0.02, seed=7)
        chosen = cl.choose([(video, render, FULL)])
        self.assertTrue(cl.within(chosen["sharpness"]["withLook"], chosen["sharpness"]["video"]))
        self.assertTrue(cl.within(chosen["noiseMeasure"]["withLook"], chosen["noiseMeasure"]["video"]))
        self.assertAlmostEqual(chosen["softnessPx"], 1.0, delta=0.25)

    def test_no_softness_when_the_render_is_already_softer(self):
        render = cv2.GaussianBlur(lines(), (0, 0), 1.5)
        chosen = cl.choose([(lines(), render, FULL)])
        self.assertEqual(chosen["softnessPx"], 0.0)

    def test_block_in_viewer_units_and_ranges(self):
        chosen = {"softnessPx": 1.0, "noise": 0.02, "vignette": 0.1,
                  "sharpness": {"video": 1.2, "render": 1.5, "withLook": 1.21}, "noiseMeasure": {"video": 0.01, "render": 0.002, "withLook": 0.0101}}
        block = cl.camera_look_block(chosen, [5, 15])
        self.assertAlmostEqual(block["softness"], 1080 / 1024, places=3)
        self.assertEqual(block["source"], "video")
        self.assertEqual(block["measured"]["frames"], [5, 15])
        self.assertLessEqual(cl.camera_look_block({**chosen, "softnessPx": 9}, [])["softness"], 2.0)


class Main(unittest.TestCase):
    def _run(self, pairs, argv):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "web" / "data" / "s"
            folder.mkdir(parents=True)
            (folder / "meta.json").write_text(json.dumps({"frames": 10}))
            with mock.patch.object(cl, "ROOT", Path(tmp)), \
                 mock.patch("scene_reference.load_scene", return_value=({"frames": 10}, None)), \
                 mock.patch("fidelity_report.resolve_inputs", return_value={"camera": "cam.json"}), \
                 mock.patch("veo_camera.load", return_value={}), \
                 mock.patch.object(cl, "collect", return_value=([5], pairs)):
                code = cl.main(["s", *argv])
            meta = json.loads((folder / "meta.json").read_text())
            backup = (folder / "meta.before-camera-look.json").exists()
            pairs_file = Path(tmp) / "data" / "work" / "look" / "s" / "camera-look-pairs.npz"
            saved_pairs = pairs_file.exists()
        return code, meta, backup, saved_pairs

    def test_too_few_pixels_writes_the_defaults_and_exits_2(self):
        tiny = np.zeros((10, 10), bool)
        tiny[0, 0] = True
        code, meta, backup, _ = self._run([(lines((10, 10)), lines((10, 10)), tiny)], [])
        self.assertEqual(code, 2)
        self.assertEqual(meta["cameraLook"]["source"], "default")
        self.assertTrue(backup)

    def test_dry_run_writes_nothing(self):
        code, meta, backup, saved_pairs = self._run([(lines(), lines(), FULL)], ["--dry-run"])
        self.assertEqual(code, 0)
        self.assertNotIn("cameraLook", meta)
        self.assertFalse(backup)
        self.assertFalse(saved_pairs)


if __name__ == "__main__":
    unittest.main()
