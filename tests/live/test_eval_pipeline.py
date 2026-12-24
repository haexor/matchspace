import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

from live.calib import extrinsics
from live.calib import intrinsics as intrinsics_module
from live.calib import report as calibration
from live.eval import __main__ as eval_main
from live.common.frame_source import Frame
from live.eval import flash, pipeline, reference, report
from live.unit import detector, recorder
from tests.live.synthetic import K, NO_DIST

S = 1_000_000_000
FPS = 30
SIZE = (1920, 1080)
EYES = {"A": (0.0, -42.0, 5.0), "B": (0.0, 42.0, 5.0)}
CLOCK_BASE = {"A": 1_000 * S, "B": 1_000 * S + 350_000_000}      # unit B's clock runs 0.35 s ahead
CODE = {"A": 20, "B": 200}
PERSON = [10.0, 5.0, 0.0]
FLASH_FRAME = 30


def write_unit(root, unit, frames=150, with_flash=True):
    """A unit folder: one segment with a flash at frame 30 and a block in the corner that tells the fake detector which unit it is."""
    folder = Path(root) / unit
    folder.mkdir(parents=True)
    writer = cv2.VideoWriter(str(folder / "rec-000000.mkv"), cv2.VideoWriter_fourcc(*"MJPG"), FPS, SIZE)
    if not writer.isOpened():
        raise unittest.SkipTest("this OpenCV build cannot write Matroska files")
    for k in range(frames):
        image = np.full((SIZE[1], SIZE[0], 3), 60, np.uint8)
        image[:100, :100] = CODE[unit]
        if with_flash and k == FLASH_FRAME:
            image[:] = 255
        writer.write(image)
    writer.release()
    (folder / "index.csv").write_text("frame,time_ns\n" + "".join(f"{k},{CLOCK_BASE[unit] + round(k * S / FPS)}\n" for k in range(frames)))
    return folder


def save_calibration(root, unit):
    pose = extrinsics.look_at_pose(EYES[unit], (0.0, 0.0, 0.0))
    path = Path(root) / f"calib-{unit}.json"
    calibration.save(calibration.Calibration(unit, "match", pose, (105.0, 68.0), calibration.CalibrationReport(0, 0, None, None, "ok")), path)
    lens = intrinsics_module.Intrinsics("serial", SIZE, K.tolist(), [0.0] * 5, 0.3)
    return path, intrinsics_module.save(lens, Path(root) / f"intrinsics-{unit}.json")


class FakeDetector:
    """Sees the reference person from whichever unit the frame belongs to; the fake clock moves 50 ms per call."""

    def __init__(self, clock=None, person=PERSON):
        self.clock, self.person = clock, person

    def detect(self, image):
        if self.clock:
            self.clock.now += 0.05
        unit = "A" if abs(int(image[:50, :50].mean()) - CODE["A"]) < abs(int(image[:50, :50].mean()) - CODE["B"]) else "B"
        pose = extrinsics.look_at_pose(EYES[unit], (0.0, 0.0, 0.0))
        pixel, _ = extrinsics.project(pose, K, NO_DIST, np.array(self.person))
        u, v = pixel[0]
        return detector.Result([detector.Person((u - 15, v - 90, 30, 90), 0.9, np.array([[u, v - 45, 0.9]] * 17))], [])


class FakeClock:
    now = 0.0

    def __call__(self):
        return self.now


def reference_file(root, start=2.0, end=2.5):
    path = Path(root) / "reference.json"
    path.write_text(json.dumps({"points": [{"id": "p", "kind": "person", "position": PERSON, "from": start, "to": end}]}))
    return path


