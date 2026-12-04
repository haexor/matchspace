import unittest

from tests import helpers  # noqa: F401  (makes tools/ importable)
import viewer_cloth as vc


def region(swing=0.0, settle=None, p95=0.0, mx=0.0, stretch=0.0):
    return {"swing": {"p50": swing, "p95": swing}, "settle": {"p50": settle}, "distance": {"p95": p95, "max": mx},
            "stretch": {"p95": stretch, "max": stretch}}


def run(shorts_frames=0, beyond=0, swing=0.0):
    return {
        "frames": 250, "failedChunks": [], "seconds": 12,
        "players": [{"id": "own-6", "preset": "youth-14-male", "simulated": 0, "frames": 250, "incomplete": False,
                     "regions": {"hem": region(swing, 0.4, swing, swing)}}],
        "checks": {"own-6": {"frames": 50, "incomplete": False,
                             "shortsInShirt": {"frames": shorts_frames, "deepest": 0.004 if shorts_frames else 0.0},
                             "bodyThrough": {"frames": 1, "deepest": 0.003, "garments": {"Garment_boots": 1}}}},
        "limits": {"beyondMaxDistance": beyond, "stretchOverLimit": 0, "missingGarments": 0},
        "cost": {"stepMs": {"p50": 0.0, "p95": 0.0}, "perPlayerMs": 0.0},
    }


class Query(unittest.TestCase):
    def test_each_run_switches_cloth_and_keeps_the_extra_parameters(self):
        self.assertEqual(vc.cloth_query("off"), "check=1&fx=0&cloth=0")
        self.assertEqual(vc.cloth_query("on", "&quality=high"), "check=1&fx=0&cloth=1&quality=high")


class Exit(unittest.TestCase):
    def test_passes_when_cloth_on_keeps_the_shorts_under_the_shirt_and_the_limits(self):
        self.assertEqual(vc.cloth_exit({"runs": {"off": run(shorts_frames=2), "on": run(swing=0.02)}}), 0)

    def test_fails_on_shorts_through_the_shirt_or_a_broken_limit_with_cloth_on(self):
        self.assertEqual(vc.cloth_exit({"runs": {"off": run(), "on": run(shorts_frames=1)}}), 1)
        self.assertEqual(vc.cloth_exit({"runs": {"off": run(), "on": run(beyond=3)}}), 1)

    def test_is_incomplete_without_the_run_with_cloth_on(self):
        self.assertEqual(vc.cloth_exit({"runs": {"off": run()}}), 3)

    def test_is_incomplete_when_no_player_or_checked_frame_was_measured(self):
        empty = run()
        empty["players"] = []
        self.assertEqual(vc.cloth_exit({"runs": {"on": empty}}), 3)
        no_frames = run()
        no_frames["players"][0]["frames"] = 0
        self.assertEqual(vc.cloth_exit({"runs": {"on": no_frames}}), 3)

    def test_is_incomplete_when_pose_chunks_or_the_garment_check_are_incomplete(self):
        missing = run()
        missing["failedChunks"] = [2]
        self.assertEqual(vc.cloth_exit({"runs": {"on": missing}}), 3)
        missing = run()
        missing["checks"]["own-6"]["incomplete"] = True
        self.assertEqual(vc.cloth_exit({"runs": {"on": missing}}), 3)


class Lines(unittest.TestCase):
    def test_shows_both_runs_side_by_side_per_player_and_region(self):
        lines = vc.cloth_lines({"runs": {"off": run(shorts_frames=2), "on": run(swing=0.025)}})
        hem = next(line for line in lines if "own-6" in line and "off" in line)
        self.assertIn("|  on", hem)
        self.assertIn("  2.5", hem)
        checks = lines[lines.index("  checks:") + 1]
        self.assertIn(" 2  4.0", checks)
        self.assertTrue(lines[-1].startswith("verdict: pass"))


if __name__ == "__main__":
    unittest.main()
