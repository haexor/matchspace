"""Events, quality and the held-ball runs are computed from the paths after the gaps are closed (scene_output.finish_scene)."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import scene_fill
import scene_output
import scene_quality

FRAMES, SCALE, MISSING = 100, 0.01, -32768


def write_scene(folder: Path) -> dict:
    """Two players standing still and a ball next to the first one that is missing in frames 40 to 59."""
    meta = {"fps": 25, "frames": FRAMES, "tracks": {"file": "tracks.bin", "scale": SCALE, "missing": MISSING},
            "entities": [{"id": "own-2", "kind": "player", "team": "own"}, {"id": "opponent-9", "kind": "player", "team": "opponent"},
                         {"id": "ball", "kind": "ball"}]}
    raw = np.zeros((FRAMES, 3, 3), "<i2")
    raw[:, 0, :2] = [1000, -2700]
    raw[:, 1, :2] = [4000, 0]
    raw[:, 2, :2] = [1050, -2750]
    raw[40:60, 2] = MISSING
    raw.tofile(folder / "tracks.bin")
    (folder / "meta.json").write_text(json.dumps(meta))
    return meta


class FinishSceneTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        write_scene(self.folder)
        det = str(self.folder / "x.det.json")
        Path(f"{det}.outlook.json").write_text(json.dumps({
            "events": [{"kind": "throw-in", "time": 50 / 25, "pos": [10.5, -27.5], "height": 1.7}], "contacts": [], "flights": [], "note": "n"}))
        self.run = SimpleNamespace(det_path=det, cam=None)
        self.xy = np.zeros((FRAMES, 3, 2))             # as computed, before rounding to centimetres
        self.xy[:, 0] = [10.004, -27.0]
        self.xy[:, 1] = [40.0, 0.0]
        self.xy[:, 2] = [10.5, -27.5]
        self.xy[40:60, 2] = np.nan
        self.game = SimpleNamespace(out_dir=self.folder, ball=2, total=FRAMES, xy=self.xy, tscale=SCALE)

    def tearDown(self):
        self.tmp.cleanup()

    def finish(self, carried=(), merged=()):
        quality = mock.Mock(return_value={"ok": True})
        with mock.patch.object(scene_quality, "quality", quality), mock.patch.object(scene_output, "report"):
            scene_output.finish_scene(self.run, self.game, None, list(carried), list(merged))
        return json.loads((self.folder / "meta.json").read_text()), quality

    def test_an_event_in_a_filled_stretch_finds_its_player(self):
        scene_fill.fill_scene(self.folder, backup=False)
        meta, _ = self.finish()
        self.assertEqual(meta["events"][0]["player"], "own-2")
        self.assertEqual(meta["filled"]["ball"], [[40, 59]])          # the closing note stays in the file

    def test_closing_a_closed_scene_again_keeps_the_record_of_the_filled_stretches(self):
        for _ in range(2):
            scene_fill.fill_scene(self.folder, backup=False)
        self.assertEqual(json.loads((self.folder / "meta.json").read_text())["filled"], {"ball": [[40, 59]]})

    def test_the_scene_is_a_real_case_before_closing_the_event_has_no_player(self):
        meta, _ = self.finish()         # the order of the old pipeline: events from the paths with the gap
        self.assertIsNone(meta["events"][0]["player"])

    def test_quality_sees_the_filled_ball(self):
        scene_fill.fill_scene(self.folder, backup=False)
        _, quality = self.finish()
        xy = quality.call_args.args[1]
        self.assertFalse(np.isnan(xy[:, 2]).any())

    def test_unchanged_frames_keep_the_unrounded_values(self):
        scene_fill.fill_scene(self.folder, backup=False)
        _, quality = self.finish()
        xy = quality.call_args.args[1]
        self.assertEqual(xy[0, 0, 0], 10.004)             # not the stored 10.00
        self.assertEqual(xy[0, 2, 0], 10.5)

    def test_the_closing_keys_stay_last_in_meta(self):
        scene_fill.fill_scene(self.folder, backup=False)
        meta, _ = self.finish()
        keys = list(meta)
        self.assertEqual(keys[-2:], ["filled", "filledNote"])
        self.assertLess(keys.index("quality"), keys.index("filled"))

    def test_held_ball_runs_follow_a_joined_track(self):
        meta, _ = self.finish(carried=[{"fromFrame": 5, "toFrame": 20, "player": "own-9"}], merged=[("own-2", "own-9", 30)])
        self.assertEqual(meta["ballHeld"], [{"fromFrame": 5, "toFrame": 20, "player": "own-2"}])

    def test_a_held_ball_run_of_a_removed_track_is_dropped_and_suppresses_no_contact(self):
        raw = np.fromfile(self.folder / "tracks.bin", "<i2").reshape(FRAMES, 3, 3)
        raw[:, 1] = MISSING                              # gap closing removed the opponent as noise
        raw.tofile(self.folder / "tracks.bin")
        self.xy[:, 1] = np.nan
        runs = [{"fromFrame": 5, "toFrame": 20, "player": "opponent-9"}, {"fromFrame": 30, "toFrame": 35, "player": "own-2"}]
        meta, _ = self.finish(carried=runs)
        self.assertEqual(meta["ballHeld"], [runs[1]])


if __name__ == "__main__":
    unittest.main()
