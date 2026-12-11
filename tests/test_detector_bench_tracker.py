import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import detector_bench as bench


class ResolveTrackerTest(unittest.TestCase):
    def test_own_resolves_to_the_own_tracker(self):
        import track_players
        self.assertIs(bench.resolve_tracker("own"), track_players.track)

    def test_registered_name_returns_that_callable(self):
        def other(det, cam):
            return ["track"]
        self.assertIs(bench.resolve_tracker("other", {"own": None, "other": other}), other)

    def test_unknown_name_fails_and_lists_the_known_names(self):
        with self.assertRaises(SystemExit) as raised:
            bench.resolve_tracker("nope", {"own": None, "bytetrack": None})
        message = str(raised.exception)
        self.assertIn("nope", message)
        self.assertIn("own", message)
        self.assertIn("bytetrack", message)

    def test_measure_parser_defaults_to_the_own_tracker(self):
        args = bench.build_parser().parse_args(["measure", "d.json", "c.json", "veo", "align.json", "0"])
        self.assertEqual(args.tracker, "own")
        args = bench.build_parser().parse_args(["measure", "d.json", "c.json", "veo", "align.json", "0", "--tracker", "bytetrack"])
        self.assertEqual(args.tracker, "bytetrack")


class ExternalTrackerAdapterTest(unittest.TestCase):
    def test_followed_boxes_become_tracks_in_the_own_result_form(self):
        fps = 10
        rows = [np.array([[1.0 + 0.1 * f, 2.0, 3, 0, 0, 0, 10, 20, 0], [5.0, 5.0, 4, 1, 0, 0, 10, 20, 0]]) for f in range(30)]
        # lens 0: row 0 followed through frame 29 (track 7); lens 1: row 1 only for 3 frames (too short, dropped)
        found = [[[f, 0, 7] for f in range(30)], [[f, 1, 2] for f in range(3)]]
        result = bench.tracks_from_rows(rows, found, fps)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["colour"], 3)
        self.assertEqual(sorted(result[0]["frames"]), list(range(30)))
        self.assertAlmostEqual(result[0]["frames"][5][0], 1.5)      # row with the ground point, as compare_veo reads it ([:2])

    def test_candidate_trackers_are_registered_next_to_the_own_one(self):
        self.assertTrue({"own", "bytetrack", "botsort", "ocsort"} <= set(bench.known_trackers()))


if __name__ == "__main__":
    unittest.main()
