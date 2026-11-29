import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import veo_ball as vb


class FakeCapture:
    """A video of `frames` black frames, then the end."""
    def __init__(self, frames):
        self.left = frames

    def get(self, prop):
        return 20

    def read(self):
        if self.left <= 0:
            return False, None
        self.left -= 1
        return True, np.zeros((20, 40, 3), np.uint8)


class AnnotateWhiteTest(unittest.TestCase):
    def cands(self, n):
        return [[[0, 10.0, 5.0, 0.5]] for _ in range(n)]

    def test_complete_video_annotates_every_candidate(self):
        with mock.patch.object(vb.video_io, "open_video", lambda path: FakeCapture(4)):
            out = vb.annotate_white("v.mp4", self.cands(4))
        self.assertEqual(len(out), 4)
        self.assertTrue(all(len(c) == 5 for cs in out for c in cs))

    def test_cut_off_video_is_an_error_not_a_short_result(self):
        with mock.patch.object(vb.video_io, "open_video", lambda path: FakeCapture(2)):
            with self.assertRaises(OSError) as ctx:
                vb.annotate_white("v.mp4", self.cands(4))
        self.assertIn("2 of 4", str(ctx.exception))


class CacheTest(unittest.TestCase):
    def test_missing_and_cut_off_files_are_not_a_cache(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "c.json"
            self.assertIsNone(vb.read_cache(path))
            path.write_text('[[[0, 1.0, 2.0, 0.5, 0.9]], [[0, 1.0')
            self.assertIsNone(vb.read_cache(path))

    def test_wrong_shape_is_not_a_cache(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "c.json"
            path.write_text('{"a": 1}')
            self.assertIsNone(vb.read_cache(path))
            path.write_text("[[[0, 1.0]]]")
            self.assertIsNone(vb.read_cache(path))

    def test_written_cache_round_trips_and_leaves_no_temporary_file(self):
        cands = [[[0, 1.0, 2.0, 0.5, 0.9]], []]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "c.json"
            vb.write_cache(path, cands)
            self.assertEqual(vb.read_cache(path), cands)
            self.assertEqual([p.name for p in Path(d).iterdir()], ["c.json"])


class MainCacheTest(unittest.TestCase):
    def test_cut_off_video_leaves_no_cache(self):
        with tempfile.TemporaryDirectory() as d:
            det = Path(d) / "DET.json"
            det.write_text('{"fps": 30.0}')
            raw = Path(f"{det}.ballcands.json")
            raw.write_text('[[[0, 10.0, 5.0, 0.5]], [[0, 10.0, 5.0, 0.5]], [[0, 10.0, 5.0, 0.5]]]')
            cam = {"pitch": {"length": 100, "width": 60}}
            with mock.patch.object(vb.veo_camera, "load", lambda p: cam), \
                    mock.patch.object(vb.video_io, "open_video", lambda path: FakeCapture(1)):
                with self.assertRaises(OSError):
                    vb.main("v.mp4", str(det), "cam.json")
            self.assertEqual(vb.read_cache(raw), [[[0, 10.0, 5.0, 0.5]]] * 3)   # still the raw hits, not an annotated cut-off copy


if __name__ == "__main__":
    unittest.main()
