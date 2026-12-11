import unittest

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


if __name__ == "__main__":
    unittest.main()
