import tempfile
import unittest
from pathlib import Path

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import track_file as tf

MISSING = -32768
ENTITIES = [{"id": "own-1"}, {"id": "own-2"}]


def write(tmp, frames, scale=0.01, name="tracks.bin"):
    """frames: (n, 2, 3) raw values; returns the meta of a scene with this file."""
    np.asarray(frames, dtype="<i2").tofile(Path(tmp, name))
    return {"entities": ENTITIES, "frames": len(frames), "tracks": {"file": name, "scale": scale, "missing": MISSING}}


RAW = [[[100, -200, 7], [300, 400, 8]],
       [[MISSING, MISSING, 0], [310, 410, MISSING]],
       [[110, -210, 9], [MISSING, MISSING, MISSING]],
       [[120, -220, 10], [330, 430, 11]]]


class ReadTracksTest(unittest.TestCase):
    def test_values_are_metres_in_x_y_z_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = tf.read_tracks(tmp, write(tmp, RAW))
        self.assertEqual(out.shape, (4, 2, 3))
        self.assertEqual(out.dtype, np.float64)
        np.testing.assert_allclose(out[0, 0], [1.0, -2.0, 0.07])
        np.testing.assert_allclose(out[3, 1], [3.3, 4.3, 0.11])

    def test_missing_marker_becomes_nan_per_coordinate(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = tf.read_tracks(tmp, write(tmp, RAW))
        self.assertTrue(np.isnan(out[1, 0, :2]).all())
        self.assertEqual(out[1, 0, 2], 0.0)                 # a missing x does not blank a valid z
        np.testing.assert_allclose(out[1, 1, :2], [3.1, 4.1])
        self.assertTrue(np.isnan(out[1, 1, 2]))             # a missing z does not blank x and y
        self.assertTrue(np.isnan(out[2, 1]).all())

    def test_scale_comes_from_the_meta(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = tf.read_tracks(tmp, write(tmp, RAW, scale=0.5))
        np.testing.assert_allclose(out[0, 0], [50.0, -100.0, 3.5])

    def test_folder_may_be_a_string(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(tf.read_tracks(str(tmp), write(tmp, RAW)).shape, (4, 2, 3))

    def test_file_name_comes_from_the_meta(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = tf.read_tracks(tmp, write(tmp, RAW, name="paths.bin"))
        self.assertEqual(out.shape[0], 4)


class WindowTest(unittest.TestCase):
    def test_window_equals_the_slice_of_the_whole_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            meta = write(tmp, RAW)
            whole = tf.read_tracks(tmp, meta)
            for first, count in ((0, 2), (1, 2), (2, 2), (3, 1), (1, None), (4, None)):
                part = tf.read_tracks(tmp, meta, first, count)
                np.testing.assert_array_equal(part, whole[first:first + count if count is not None else None])

    def test_empty_window_at_the_end_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(tf.read_tracks(tmp, write(tmp, RAW), 4, 0).shape, (0, 2, 3))

    def test_the_offset_counts_whole_frames_of_all_entities(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = tf.read_raw(tmp, write(tmp, RAW), 2, 1)
        np.testing.assert_array_equal(raw, np.array(RAW, dtype="<i2")[2:3])
        self.assertEqual(raw.dtype, np.dtype("<i2"))

    def test_only_the_window_is_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            meta = write(tmp, RAW)
            with Path(tmp, "tracks.bin").open("ab") as f:      # trailing bytes beyond the frames of the meta are not touched
                f.write(b"\x01\x02\x03")
            self.assertEqual(tf.read_tracks(tmp, meta).shape, (4, 2, 3))


class TruncatedTest(unittest.TestCase):
    def test_a_file_that_ends_inside_the_window_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            meta = write(tmp, RAW)
            with self.assertRaises(ValueError) as e:
                tf.read_tracks(tmp, meta, 2, 3)
            self.assertIn("tracks.bin", str(e.exception))

    def test_a_file_cut_in_the_middle_of_a_frame_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            meta = write(tmp, RAW)
            path = Path(tmp, "tracks.bin")
            path.write_bytes(path.read_bytes()[:-5])
            with self.assertRaises(ValueError):
                tf.read_tracks(tmp, meta)
            self.assertEqual(tf.read_tracks(tmp, meta, 0, 3).shape, (3, 2, 3))   # the complete frames before the cut stay readable

    def test_meta_with_more_frames_than_the_file_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            meta = write(tmp, RAW)
            meta["frames"] = 5
            with self.assertRaises(ValueError):
                tf.read_tracks(tmp, meta)


class RawTest(unittest.TestCase):
    def test_to_metres_matches_read_tracks(self):
        with tempfile.TemporaryDirectory() as tmp:
            meta = write(tmp, RAW)
            np.testing.assert_array_equal(tf.to_metres(tf.read_raw(tmp, meta), meta), tf.read_tracks(tmp, meta))

    def test_to_metres_leaves_the_raw_values_alone(self):
        raw = np.array([[[1, MISSING, 3]]], dtype="<i2")
        tf.to_metres(raw, {"tracks": {"scale": 0.1, "missing": MISSING}})
        self.assertEqual(raw.tolist(), [[[1, MISSING, 3]]])


if __name__ == "__main__":
    unittest.main()