class Recordings(unittest.TestCase):
    """Two unit folders written once for all tests of a class."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.folders = [write_unit(cls.root, u) for u in "AB"]
        cls.calibrations, cls.lenses = zip(*[save_calibration(cls.root, u) for u in "AB"])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()


class PipelineTest(Recordings):

    def test_flash_offset_between_units(self):
        units = [pipeline.load_unit(f, c, i) for f, c, i in zip(self.folders, self.calibrations, self.lenses)]
        models, zero, offsets, notes = pipeline.timeline(units)
        self.assertEqual(notes, [])
        self.assertAlmostEqual(offsets["A"], 0.0, delta=1)
        self.assertAlmostEqual(offsets["B"], -350.0, delta=40)            # about one frame of accuracy
        self.assertAlmostEqual((zero - CLOCK_BASE["A"]) / S, FLASH_FRAME / FPS, delta=0.04)

    def test_evaluation_end_to_end(self):
        clock = FakeClock()
        ref = reference.load(reference_file(self.root))
        found = pipeline.evaluate(self.folders, self.calibrations, self.lenses, ref, FakeDetector(clock), "fake-board", "stub", bench_seconds=30, clock=clock)
        self.assertEqual(found.units, ["A", "B"])
        self.assertEqual(found.metrics["fusedRate"]["rate"], 1.0)
        self.assertLess(found.metrics["error3d"]["median"], 0.2)
        self.assertGreater(found.metrics["error3d"]["count"], 2)
        self.assertAlmostEqual(found.bench["fpsMean"], 20.0, delta=1.0)
        self.assertTrue(found.verdict["ok"], found.verdict)
        self.assertTrue(any("needs the" in note for note in found.notes), found.notes)      # candidates the harness cannot run

    def test_the_end_flash_is_found_in_the_file_before_the_last_one(self):
        segments = [("a", 0, 6000), ("b", 6000, 6000), ("c", 12000, 90)]          # the last file holds 3 s, the flash is 5 s before the end
        times = [k * S // FPS for k in range(12090)]
        flashes = {60, 11940}

        def scan(path, part, head_s, tail_s):
            first = times.index(part[0])
            head, tail = part[0] + head_s * S, part[-1] - tail_s * S
            return [(t, 0.5 if first + k in flashes else 0.0) for k, t in enumerate(part) if t < head or t >= tail]
        unit = pipeline.Unit("A", Path("."), times, segments, None, SIZE)
        with mock.patch.object(pipeline.flash, "scan", side_effect=scan) as scanned:
            marks = pipeline.find_unit_marks(unit)
        self.assertEqual([round(m.time_ns / S) for m in marks], [2, 398])
        self.assertEqual([c.args[0] for c in scanned.call_args_list], ["a", "b", "c"])

    def test_no_frames_in_the_reference_interval(self):
        ref = reference.load(reference_file(self.root, 500.0, 501.0))
        with self.assertRaises(pipeline.EvaluationError):
            pipeline.evaluate(self.folders, self.calibrations, self.lenses, ref, FakeDetector(), "b", "m", bench_seconds=1)

    def test_a_unit_without_a_flash_is_reported(self):
        with tempfile.TemporaryDirectory() as other:
            self.check_unit_without_flash(other)

    def check_unit_without_flash(self, other):
        folder = write_unit(Path(other), "B", with_flash=False)
        units = [pipeline.load_unit(self.folders[0], self.calibrations[0], self.lenses[0]), pipeline.load_unit(folder, self.calibrations[1], self.lenses[1])]
        with self.assertRaises(pipeline.EvaluationError):
            pipeline.timeline(units)

    def test_index_that_does_not_match_the_files_is_refused(self):
        with tempfile.TemporaryDirectory() as other:
            folder = write_unit(Path(other), "A", frames=40)
            (folder / "index.csv").write_text("frame,time_ns\n0,1\n")
            with self.assertRaises(pipeline.EvaluationError):
                pipeline.load_unit(folder, self.calibrations[0], self.lenses[0])


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg not installed")
class KilledRecorderTest(Recordings):
    """The recorder dies in its first file and is started again: that file has no length, and lost frames that the index still names."""
    LOST = 5

    def killed_unit(self, root):
        folder = Path(root) / "A"
        rec = recorder.Recorder(folder, fps=FPS)
        for k in range(40):
            rec.write(self.frame(k))
        rec.close()
        # ffmpeg writing to a pipe cannot go back to fill in the length, as if it had been killed
        jpegs = b"".join(self.frame(k).jpeg for k in range(40 - self.LOST))
        raw = subprocess.run(["ffmpeg", "-v", "error", "-f", "mjpeg", "-framerate", str(FPS), "-i", "pipe:0", "-c", "copy", "-f", "matroska", "-"],
                             input=jpegs, capture_output=True, check=True).stdout
        (folder / "rec-000000.mkv").write_bytes(raw)
        rec = recorder.Recorder(folder, fps=FPS)
        for k in range(40, 60):
            rec.write(self.frame(k))
        rec.close()
        return folder

    @staticmethod
    def frame(k):
        """Frame k: a grey level that tells it apart."""
        jpeg = cv2.imencode(".jpg", np.full((48, 64, 3), 4 * k, np.uint8))[1].tobytes()
        return Frame(k, 1000 * k, None, jpeg=jpeg)

    def test_the_lost_frames_are_left_out_and_every_other_keeps_its_time(self):
        with tempfile.TemporaryDirectory() as root:
            unit = pipeline.load_unit(self.killed_unit(root), self.calibrations[0], self.lenses[0])
            kept = [*range(40 - self.LOST), *range(40, 60)]
            self.assertEqual(unit.times_ns, [1000 * k for k in kept])
            chosen = [(n, unit.times_ns[n]) for n in (20, 30, 34, 35, 50)]
            for time_ns, image in pipeline.read_frames(unit, chosen):
                self.assertAlmostEqual(float(image.mean()), 4 * time_ns / 1000, delta=1.5)
            self.assertEqual(len(list(pipeline.read_frames(unit, chosen))), 5)

    def test_the_flash_scan_reads_the_tail_of_the_unclosed_file(self):
        with tempfile.TemporaryDirectory() as root:
            path = self.killed_unit(root) / "rec-000000.mkv"
            times = [k * S for k in range(35)]
            with mock.patch.object(flash, "saturated_share", lambda image: float(image.mean())):
                series = flash.scan(path, times, head_s=5, tail_s=5)
            for time_ns, level in series:
                self.assertAlmostEqual(level, 4 * time_ns / S, delta=1.5)

    def test_a_recorder_killed_while_ffmpeg_lives_leaves_a_usable_recording(self):
        code = """
