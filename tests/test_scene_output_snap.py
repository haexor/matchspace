"""scene_output.snap_to_track: joints keep their place on the pitch to the millimetre although the track is rounded to 1 cm (023 US2)."""
import unittest
from array import array

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import scene_output
from synth_poses import MISSING, POSE_SCALE


class SnapTest(unittest.TestCase):
    def test_a_foot_still_on_the_pitch_stays_still_after_rounding(self):
        frames, J = 6, 3
        xy = np.column_stack([0.1 + 0.0123 * np.arange(frames), np.full(frames, 0.004)])[:, None, :]   # one player walking
        foot = np.array([1.0, 0.5])
        rel = np.zeros((frames, 1, J, 3))
        rel[:, 0, 1, :2] = foot - xy[:, 0]
        rel[:, 0, 1, 2] = 0.07
        buf = array("h", np.round(rel / POSE_SCALE).astype(np.int16).ravel().tolist())
        scene_output.snap_to_track(buf, xy, 0.01, J)
        stored = np.frombuffer(buf, dtype=np.int16).reshape(frames, 1, J, 3)
        on_pitch = stored[:, 0, 1, :2] * POSE_SCALE + np.round(xy[:, 0] / 0.01) * 0.01
        np.testing.assert_allclose(on_pitch, np.tile(foot, (frames, 1)), atol=0.0011)
        np.testing.assert_array_equal(stored[:, 0, 1, 2], 70)      # heights stay

    def test_missing_joints_and_absent_players_stay(self):
        buf = array("h", [MISSING] * 6 + [5, 5, 5] * 2)
        xy = np.array([[[0.004, 0.004]], [[np.nan, np.nan]]])
        scene_output.snap_to_track(buf, xy, 0.01, 2)
        stored = np.frombuffer(buf, dtype=np.int16).reshape(2, 1, 2, 3)
        np.testing.assert_array_equal(stored[0, 0, :, :2], MISSING)
        np.testing.assert_array_equal(stored[1, 0], [[5, 5, 5], [5, 5, 5]])


if __name__ == "__main__":
    unittest.main()
