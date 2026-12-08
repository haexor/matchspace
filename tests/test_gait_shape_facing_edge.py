"""gait_shape.face_travel across the walk/jog border (feature 028 T017a): a body read facing away from its travel, speeding up from a
walk into a jog, turns towards the travel over time, not in one frame (the merged scenes turned hips and shoulders 80–180° in one frame
where the pace crossed 2.0 m/s)."""
import unittest

import numpy as np

from tests.test_gait_shape import FPS, walk
from tests.test_gait_shape_plane import facing_off
import gait_shape as gs
from synth_poses import I


def speeding_up(angle, start=1.2, end=3.0, seconds=6.0):
    d, _ = walk(seconds=seconds, speed=(start + end) / 2)
    T = len(d)
    speed = np.linspace(start, end, T)
    pos = np.column_stack([np.zeros(T), -np.cumsum(speed) / FPS])
    z = np.tile([0.0, 0.0, 1.0], (T, 1))
    for k in range(1, d.shape[1]):
        d[:, k] = gs._turn(d[:, k], z, np.full((T, 1), np.radians(angle)))
    return d, pos


def hip_rate(d):
    hips = d[:, I["lHip"]] - d[:, I["rHip"]]
    yaw = np.unwrap(np.arctan2(hips[:, 1], hips[:, 0]))
    return np.degrees(np.abs(np.diff(yaw))) * FPS


class FacingEdgeTest(unittest.TestCase):
    def test_the_turn_towards_the_travel_is_spread_over_time(self):
        d, pos = speeding_up(170.0)
        out, counts = gs.shape(d, pos, FPS, np.zeros(len(d)))
        self.assertGreater(counts["face"], 0)
        self.assertLessEqual(float(hip_rate(out).max()), gs.BODY_TURN + 1e-6)

    def test_a_body_read_turning_is_not_turned_faster_by_the_correction(self):
        d, pos = speeding_up(170.0)
        T = len(d)
        z = np.tile([0.0, 0.0, 1.0], (T, 1))
        read = np.radians(500.0) / FPS * np.arange(T) * (np.arange(T) > T // 2)    # turning 500°/s in the jog half
        read = np.where(np.arange(T) > T // 2, read - read[T // 2 + 1], 0.0)[:, None]
        for k in range(1, d.shape[1]):
            d[:, k] = gs._turn(d[:, k], z, read)
        out, _ = gs.shape(d, pos, FPS, np.zeros(T))
        self.assertLessEqual(float(hip_rate(out).max()), gs.BODY_TURN + 1e-6)

    def test_slow_walking_keeps_its_facing_and_the_jog_faces_its_travel(self):
        d, pos = speeding_up(170.0)
        out, _ = gs.shape(d, pos, FPS, np.zeros(len(d)))
        off = facing_off(out, pos)
        self.assertGreater(float(np.min(off[2 * gs.EASE:30])), 165)           # below 1.6 m/s: walking, as read
        self.assertLess(float(np.max(off[-FPS:-2 * gs.EASE])), gs.FACE_OFF + 1.0)   # near 3 m/s: within the jog's limit

    def test_entering_excluded_frames_leaves_their_pose_unchanged(self):
        d, pos = speeding_up(170.0)
        skip = np.zeros(len(d), bool)
        skip[-12:] = True
        out, _ = gs.shape(d, pos, FPS, np.zeros(len(d)), skip=skip)
        np.testing.assert_array_equal(out[skip], d[skip])
        self.assertLessEqual(float(hip_rate(out).max()), gs.BODY_TURN + 1e-6)


if __name__ == "__main__":
    unittest.main()
