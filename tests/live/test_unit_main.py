import tempfile
import unittest
from pathlib import Path

from live.common.frame_source import Frame, FrameSource
from live.unit import __main__ as unit_main
from live.unit import recorder

S = 1_000_000_000


class ListSource(FrameSource):
    def __init__(self, n):
        self.frames = [Frame(i, i * S // 30, None, jpeg=b"j%d" % i) for i in range(n)]
        self.opened = self.closed = False

    def open(self):
        self.opened = True

    def read(self):
        return self.frames.pop(0) if self.frames else None

    def close(self):
        self.closed = True


class RecordCommandTests(unittest.TestCase):
    def test_record_writes_a_recording_and_the_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = ListSource(6)
            stop = unit_main.StopFlag()
            written = []
            code = unit_main.main(["record", "--device", "/dev/video2", "--out", tmp, "--unit-id", "U1"], source_factory=lambda args: source,
                                  muxer_factory=lambda p: _Sink(p, on_write=lambda: (written.append(1), len(written) >= 6 and stop.set())), stop=stop)
            rows = recorder.read_index(Path(tmp) / "U1" / "index.csv")
        self.assertEqual(code, 0)
        self.assertEqual(len(rows), 6)
        self.assertTrue(source.opened and source.closed)

    def test_a_source_that_ends_without_a_stop_request_is_a_failure(self):
        """A camera that stops delivering frames must end with an error so that systemd restarts the recording."""
        with tempfile.TemporaryDirectory() as tmp:
            source = ListSource(3)
            code = unit_main.main(["record", "--device", "/dev/video2", "--out", tmp, "--unit-id", "U1"], source_factory=lambda args: source,
                                  muxer_factory=lambda p: _Sink(p), stop=unit_main.StopFlag())
        self.assertEqual(code, 1)
        self.assertTrue(source.closed)

    def test_bad_arguments_exit_with_two(self):
        with self.assertRaises(SystemExit) as ctx:
            unit_main.main(["record", "--device", "/dev/video2"])
        self.assertEqual(ctx.exception.code, 2)

    def test_stop_request_ends_the_loop_and_closes_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = ListSource(1000)
            stop = unit_main.StopFlag()
            seen = []

            def factory(path):
                sink = _Sink(path, on_write=lambda: (seen.append(1), len(seen) >= 3 and stop.set()))
                return sink

            code = unit_main.main(["record", "--device", "/dev/video2", "--out", tmp, "--unit-id", "U1"], source_factory=lambda args: source,
                                  muxer_factory=factory, stop=stop)
        self.assertEqual(code, 0)
        self.assertEqual(len(seen), 3)
        self.assertTrue(source.closed)

    def test_service_file_restarts_on_failure(self):
        text = (Path(__file__).resolve().parents[2] / "live" / "unit" / "systemd" / "live-unit-record.service").read_text()
        self.assertIn("Restart=on-failure", text)
        self.assertIn("python -m live.unit record", text)
        self.assertIn("WantedBy=multi-user.target", text)


class _Sink:
    def __init__(self, path, on_write=None):
        self.path, self.on_write = Path(path), on_write

    def write(self, data):
        if self.on_write:
            self.on_write()

    def close(self):
        self.path.write_bytes(b"")


if __name__ == "__main__":
    unittest.main()
