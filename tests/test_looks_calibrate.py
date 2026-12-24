"""Colour calibration of skin, hair and boots against the video (tools/looks_calibrate.py, 019 T036)."""
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import fidelity_measure as fm  # noqa: E402
import looks_calibrate as lc  # noqa: E402


def meta():
    return {"looks": {"skin": {"a": [200, 150, 120]}, "hair": {"a": {"style": "short", "colour": [40, 30, 20]}},
                      "kit": {"teams": {"own": {"file": "kit/own.png"}}, "players": {"a": {"baseLayer": "#222222", "boots": "#404040"}}},
                      "face": {"a": {"file": "faces/a.png"}}}}


class Frames(unittest.TestCase):
    def test_report_moments_and_their_neighbours_are_never_used(self):
        moments = [12, 38, 62, 88, 112, 138, 162, 188, 212, 238]
        frames = lc.calibration_frames(250, moments, 10)
        self.assertEqual(len(frames), 10)
        self.assertTrue(all(abs(f - m) >= lc.GAP for f in frames for m in moments))


class Steps(unittest.TestCase):
    def test_tint_multiplied_by_the_median_ratio_in_linear_rgb(self):
        render, video = lc.srgb_to_linear([100, 100, 100]), lc.srgb_to_linear([120, 100, 80])
        s = lc.step([(render, video)] * lc.MIN_FRAMES)
        m = meta()
        lc.apply_steps(m, {("a", "boots"): s})
        np.testing.assert_allclose(lc.hex_to_rgb(m["looks"]["kit"]["players"]["a"]["boots"]),
                                   lc.linear_to_srgb(lc.srgb_to_linear([64, 64, 64]) * s), atol=0.6)

    def test_few_frames_keep_the_value(self):
        self.assertIsNone(lc.step([(np.ones(3), np.ones(3))] * (lc.MIN_FRAMES - 1)))
        m = meta()
        self.assertEqual(lc.apply_steps(m, {("a", "skin"): None}), [])
        self.assertEqual(m["looks"]["skin"]["a"], [200, 150, 120])

    def test_step_is_limited(self):
        s = lc.step([(np.full(3, 0.01), np.full(3, 0.5))] * lc.MIN_FRAMES)
        np.testing.assert_allclose(s, lc.MAX_STEP)

    def test_kit_sheets_ai_faces_and_base_layer_untouched(self):
        m = meta()
        lc.apply_steps(m, {("a", "skin"): np.full(3, 1.2), ("a", "hair"): np.full(3, 0.8), ("a", "boots"): np.full(3, 1.1)})
        self.assertEqual(m["looks"]["kit"]["teams"], {"own": {"file": "kit/own.png"}})
        self.assertEqual(m["looks"]["face"], {"a": {"file": "faces/a.png"}})
        self.assertEqual(m["looks"]["kit"]["players"]["a"]["baseLayer"], "#222222")
        self.assertEqual(m["looks"]["hair"]["a"]["style"], "short")

    def test_player_without_a_tint_is_skipped(self):
        m = meta()
        self.assertEqual(lc.apply_steps(m, {("b", "skin"): np.full(3, 1.2)}), [])
        self.assertNotIn("b", m["looks"]["skin"])


class Backup(unittest.TestCase):
    def test_keeps_the_state_before_the_first_calibration(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            kept = folder / "meta.json.pre-calibration"
            (folder / "meta.json").write_text("built")
            lc.back_up(folder, {"looks": {}})
            (folder / "meta.json").write_text("calibrated")
            lc.back_up(folder, {"looks": {"calibration": {}}})
            self.assertEqual(kept.read_text(), "built")
            (folder / "meta.json").write_text("built anew")
            lc.back_up(folder, {"looks": {}})
            self.assertEqual(kept.read_text(), "built anew")


class Medians(unittest.TestCase):
    def test_skin_without_the_head(self):
        h, w = 60, 20
        region = np.full((h, w), -1)
        region[0:60, 5:15] = fm.REGIONS.index("skin")
        beauty = np.zeros((h, w, 3), np.uint8)
        beauty[:10] = 255                                 # the face (top sixth): bright, left out
        beauty[10:] = (50, 100, 150)
        got = lc.render_medians(beauty, region, ("skin",))
        np.testing.assert_allclose(got["skin"], lc.srgb_to_linear([150, 100, 50]))     # BGR -> RGB

    def test_round_trip(self):
        np.testing.assert_allclose(lc.linear_to_srgb(lc.srgb_to_linear([0, 10, 128, 255])), [0, 10, 128, 255], atol=1e-9)


if __name__ == "__main__":
    unittest.main()
