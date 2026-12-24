import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from tests import helpers  # noqa: F401
from replay_export import measure_boot, snapshot, source_frames, validate


class IntervalTest(unittest.TestCase):
    def test_end_exclusive_and_nearest_source_frame(self):
        frames = source_frames(68, 125, 299, [[0, 58], [193, 248]], 30000 / 1001)
        self.assertEqual((len(frames), frames[0], frames[-1]), (125, 82, 230))

    def test_rejects_missing_or_inferred_samples(self):
        for first, count in ((-1, 125), (0, 0), (68, 126), (190, 110)):
            with self.subTest(first=first, count=count), self.assertRaises(ValueError):
                source_frames(first, count, 299, [[193, 248]], 30)


class SnapshotTest(unittest.TestCase):
    def test_a_changed_input_changes_the_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            meta = {"looks": {"file": "looks.json"}, "pitch": {"texture": {"file": "grass.jpg"}, "backdrop": {"walls": [{"file": "wall.jpg"}]}}}
            for name in ("tracks.bin", "looks.json", "grass.jpg", "wall.jpg", "video.mkv", "camera.json"):
                (folder / name).write_bytes(b"a")
            (folder / "meta.json").write_text(json.dumps(meta))
            before = snapshot(folder, folder / "video.mkv", folder / "camera.json")
            (folder / "tracks.bin").write_bytes(b"b")
            self.assertNotEqual(snapshot(folder, folder / "video.mkv", folder / "camera.json"), before)


class SurfaceTest(unittest.TestCase):
    def test_bad_geometry(self):
        points = np.eye(3)
        validate(points, np.array([[0, 1, 2]]))
        for vertices, face in ((points * 100, [0, 1, 2]), (points, [0, 1, 3]),
                               (points * np.nan, [0, 1, 2]), (points, [-1, 1, 2])):
            with self.assertRaises(ValueError):
                validate(vertices, np.array([face]))

    def test_measures_the_same_boot_vertex_and_protects_contact(self):
        original = np.zeros((3, 2, 3))
        original[1, 0, 0] = .02
        original[:, 1, 0] = .05
        after = original.copy()
        after[1, 0, 0] = .01
        info = dict(first=10, measurements={"supports": {"r": [[10, 0]]}}, player="a",
                    contacts=[dict(frame=12, player="a")], ball=[[0, 0, .11]] * 3)
        measure_boot(original, after, [0, 1], info, np.zeros_like(original))
        self.assertAlmostEqual(info["measurements"]["soleDriftBefore"], .02)
        self.assertAlmostEqual(info["measurements"]["soleDriftAfter"], .01)
        self.assertAlmostEqual(info["contacts"][0]["bootGapAfter"], 0.)
        after[2, 0, 1] = .04
        with self.assertRaisesRegex(ValueError, "contact"):
            measure_boot(original, after, [0, 1], info, np.zeros_like(original))

    def test_does_not_publish_worse_boot_drift(self):
        original = np.zeros((2, 1, 3))
        result = original.copy()
        result[1, 0, 0] = .015
        info = dict(first=1, measurements={"supports": {"l": [[1, 0]]}}, contacts=[])
        with self.assertRaisesRegex(ValueError, "sole"):
            measure_boot(original, result, [0], info, original)