import os, sys
import cv2, numpy as np
from live.common.frame_source import Frame
from live.unit import recorder
rec = recorder.Recorder(sys.argv[1], fps=30)
image = np.zeros((48, 64, 3), np.uint8)      # small: many frames fit into a write buffer
for k in range(20):
    rec.write(Frame(k, 1000 * k, None, jpeg=cv2.imencode(".jpg", image)[1].tobytes()))
os.write(1, b"done")
os._exit(9)
"""
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / "A"
            # the pipe closes when ffmpeg, which holds it too, has ended
            self.assertEqual(subprocess.run([sys.executable, "-c", code, str(folder)], stdout=subprocess.PIPE).stdout, b"done")
            unit = pipeline.load_unit(folder, self.calibrations[0], self.lenses[0])
            self.assertEqual(unit.times_ns, [1000 * k for k in range(20)])

    def test_one_frame_without_its_row_in_a_closed_file_is_left_out(self):
        with tempfile.TemporaryDirectory() as root:
            folder = self.killed_unit(root)
            rows = (folder / "index.csv").read_text().splitlines(keepends=True)
            (folder / "index.csv").write_text("".join(rows[:-1]))
            unit = pipeline.load_unit(folder, self.calibrations[0], self.lenses[0])
            self.assertEqual(unit.times_ns[-1], 1000 * 58)

    def test_a_closed_file_with_missing_frames_is_still_refused(self):
        with tempfile.TemporaryDirectory() as root:
            folder = self.killed_unit(root)
            with open(folder / "index.csv", "a", encoding="utf-8") as f:
                f.write("60,60000,1\n")
            with self.assertRaises(pipeline.EvaluationError):
                pipeline.load_unit(folder, self.calibrations[0], self.lenses[0])


class CommandTest(Recordings):
    def setUp(self):
        self.argv = ["report", "--recordings", *map(str, self.folders), "--calibrations", *map(str, self.calibrations), "--intrinsics", *map(str, self.lenses),
                     "--reference", str(reference_file(self.root)), "--board", "fake", "--model", "m/stub.onnx", "--bench-seconds", "30",
                     "--out", str(self.root / "out" / "report.json")]

    def run_main(self, argv, clock=None):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = eval_main.main(argv, detector_factory=lambda backend, model, **o: FakeDetector(clock), clock=clock)
        return code, out.getvalue(), err.getvalue()

    def test_report_writes_the_file_and_exits_zero_when_both_criteria_are_met(self):
        clock = FakeClock()
        code, out, _ = self.run_main(self.argv, clock)
        self.assertEqual(code, 0)
        self.assertIn("SC-005 ok SC-006 ok", out)
        self.assertTrue(report.load(self.root / "out" / "report.json").verdict["ok"])

    def test_report_exits_three_when_a_criterion_is_missed(self):
        clock = FakeClock()

        class SlowDetector(FakeDetector):
            def detect(self, image):
                result = super().detect(image)
                self.clock.now += 0.15                          # 5 frames per second
                return result

        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = eval_main.main(self.argv, detector_factory=lambda b, m, **o: SlowDetector(clock), clock=clock)
        self.assertEqual(code, 3)
        self.assertIn("SC-006 MISS", out.getvalue())

    def test_compare_prints_one_line_per_report(self):
        self.run_main(self.argv, FakeClock())
        path = str(self.root / "out" / "report.json")
        code, out, _ = self.run_main(["compare", path, path])
        self.assertEqual(code, 0)
        self.assertEqual(len(out.strip().splitlines()), 2)

    def test_mismatched_argument_counts_exit_with_two(self):
        code, _, err = self.run_main(["report", "--recordings", "a", "b", "--calibrations", "c", "d", "--intrinsics", "e", "--reference", "r", "--board", "x",
                                      "--model", "m", "--out", "o"])
        self.assertEqual(code, 2)
        self.assertIn("same number", err)

    def test_known_errors_exit_with_one(self):
        code, _, err = self.run_main(self.argv[:self.argv.index("--reference") + 1] + [str(self.root / "missing.json")] + self.argv[self.argv.index("--reference") + 2:])
        self.assertEqual(code, 1)
        self.assertIn("error:", err)

    def test_planned_backend_is_reported_not_crashed(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = eval_main.main(self.argv + ["--backend", "tensorrt"])
        self.assertEqual(code, 1)
        self.assertIn("tensorrt", err.getvalue())


if __name__ == "__main__":
    unittest.main()
