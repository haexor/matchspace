import json
import os
import tempfile
import unittest
from pathlib import Path

from live.common import files


class AtomicTests(unittest.TestCase):
    def test_write_and_replace(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.bin"
            files.write_bytes(path, b"one")
            files.write_bytes(path, b"two")
            self.assertEqual(path.read_bytes(), b"two")
            self.assertEqual(sorted(os.listdir(tmp)), ["a.bin"])

    def test_failure_keeps_the_old_file_and_leaves_no_temp(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.bin"
            files.write_bytes(path, b"keep")

            def broken(f):
                f.write(b"partial")
                raise RuntimeError("boom")

            with self.assertRaises(RuntimeError):
                files.atomic_write(path, broken)
            self.assertEqual(path.read_bytes(), b"keep")
            self.assertEqual(sorted(os.listdir(tmp)), ["a.bin"])

    def test_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.json"
            files.write_json(path, {"a": 1})
            self.assertEqual(json.loads(path.read_text()), {"a": 1})


class RotatingTests(unittest.TestCase):
    def test_rotates_when_a_file_would_exceed_the_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            rot = files.RotatingFiles(tmp, "out", ".bin", max_bytes=10)
            positions = [rot.append(b"x" * 4) for _ in range(5)]
            rot.close()
            self.assertEqual([p[0] for p in positions], [0, 0, 1, 1, 2])
            self.assertEqual([p[1] for p in positions], [0, 4, 0, 4, 0])
            self.assertEqual([p.name for p in rot.paths()], ["out-000000.bin", "out-000001.bin", "out-000002.bin"])

    def test_a_record_larger_than_the_limit_gets_its_own_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            rot = files.RotatingFiles(tmp, "out", ".bin", max_bytes=3)
            rot.append(b"abcdef")
            rot.append(b"gh")
            rot.close()
            self.assertEqual(len(rot.paths()), 2)

    def test_continues_after_the_newest_existing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = files.RotatingFiles(tmp, "out", ".bin", max_bytes=10)
            first.append(b"1234567890")
            first.close()
            second = files.RotatingFiles(tmp, "out", ".bin", max_bytes=10)
            index, offset = second.append(b"x")
            second.close()
            self.assertEqual((index, offset), (1, 0))

    def test_prune_keeps_only_the_newest(self):
        with tempfile.TemporaryDirectory() as tmp:
            rot = files.RotatingFiles(tmp, "out", ".bin", max_bytes=2)
            for _ in range(6):
                rot.append(b"ab")
            rot.prune(keep=2)
            rot.close()
            self.assertEqual([p.name for p in rot.paths()], ["out-000004.bin", "out-000005.bin"])

    def test_data_is_on_disk_after_append(self):
        with tempfile.TemporaryDirectory() as tmp:
            rot = files.RotatingFiles(tmp, "out", ".bin", max_bytes=100)
            rot.append(b"hello")
            self.assertEqual(rot.paths()[0].read_bytes(), b"hello")
            rot.close()


if __name__ == "__main__":
    unittest.main()
