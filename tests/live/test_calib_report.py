import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import cv2
import numpy as np

from live.calib import __main__ as calib_main
from live.calib import extrinsics, intrinsics, report
from tests.live.synthetic import K, NO_DIST, SIZE, TRUE_POSE, render_pitch
from tests.live.test_intrinsics import SIZE as BOARD_SIZE
from tests.live.test_intrinsics import views as board_views


class VerdictTests(unittest.TestCase):
    def test_ok_when_median_3_and_p90_8_pixels_at_3840(self):
        self.assertEqual(report.verdict(3.0, 8.0, lines_found=6, image_width=3840), "ok")
        self.assertEqual(report.verdict(3.1, 8.0, lines_found=6, image_width=3840), "weak")
        self.assertEqual(report.verdict(3.0, 8.1, lines_found=6, image_width=3840), "weak")

    def test_limits_scale_with_the_image_width(self):
        self.assertEqual(report.verdict(1.5, 4.0, lines_found=6, image_width=1920), "ok")
        self.assertEqual(report.verdict(1.6, 4.0, lines_found=6, image_width=1920), "weak")

    def test_failed_when_far_off_or_too_few_lines(self):
        self.assertEqual(report.verdict(20.0, 40.0, lines_found=6, image_width=3840), "failed")
        self.assertEqual(report.verdict(1.0, 2.0, lines_found=1, image_width=3840), "failed")


class EvaluateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image = render_pitch(TRUE_POSE)

    def test_the_true_pose_is_ok(self):
        result = report.evaluate(self.image, K, NO_DIST, TRUE_POSE, length=105.0, width=68.0)
        self.assertEqual(result.verdict, "ok")
        self.assertLess(result.median_px, 1.5)
        self.assertGreaterEqual(result.lines_found, 3)
        self.assertGreaterEqual(result.lines_expected, result.lines_found)
        self.assertIn("half", result.lines)

    def test_a_wrong_pose_is_not_ok(self):
        wrong = extrinsics.look_at_pose(TRUE_POSE.position() + (4.0, 3.0, 1.0), (4.0, -8.0, 0.0))
        result = report.evaluate(self.image, K, NO_DIST, wrong, length=105.0, width=68.0)
        self.assertNotEqual(result.verdict, "ok")
        self.assertGreater(result.median_px, 3.0)

    def test_an_image_without_lines_fails(self):
        grass = np.full((SIZE[1], SIZE[0], 3), (45, 125, 55), np.uint8)
        result = report.evaluate(grass, K, NO_DIST, TRUE_POSE, length=105.0, width=68.0)
        self.assertEqual(result.verdict, "failed")
        self.assertEqual(result.lines_found, 0)

    def test_report_dictionary_is_plain_json(self):
        result = report.evaluate(self.image, K, NO_DIST, TRUE_POSE, length=105.0, width=68.0)
        again = json.loads(json.dumps(result.to_dict()))
        self.assertEqual(again["verdict"], "ok")
        self.assertEqual(set(again) >= {"linesFound", "linesExpected", "medianPx", "p90Px", "verdict", "lines"}, True)


class CalibrationRecordTests(unittest.TestCase):
    def test_round_trip(self):
        result = report.evaluate(render_pitch(TRUE_POSE), K, NO_DIST, TRUE_POSE, length=105.0, width=68.0)
        record = report.Calibration("U1", "match-1", TRUE_POSE, (105.0, 68.0), result, valid_from="2026-12-05T14:00:00Z")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cal.json"
            report.save(record, path)
            again = report.load(path)
        self.assertEqual((again.unit_id, again.match_id, again.pitch), ("U1", "match-1", (105.0, 68.0)))
        np.testing.assert_allclose(again.pose.position(), TRUE_POSE.position())
        self.assertEqual(again.report.verdict, "ok")
        self.assertEqual(again.drift, [])
        self.assertEqual(again.valid_from, "2026-12-05T14:00:00Z")


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            code = calib_main.main(argv)
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class CommandTests(unittest.TestCase):
    def test_extrinsics_prints_the_report_and_writes_the_calibration(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            cv2.imwrite(str(tmp / "pitch.png"), render_pitch(TRUE_POSE))
            intr = intrinsics.Intrinsics("SN1", SIZE, K.tolist(), [0, 0, 0, 0, 0], 0.2)
            intrinsics.save(intr, tmp / "intr.json")
            code, out, err = run(["extrinsics", "--video", str(tmp / "pitch.png"), "--intrinsics", str(tmp / "intr.json"), "--out", str(tmp / "cal.json"),
                                  "--side", "minus", "--unit-id", "U1", "--match-id", "m1"])
            saved = report.load(tmp / "cal.json")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["verdict"], "ok")
        self.assertEqual(saved.unit_id, "U1")

    def test_extrinsics_exits_with_three_when_the_calibration_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            cv2.imwrite(str(tmp / "grass.png"), np.full((SIZE[1], SIZE[0], 3), (45, 125, 55), np.uint8))
            intrinsics.save(intrinsics.Intrinsics("SN1", SIZE, K.tolist(), [0, 0, 0, 0, 0], 0.2), tmp / "intr.json")
            code, out, err = run(["extrinsics", "--video", str(tmp / "grass.png"), "--intrinsics", str(tmp / "intr.json"), "--out", str(tmp / "cal.json"), "--side", "minus"])
            self.assertEqual(code, 3)
            self.assertFalse((tmp / "cal.json").exists() and report.load(tmp / "cal.json").report.verdict == "ok")

    def test_intrinsics_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            paths = []
            for i, image in enumerate(board_views(8)):
                paths.append(str(tmp / f"b{i}.png"))
                cv2.imwrite(paths[-1], image)
            code, out, err = run(["intrinsics", *paths, "--out", str(tmp / "intr.json"), "--camera-serial", "SN9"])
            loaded = intrinsics.load(tmp / "intr.json")
        self.assertEqual(code, 0, err)
        self.assertEqual(loaded.camera_serial, "SN9")
        self.assertEqual(loaded.image_size, BOARD_SIZE)

    def test_bad_arguments_exit_with_two(self):
        code, _, _ = run(["extrinsics", "--video", "x.mkv"])
        self.assertEqual(code, 2)
        code, _, _ = run(["extrinsics", "--video", "x", "--intrinsics", "y", "--out", "z", "--pitch", "big"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
