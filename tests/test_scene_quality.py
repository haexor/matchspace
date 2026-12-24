import unittest
from unittest import mock

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import scene_quality as sq




class QualityTest(unittest.TestCase):
    def test_ball_jumps_counts_impossible_steps(self):
        xy = np.zeros((6, 2, 2))
        xy[:, 1] = [[0, 0], [0.4, 0], [0.8, 0], [30.0, 0], [30.4, 0], [30.8, 0]]    # 29 m in one frame at 25 Hz
        self.assertEqual(sq.ball_jumps(xy, 1, 25.0), 1)

    def test_missing_ball_is_not_a_jump(self):
        xy = np.zeros((4, 2, 2))
        xy[:, 1] = [[0, 0], [np.nan, np.nan], [50.0, 0], [50.1, 0]]
        self.assertEqual(sq.ball_jumps(xy, 1, 25.0), 0)

    def test_near_needs_height_and_no_jumps(self):
        class Cam:
            pass
        meta = {"entities": [{"kind": "player"}, {"kind": "ball"}], "fps": 25}
        xy = np.zeros((10, 2, 2))
        orig = sq.pixel_height
        try:
            sq.pixel_height = lambda cam, p: 120.0
            self.assertTrue(sq.quality(meta, xy, Cam())["ok"])
            sq.pixel_height = lambda cam, p: 50.0
            q = sq.quality(meta, xy, Cam())
            self.assertFalse(q["near"])
            self.assertFalse(q["ok"])
            sq.pixel_height = lambda cam, p: 120.0
            xy[5:, 1] = [60.0, 0]
            q = sq.quality(meta, xy, Cam())
            self.assertTrue(q["near"])
            self.assertFalse(q["ok"])
        finally:
            sq.pixel_height = orig

    def test_player_far_from_ball_is_not_measured(self):
        meta = {"entities": [{"kind": "player"}, {"kind": "ball"}], "fps": 25}
        xy = np.zeros((5, 2, 2))
        xy[:, 0] = [20.0, 0]
        orig = sq.pixel_height
        try:
            sq.pixel_height = lambda cam, p: 120.0
            self.assertIsNone(sq.quality(meta, xy, None)["leadHeightPx"])
        finally:
            sq.pixel_height = orig

    def test_no_ball_gives_no_ok(self):
        meta = {"entities": [{"kind": "player"}], "fps": 25}
        self.assertFalse(sq.quality(meta, np.zeros((3, 1, 2)), None)["ok"])

    def test_ball_without_players_gives_no_height(self):
        meta = {"entities": [{"kind": "ball"}], "fps": 25}
        q = sq.quality(meta, np.zeros((3, 1, 2)), None)
        self.assertIsNone(q["leadHeightPx"])
        self.assertFalse(q["ok"])


if __name__ == "__main__":
    unittest.main()


class BroadcastThresholdTest(unittest.TestCase):
    def test_broadcast_clip_has_its_own_threshold(self):
        meta = {"entities": [{"kind": "player"}, {"kind": "ball"}], "fps": 25}
        xy = np.zeros((10, 2, 2))
        cam = {"kind": "broadcast", "fps": 25, "frames": [{}] * 10}
        orig = sq.pixel_height
        try:
            sq.pixel_height = lambda cam, p: 62.0
            with mock.patch.object(sq.frame_camera, "of", lambda cam, f: cam):
                q = sq.quality(meta, xy, cam)
            self.assertEqual(q["minPx"], sq.NEAR_PX_BROADCAST)
            self.assertTrue(q["ok"])
            q = sq.quality(meta, xy, {"lensSize": [2048, 1536]})
            self.assertEqual(q["minPx"], sq.NEAR_PX)
            self.assertFalse(q["ok"])
        finally:
            sq.pixel_height = orig
