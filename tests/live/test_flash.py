import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from live.common import frame_source
from live.eval import flash

S = 1_000_000_000
FRAME = S // 30


def series(length, flashes, noise=0.0, seed=0):
    """A 30 fps series with a quiet baseline and a step to 0.05 at each (frame, frames_on) in flashes."""
    rng = np.random.default_rng(seed)
    values = 0.001 + noise * rng.random(length)
    for start, on in flashes:
        values[start:start + on] += 0.05
    return [(i * FRAME, float(v)) for i, v in enumerate(values)]


class FindMarksTest(unittest.TestCase):
    def test_finds_start_and_end_flash(self):
        marks = flash.find_marks(series(4000, [(60, 3), (3900, 3)], noise=0.0003))
        self.assertEqual(len(marks), 2)
        self.assertAlmostEqual(marks[0].time_ns / S, 60 / 30, delta=1 / 30)
        self.assertAlmostEqual(marks[1].time_ns / S, 3900 / 30, delta=1 / 30)

    def test_edge_is_interpolated_between_frames(self):
        values = [(i * FRAME, 0.001) for i in range(100)]
        values[50] = (50 * FRAME, 0.001 + 0.05 * 0.25)         # a frame that caught the flash for a quarter of its exposure
        values[51] = (51 * FRAME, 0.051)
        mark = flash.find_marks(values)[0]
        self.assertLessEqual(abs(mark.time_ns - 50 * FRAME), FRAME)

    def test_a_flash_that_stays_on_is_one_mark(self):
        self.assertEqual(len(flash.find_marks(series(900, [(60, 120)]))), 1)

    def test_noise_without_flash_gives_no_mark(self):
        self.assertEqual(flash.find_marks(series(2000, [], noise=0.0005)), [])

    def test_the_seam_between_start_and_end_is_no_flash(self):
        head = series(600, [(60, 3)])
        tail = [(t + 5400 * S, v + 0.005) for t, v in series(600, [(300, 3)])]      # the light is a little brighter 90 minutes later
        marks = flash.find_marks(head + tail)
        self.assertEqual([round(m.time_ns / S) for m in marks], [2, 5410])

    def test_slow_brightening_is_not_a_flash(self):
        values = [(i * FRAME, 0.001 + i * 0.00002) for i in range(2000)]
        self.assertEqual(flash.find_marks(values), [])

    def test_empty_series(self):
        self.assertEqual(flash.find_marks([]), [])


class ClockBetweenTest(unittest.TestCase):
    def marks(self, times):
        return [flash.Mark(round(t * S), 0.05) for t in times]

    def test_offset_from_one_flash(self):
        a, b = self.marks([10.0]), self.marks([10.25])
        model, residual = flash.clock_between(a, b)
        self.assertEqual(model.offset_ns, -round(0.25 * S))
        self.assertEqual(residual, [0])

    def test_drift_from_two_flashes(self):
        a = self.marks([10.0, 5410.0])                           # 90 minutes apart
        b = self.marks([10.1, 5410.1 + 0.027])                   # unit B gained 27 ms
        model, residual = flash.clock_between(a, b)
        self.assertAlmostEqual(model.drift, -0.027 / 5400, delta=1e-9)
        self.assertTrue(all(abs(r) < 1000 for r in residual))

    def test_unequal_counts_are_refused(self):
        with self.assertRaises(ValueError):
            flash.clock_between(self.marks([1.0, 2.0]), self.marks([1.0]))
        with self.assertRaises(ValueError):
            flash.clock_between([], [])


def write_video(path, length, flash_frames, fps=30, size=(64, 48)):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), fps, size)
    for i in range(length):
        value = 255 if i in flash_frames else 60
        writer.write(np.full((size[1], size[0], 3), value, np.uint8))
    writer.release()


class ScanTest(unittest.TestCase):
    def test_saturated_share_of_a_flash_frame(self):
        self.assertEqual(flash.saturated_share(np.full((48, 64, 3), 255, np.uint8)), 1.0)
        self.assertEqual(flash.saturated_share(np.full((48, 64, 3), 60, np.uint8)), 0.0)

    def test_series_from_frames(self):
        frames = [frame_source.Frame(0, 5, np.full((48, 64, 3), 255, np.uint8)), frame_source.Frame(1, 9, np.zeros((48, 64, 3), np.uint8))]
        self.assertEqual(flash.series_from_frames(frames), [(5, 1.0), (9, 0.0)])

    def test_scan_reads_head_and_tail_and_skips_the_middle(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "a.avi"
            write_video(path, 600, {60, 61, 560, 561})                     # 20 s at 30 fps, flashes at 2 s and 18.67 s
            times = [i * FRAME for i in range(600)]
            got = flash.scan(path, times, head_s=5, tail_s=5)
            self.assertTrue(298 <= len(got) <= 304, len(got))            # about 5 s at each end of 20 s
            marks = flash.find_marks(got, min_step=0.5)
            self.assertEqual(len(marks), 2)
            self.assertAlmostEqual(marks[0].time_ns / S, 2.0, delta=0.05)
            self.assertAlmostEqual(marks[1].time_ns / S, 560 / 30, delta=0.05)

    def test_scan_missing_file(self):
        with self.assertRaises(OSError):
            flash.scan("/nonexistent/file.avi", [0, 1])


if __name__ == "__main__":
    unittest.main()
