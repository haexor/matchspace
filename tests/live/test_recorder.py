import os
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from live.common.frame_source import Frame
from live.unit import recorder

S = 1_000_000_000


class FakeMuxer:
    def __init__(self, path):
        self.path = Path(path)
        self.packets = []
        self.closed = False

    def write(self, data):
        self.packets.append(data)

    def close(self):
        self.closed = True
        self.path.write_bytes(b"".join(self.packets))


def make_jpeg(i, size=(64, 48)):
    ok, buf = cv2.imencode(".jpg", np.full((size[1], size[0], 3), (i * 7) % 255, np.uint8))
    return buf.tobytes()


class RecorderTests(unittest.TestCase):
    def test_frames_are_copied_unchanged_and_indexed(self):
        with tempfile.TemporaryDirectory() as tmp:
            muxers = []
            rec = recorder.Recorder(tmp, fps=30, muxer_factory=lambda p: muxers.append(FakeMuxer(p)) or muxers[-1])
            sent = [b"\xff\xd8" + bytes([i]) * 10 + b"\xff\xd9" for i in range(5)]
            for i, jpeg in enumerate(sent):
                rec.write(Frame(i, 100 * S + i * S // 30, None, jpeg=jpeg))
            rec.close()
            self.assertEqual(muxers[0].packets, sent)
            rows = recorder.read_index(Path(tmp) / "index.csv")
        self.assertEqual([r[0] for r in rows], [0, 1, 2, 3, 4])
        self.assertEqual(rows[2][1], 100 * S + 2 * S // 30)

    def test_files_rotate_by_duration_and_the_index_runs_through(self):
        with tempfile.TemporaryDirectory() as tmp:
            muxers = []
            rec = recorder.Recorder(tmp, fps=10, segment_seconds=2, muxer_factory=lambda p: muxers.append(FakeMuxer(p)) or muxers[-1])
            for i in range(50):
                rec.write(Frame(i, i * S // 10, None, jpeg=b"j"))
            rec.close()
            names = [m.path.name for m in muxers]
            rows = recorder.read_index(Path(tmp) / "index.csv")
        self.assertEqual(names, ["rec-000000.mkv", "rec-000001.mkv", "rec-000002.mkv"])
        self.assertEqual(len(rows), 50)
        self.assertTrue(all(m.closed for m in muxers))

    def test_a_row_cut_off_by_a_power_loss_is_dropped_and_recording_goes_on(self):
        for cut in ("1,33", "1"):
            with tempfile.TemporaryDirectory() as tmp:
                index = Path(tmp) / "index.csv"
                index.write_text("frame,time_ns\n0,100\n" + cut)
                self.assertEqual(recorder.read_index(index), [(0, 100)])
                rec = recorder.Recorder(tmp, fps=30, muxer_factory=FakeMuxer)
                rec.write(Frame(0, 500, None, jpeg=b"j"))
                rec.close()
                self.assertEqual(recorder.read_index(index), [(0, 100), (1, 500)])

    def test_every_row_names_the_file_of_its_frame_also_after_a_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            index = Path(tmp) / "index.csv"
            index.write_text("frame,time_ns\n0,100\n")                   # written before the rows named their file
            (Path(tmp) / "rec-000000.mkv").write_bytes(b"j")
            rec = recorder.Recorder(tmp, fps=1, segment_seconds=2, muxer_factory=FakeMuxer)
            for i in range(3):
                rec.write(Frame(i, 200 + i, None, jpeg=b"j"))
            rec.close()
            self.assertEqual(recorder.read_rows(index), [(0, 100, None), (1, 200, 1), (2, 201, 1), (3, 202, 2)])
            self.assertEqual(recorder.read_index(index)[0], (0, 100))

    def test_frame_without_jpeg_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            rec = recorder.Recorder(tmp, fps=30, muxer_factory=FakeMuxer)
            with self.assertRaises(ValueError):
                rec.write(Frame(0, 0, np.zeros((2, 2, 3), np.uint8)))
            rec.close()

    def test_missing_time_of_a_complete_run_is_zero(self):
        times = [i * S // 30 for i in range(100)]
        self.assertEqual(recorder.missing_seconds(times, fps=30), 0.0)

    def test_missing_time_counts_the_gaps(self):
        times = [i * S // 30 for i in range(30)] + [i * S // 30 for i in range(60, 90)]      # one second lost in the middle
        self.assertAlmostEqual(recorder.missing_seconds(times, fps=30), 1.0, places=3)

    def test_ninety_minute_run_loses_less_than_one_second(self):
        # SC-002: simulated clock, 30 frames/s, a 0.4 s stall at the 40 min mark (a USB hiccup) and 3 dropped frames elsewhere
        fps = 30
        total = 90 * 60 * fps
        dropped = {5, 1000, 100_000}
        stall = range(72_000, 72_000 + 12)
        times = [i * S // fps for i in range(total) if i not in dropped and i not in stall]
        self.assertLess(recorder.missing_seconds(times, fps), 1.0)

    def test_a_longer_loss_is_reported(self):
        fps = 30
        times = [i * S // fps for i in range(90 * 60 * fps) if not 1000 <= i < 1060]           # two seconds gone
        self.assertGreater(recorder.missing_seconds(times, fps), 1.0)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg not installed")
class FfmpegMuxerTests(unittest.TestCase):
    def test_an_interrupt_of_the_whole_process_group_does_not_cost_the_file(self):
        """Ctrl+C in a terminal reaches every process of the group; ffmpeg must still get the last frames and close the file."""
        code = """
import signal, sys, time
import cv2, numpy as np
from live.unit import recorder
stop = []
signal.signal(signal.SIGINT, lambda *_: stop.append(1))
jpeg = cv2.imencode(".jpg", np.full((48, 64, 3), 90, np.uint8))[1].tobytes()
muxer = recorder.FfmpegMuxer(sys.argv[1], 30)
for _ in range(10):
    muxer.write(jpeg)
time.sleep(0.5)
print("ready", flush=True)
while not stop:
    time.sleep(0.01)
time.sleep(0.5)
for _ in range(10):
    muxer.write(jpeg)
muxer.close()
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.mkv"
            process = subprocess.Popen([sys.executable, "-c", code, str(path)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                       start_new_session=True)
            self.addCleanup(process.communicate)
            self.addCleanup(process.kill)      # in its own session, so nothing else would end it when the test fails
            self.assertEqual(process.stdout.readline().strip(), "ready")
            os.killpg(process.pid, signal.SIGINT)
            _, errors = process.communicate(timeout=30)
            self.assertEqual(process.returncode, 0, errors)
            cap = cv2.VideoCapture(str(path))
            count = 0
            while cap.read()[0]:
                count += 1
            cap.release()
            self.assertEqual(count, 20)

    def test_mjpeg_frames_are_copied_into_matroska_without_reencoding(self):
        with tempfile.TemporaryDirectory() as tmp:
            sent = [make_jpeg(i) for i in range(12)]
            rec = recorder.Recorder(tmp, fps=30)
            for i, jpeg in enumerate(sent):
                rec.write(Frame(i, i * S // 30, None, jpeg=jpeg))
            rec.close()
            path = Path(tmp) / "rec-000000.mkv"
            probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets",
                                    "-show_entries", "stream=codec_name,nb_read_packets,width,height", "-of", "csv=p=0", str(path)],
                                   capture_output=True, text=True, check=True).stdout.strip()
            codec, width, height, packets = probe.split(",")
            self.assertEqual((codec, int(packets)), ("mjpeg", 12))
            self.assertEqual((int(width), int(height)), (64, 48))
            raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-c", "copy", "-f", "mjpeg", "-"], capture_output=True, check=True).stdout
            self.assertEqual(raw, b"".join(sent))


if __name__ == "__main__":
    unittest.main()
