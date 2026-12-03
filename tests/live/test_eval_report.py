import tempfile
import unittest
from pathlib import Path

from live.eval import report


def rate(hits, opportunities):
    return {"hits": hits, "opportunities": opportunities, "rate": hits / opportunities if opportunities else None}


def metrics(fused=0.95, median=0.3, p90=0.8):
    return {"detectionRate": {"0-30": rate(10, 10), "30-60": rate(8, 10), "60-90": rate(5, 10), "90+": rate(0, 0)},
            "ballRate": rate(3, 6), "keypointRate": rate(10, 17), "fusedRate": {"rate": fused, "hits": 0, "opportunities": 0},
            "error3d": {"median": median, "p90": p90, "count": 12}, "error1u": {"median": 0.9, "p90": 1.4, "count": 5},
            "ballError3d": {"median": 0.2, "p90": 0.3, "count": 4}}


def bench(fps_min=14.0, throttled=False):
    return {"fpsMean": 16.0, "fpsMin": fps_min, "fpsLast": 15.0, "temperatureMaxC": 71.0, "temperatureMeanC": 64.0, "powerMeanW": 12.5,
            "powerMaxW": 14.0, "throttled": throttled}


class VerdictTest(unittest.TestCase):
    def test_both_criteria_met(self):
        self.assertEqual(report.judge(metrics(), bench()), {"sc005": True, "sc006": True, "ok": True})

    def test_slow_board_misses_sc006(self):
        self.assertFalse(report.judge(metrics(), bench(fps_min=9.0))["sc006"])

    def test_throttling_misses_sc006(self):
        self.assertFalse(report.judge(metrics(), bench(throttled=True))["sc006"])

    def test_inaccurate_positions_miss_sc005(self):
        verdict = report.judge(metrics(median=0.7), bench())
        self.assertEqual((verdict["sc005"], verdict["sc006"], verdict["ok"]), (False, True, False))

    def test_no_measurement_is_a_miss(self):
        self.assertFalse(report.sc006({"fpsMin": None}))


class FileTest(unittest.TestCase):
    def test_save_and_load_round_trip(self):
        built = report.build("orin", "yolo11x-pose", ["A", "B"], metrics(), bench(), {"A": 0.0, "B": 350.2}, ["no end flash"])
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "sub" / "r.json"
            report.save(built, path)
            loaded = report.load(path)
        self.assertEqual(loaded.to_dict(), built.to_dict())
        self.assertEqual(loaded.notes, ["no end flash"])

    def test_data_model_fields_are_present(self):
        raw = report.build("orin", "m", ["A"], metrics(), bench(), {"A": 0.0}).to_dict()
        for key in ("detectionRate", "ballRate", "keypointRate", "error3d", "timeOffsetMs", "analysisFps", "powerWatts", "temperatureC", "verdict"):
            self.assertIn(key, raw)


class CompareTest(unittest.TestCase):
    def test_one_line_per_board(self):
        reports = [report.build("orin", "yolo11x-pose", ["A"], metrics(), bench(), {}), report.build("rk3588", "yolo11m-pose", ["A"], metrics(median=0.8), bench(8.0), {})]
        lines = report.compare(reports)
        self.assertEqual(len(lines), 2)
        self.assertIn("orin", lines[0])
        self.assertIn("SC-005 ok SC-006 ok", lines[0])
        self.assertIn("SC-005 MISS SC-006 MISS", lines[1])
        self.assertIn("det 100%/50%", lines[0])
        self.assertIn("err 0.30/0.80 m", lines[0])

    def test_missing_numbers_show_a_dash(self):
        empty = metrics()
        empty["error3d"] = {"median": None, "p90": None, "count": 0}
        empty["detectionRate"] = {"0-30": rate(0, 0)}
        line = report.compare_line(report.build("x", "m", [], empty, {"fpsMean": None, "fpsMin": None, "throttled": False, "powerMeanW": None,
                                                                    "powerMaxW": None, "temperatureMeanC": None, "temperatureMaxC": None}, {}))
        self.assertIn("err -/- m", line)
        self.assertIn("det -/-", line)


if __name__ == "__main__":
    unittest.main()
