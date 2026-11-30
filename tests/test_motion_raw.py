import tempfile
import unittest
from pathlib import Path

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import body_pose as bp
import motion_raw as mr
from synth_poses import NAMES
from tests.test_body_pose import fake_rays, mhr_person


def body():
    """Two people: "a" read in frames 2 and 3, "b" in frame 3 with a box half over the box of "a"."""
    kp = mhr_person()
    kp[0, bp.L_ANKLE], kp[0, bp.R_ANKLE] = (0.1, 0.85, 0), (-0.1, 0.85, 0)   # camera y downwards: ankles below the pelvis
    return {"ids": np.array(["a", "b"]), "player": np.array([0, 0, 1]), "frame": np.array([2, 3, 3]), "lens": np.array([0, 0, 0]),
            "box": np.array([[0, 0, 40, 100.0], [0, 0, 40, 120.0], [20, 0, 60, 120.0]]), "kp3d": np.concatenate([kp, kp, kp])}


class CoverageTest(unittest.TestCase):
    def test_overlap_counts_only_in_the_same_frame_and_lens(self):
        np.testing.assert_allclose(mr.coverage(body()), [0.0, 0.5, 0.5])

    def test_another_lens_does_not_cover(self):
        b = body()
        b["lens"] = np.array([0, 0, 1])
        np.testing.assert_allclose(mr.coverage(b), [0, 0, 0])


class ReadingsTest(unittest.TestCase):
    def test_reading_has_directions_height_cover_and_pelvis_offset(self):
        b = body()
        r = mr.readings(b, "a", 5, None, fake_rays, NAMES, mr.coverage(b))
        self.assertEqual(r["directions"].shape, (5, 20, 3))
        self.assertTrue(np.isnan(r["directions"][[0, 1, 4]]).all())
        self.assertGreater(r["directions"][2, NAMES.index("neck"), 2], 0.9)      # neck above the pelvis
        np.testing.assert_allclose(r["height_px"][2:4], [100, 120])
        np.testing.assert_allclose(r["occluded"][2:4], [0, 0.5])
        self.assertTrue(np.isnan(r["height_px"][0]))
        self.assertEqual(r["pelvis_offset"].shape, (5, 3))
        self.assertGreater(r["pelvis_offset"][2, 2], 0.5)                          # pelvis above the ankles


class FileTest(unittest.TestCase):
    def reading(self, frames, value):
        d = np.full((frames, 20, 3), np.nan)
        d[1] = value
        return {"directions": d, "height_px": np.full(frames, 80.0), "occluded": np.zeros(frames), "pelvis_offset": np.zeros((frames, 3))}

    def test_written_file_has_the_documented_keys_and_nan_without_reading(self):
        with tempfile.TemporaryDirectory() as tmp:
            mr.write(tmp, ["a", "b"], {"a": self.reading(4, 0.5)}, 4, NAMES, 25, 1480.0)
            data = mr.load(tmp)
        self.assertEqual(set(data), {"ids", "directions", "bones", "height_px", "occluded", "pelvis_offset", "ground", "fps", "start"})
        self.assertEqual(data["directions"].shape, (4, 2, 20, 3))
        self.assertEqual(data["directions"].dtype, np.float32)
        self.assertEqual(list(data["ids"]), ["a", "b"])
        self.assertEqual(list(data["bones"]), NAMES)
        self.assertTrue(np.isnan(data["directions"][:, 1]).all())
        self.assertAlmostEqual(float(data["directions"][1, 0, 0, 0]), 0.5)
        self.assertEqual(float(data["start"]), 1480.0)

    def test_joined_tracks_fill_the_kept_player_from_the_absorbed_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            absorbed = self.reading(4, 0.25)
            absorbed["directions"][[1]] = np.nan
            absorbed["directions"][3] = 0.25
            mr.write(tmp, ["a", "b"], {"a": self.reading(4, 0.5), "b": absorbed}, 4, NAMES, 25, 0.0)
            mr.merge(tmp, [("a", "b", 10)])
            data = mr.load(tmp)
        self.assertAlmostEqual(float(data["directions"][1, 0, 0, 0]), 0.5)        # own reading kept
        self.assertAlmostEqual(float(data["directions"][3, 0, 0, 0]), 0.25)       # filled from the absorbed track

    def test_no_file_gives_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(mr.load(Path(tmp)))
            mr.merge(tmp, [("a", "b", 1)])   # nothing to do, no error


if __name__ == "__main__":
    unittest.main()
