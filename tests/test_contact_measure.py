"""contact_measure: contact events between players of a stored motion (023 T007)."""
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
from tests.test_pose_selfcontact import standing
import contact_measure as cm
from synth_poses import NAMES

I = {n: i for i, n in enumerate(NAMES)}
FPS = 25


def scene(paths):
    """World joints (T, P, 20, 3) of standing players at the given (T, 2) ground paths."""
    T = len(paths[0])
    world = np.stack([standing(T) for _ in paths], axis=1)
    for p, path in enumerate(paths):
        world[:, p, :, :2] += path[:, None, :]
    return world


class EventsTest(unittest.TestCase):
    def test_players_apart_have_no_event(self):
        T = 20
        world = scene([np.zeros((T, 2)), np.tile([2.0, 0.0], (T, 1))])
        self.assertEqual(cm.events(world, ["a", "b"], I, FPS), [])

    def test_a_crossing_is_one_event_with_depth_parts_frames_and_video_time(self):
        T = 40
        b = np.column_stack([np.linspace(2.0, -2.0, T), np.zeros(T)])     # walks through a
        found = cm.events(scene([np.zeros((T, 2)), b]), ["own-1", "opp-2"], I, FPS, start=100.0)
        self.assertEqual(len(found), 1)
        e = found[0]
        self.assertEqual(e["pair"], ["opp-2", "own-1"])
        self.assertGreater(e["depth"], 0.15)
        self.assertEqual(e["frame"], 20 if abs(b[20, 0]) < abs(b[19, 0]) else 19)
        self.assertAlmostEqual(e["videoTime"], 100.0 + e["frame"] / FPS, places=2)
        self.assertGreater(e["frames"], 3)
        self.assertEqual(len(e["parts"]), 2)

    def test_events_are_sorted_deepest_first(self):
        T = 10
        world = scene([np.zeros((T, 2)), np.tile([0.3, 0.0], (T, 1)), np.tile([5.0, 0.0], (T, 1)), np.tile([5.0, 0.1], (T, 1))])
        found = cm.events(world, ["a", "b", "c", "d"], I, FPS)
        self.assertEqual([e["pair"] for e in found], [["c", "d"], ["a", "b"]])
        self.assertGreaterEqual(found[0]["depth"], found[1]["depth"])

    def test_a_pose_without_a_readable_stature_gets_the_reference_radii(self):
        flat = np.zeros((5, 20, 3))
        np.testing.assert_allclose(cm.player_radii(flat, I), [p[3] for p in cm.body_volumes.PARTS])

    def test_summary_takes_the_pipeline_counters(self):
        s = cm.summary([], {"contactLargestShift": 0.08, "contactLargestStep": 0.01})
        self.assertEqual((s["pairs"], s["deepest"], s["shiftLargest"], s["stepLargest"]), (0, 0.0, 0.08, 0.01))


if __name__ == "__main__":
    unittest.main()
