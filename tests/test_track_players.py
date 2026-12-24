"""Own player tracking (tools/track_players.py) on a made-up broadcast camera: two players side by side stay two tracks."""
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
from tests.test_views import broadcast
import frame_camera
import track_players as tp
import veo_camera

FRAMES = 60


def box_at(cam, ground, colour, height=60.0):
    """A person box whose foot point lies on `ground` (x, y in metres)."""
    u, v = veo_camera.project(cam, "main", [[ground[0], ground[1], 0.0]])[0]
    return [u - 12.0, v - height, u + 12.0, v, 0.9, colour]


def detections(paths, colour=1):
    """det.json of a still broadcast camera; paths: per person a function frame -> ground point (or None: not seen)."""
    cam = broadcast([([0.0, 0.0, 0.0], 1500.0)] * FRAMES)
    frames = []
    for f in range(FRAMES):
        view = frame_camera.at(cam, f)
        frames.append({"frame": f, "main": [box_at(view, p(f), colour) for p in paths if p(f) is not None]})
    return {"kind": "broadcast", "fps": 25.0, "lensSize": [1280, 720], "frames": frames}, cam


class SideBySideTest(unittest.TestCase):
    def test_two_players_running_side_by_side_stay_two_tracks(self):
        walk = lambda dy: (lambda f: (-5.0 + 0.2 * f, dy))      # noqa: E731
        det, cam = detections([walk(0.0), walk(0.4)])
        tracks = tp.track(det, cam)
        self.assertEqual(len(tracks), 2)
        self.assertTrue(all(len(t["frames"]) >= FRAMES - 2 for t in tracks))

    def test_a_long_track_that_meets_another_player_is_kept(self):
        # one player is hidden behind the other at the end: no box of his own there, yet the 2 s before are his
        a = lambda f: (0.0, 0.0)                                                        # noqa: E731
        b = lambda f: (0.0, 5.0 - 0.1 * f) if f < 45 else None                         # noqa: E731
        det, cam = detections([a, b])
        self.assertEqual(sorted(len(t["frames"]) for t in tp.track(det, cam)), [45, FRAMES])

    def test_a_track_left_without_boxes_beside_another_is_absorbed(self):
        # two players meet; from then on one box covers both, and the track without a box coasts beside the other: one person for the
        # tracker, the coasting one joins the older track instead of ending as a piece of its own
        a = lambda f: (0.1 * f, 0.0)                                                    # noqa: E731
        b = lambda f: (0.1 * f, 3.0 - 0.15 * f) if f < 20 else None                    # noqa: E731
        det, cam = detections([a, b])
        self.assertEqual(len(tp.track(det, cam)), 1)

if __name__ == "__main__":
    unittest.main()
