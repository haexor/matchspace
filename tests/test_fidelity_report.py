import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import fidelity_report as fr
import fidelity_video as fv


class MomentsTest(unittest.TestCase):
    def test_default_moments_are_ten_evenly_spread(self):
        self.assertEqual(fv.default_moments(250), [12, 38, 62, 88, 112, 138, 162, 188, 212, 238])

    def test_check_moments_sorts_dedups_and_refuses_frames_outside(self):
        self.assertEqual(fv.check_moments([62, 12, 62], 250, 300), [12, 62])
        with self.assertRaises(ValueError):
            fv.check_moments([250], 250, 300)
        with self.assertRaises(ValueError):
            fv.check_moments([249], 250, 299)    # its twin (frame 299) is not in a 299-frame clip

    def test_video_frame_and_twin(self):
        self.assertEqual(fv.video_frames(0), (0, 1))
        used, twin = fv.video_frames(62)             # 62 · 29.97 / 25 = 74.33
        self.assertEqual((used, twin), (74, 75))
        used, twin = fv.video_frames(63)             # 75.52
        self.assertEqual((used, twin), (76, 75))
        for f in range(250):
            u, t = fv.video_frames(f)
            self.assertEqual(abs(u - t), 1)

    def test_choose_moments_stores_the_default_and_adds_every(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            (folder / "fidelity").mkdir()
            self.assertEqual(fr.choose_moments(folder, 250, 300), fv.default_moments(250))
            self.assertTrue((folder / "fidelity" / "moments.json").exists())
            self.assertEqual(fr.choose_moments(folder, 250, 300, given=["5"], every=100), [0, 5, 100, 200])


class InputsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "cam.json").write_text("{}")
        (self.root / "clip.mp4").write_bytes(b"x")
        (self.root / "det.json.players_own.npz").write_bytes(b"x")
        self.folder = self.root / "web" / "data" / "s"
        self.folder.mkdir(parents=True)
        self.patch = mock.patch.object(fr, "ROOT", self.root)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_first_run_needs_all_inputs_and_stores_them_relative(self):
        with self.assertRaises(fr.InputError):
            fr.resolve_inputs(self.folder, camera=str(self.root / "cam.json"))
        inputs = fr.resolve_inputs(self.folder, str(self.root / "cam.json"), str(self.root / "clip.mp4"), str(self.root / "det.json"))
        self.assertEqual(inputs["camera"], "cam.json")
        stored = json.loads((self.folder / "fidelity" / "inputs.json").read_text())
        self.assertEqual(stored["detections"], "det.json")
        self.assertEqual(fr.resolve_inputs(self.folder), inputs)                   # later runs read them

    def test_missing_file_is_an_input_error(self):
        with self.assertRaises(fr.InputError):
            fr.resolve_inputs(self.folder, str(self.root / "nope.json"), str(self.root / "clip.mp4"), str(self.root / "det.json"))


class WriteTest(unittest.TestCase):
    def report(self, stamp):
        return {"summary": {}, "run": {"started": stamp}}

    def test_history_baseline_and_trial(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            (folder / "fidelity").mkdir()
            fr.write_report(folder, self.report("2026-12-01T10:00:00Z"), trial=False, set_baseline=True, force=False)
            self.assertTrue((folder / "fidelity" / "baseline.json").exists())
            ref, file = fr.reference_report(folder, "previous")
            self.assertEqual(file, "history/2026-12-01T10-00-00Z.json")
            fr.write_report(folder, self.report("2026-12-01T11:00:00Z"), trial=False, set_baseline=False, force=False)
            self.assertTrue((folder / "fidelity" / "history" / "2026-12-01T10-00-00Z.json").exists())
            self.assertEqual(json.loads((folder / "fidelity" / "report.json").read_text())["run"]["started"], "2026-12-01T11:00:00Z")
            self.assertEqual(json.loads((folder / "fidelity" / "baseline.json").read_text())["run"]["started"], "2026-12-01T10:00:00Z")
            fr.write_report(folder, self.report("trial"), trial=True, set_baseline=False, force=False)
            self.assertTrue((folder / "fidelity" / "trial" / "report.json").exists())
            self.assertEqual(json.loads((folder / "fidelity" / "report.json").read_text())["run"]["started"], "2026-12-01T11:00:00Z")
            self.assertEqual(fr.reference_report(folder, "baseline")[1], "baseline.json")

    def test_no_reference_on_the_first_run(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(fr.reference_report(Path(d), "previous"), (None, None))


class ExitTest(unittest.TestCase):
    def test_input_errors_exit_1(self):
        with mock.patch.object(fr, "run", side_effect=fr.InputError("missing inputs")):
            self.assertEqual(fr.main(["s"]), 1)

    def test_the_scene_comes_from_the_given_web_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(fr.InputError, tmp):
                fr.run(SimpleNamespace(scene="s", web=tmp))

    def test_baseline_is_not_replaced_without_force(self):
        args = SimpleNamespace(scene="s", camera=None, video=None, detections=None, moments=None, every=None, set_baseline=True, force=False, web=None)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(fr, "ROOT", Path(d)), \
                mock.patch.object(fr, "resolve_inputs", return_value={"camera": "c", "video": "v", "detections": "d"}), \
                mock.patch.object(fr.scene_reference, "load_scene", return_value=({"frames": 250}, np.zeros((250, 1, 3)))), \
                mock.patch.object(fr.veo_camera, "load", return_value={}), \
                mock.patch.object(fr.video_io, "open_video", return_value=SimpleNamespace(get=lambda k: 300)):
            folder = Path(d) / "web" / "data" / "s" / "fidelity"
            folder.mkdir(parents=True)
            (folder.parent / "meta.json").write_text("{}")
            (folder / "baseline.json").write_text("{}")
            with self.assertRaises(fr.InputError):
                fr.run(args)


if __name__ == "__main__":
    unittest.main()
