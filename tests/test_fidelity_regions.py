"""One comparison region per lens that shows the scene (tools/scene_reference.regions) and one moment from its regions
(tools/fidelity_moment.merge): players standing in the second lens are measured too."""
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import fidelity_moment  # noqa: E402
import scene_reference as sr  # noqa: E402


def fake_project(cam, lens, points):
    """Left half of the pitch in the left lens, right half in the right lens (each 2048 x 1024, 40 px per metre)."""
    out = []
    for x, y, z in np.asarray(points, float):
        mine = (x < 0) == (lens == "left")
        out.append([1024 + 40 * (x + (25 if x < 0 else -25)), 600 - 40 * z + 5 * y] if mine else [np.nan, np.nan])
    return np.array(out)


def tracks(xs, frames=40):
    t = np.full((frames, len(xs), 3), np.nan)
    for i, x in enumerate(xs):
        t[:, i] = (x, 0.0, 0.0)
    return t


class Regions(unittest.TestCase):
    def test_one_region_per_lens_most_points_first(self):
        with mock.patch.object(sr.veo_camera, "project", fake_project):
            got = sr.regions({}, tracks([-20, -22, -18, 15]), {}, 90)
            first = sr.region({}, tracks([-20, -22, -18, 15]), {}, 90)
        self.assertEqual([g[0] for g in got], [0, 1])
        self.assertEqual(first, got[0])

    def test_a_lens_with_too_few_points_gets_no_region(self):
        t = tracks([-20, -22, 15])
        t[1:, 2] = np.nan                     # the player on the right is seen once only
        with mock.patch.object(sr.veo_camera, "project", fake_project):
            self.assertEqual([g[0] for g in sr.regions({}, t, {}, 90)], [0])


def part(name, players, ball_ok=False, pitch=4.0):
    entry = {"frame": 12, "region": f"crops/0012/{name}.jpg", "players": players,
             "ball": {"status": "measured" if ball_ok else "notMeasurable", "reason": None if ball_ok else "noPose"},
             "pitch": {"deltaE": pitch, "contrastRatio": 1.0, "stripeCorrelation": None}}
    twins = [{"id": p["id"]} for p in players if p["status"] == "measured"]
    crops = [(p["id"], None, None) for p in players if p["status"] == "measured"]
    return {"entry": entry, "twins": twins, "twinPitch": {"deltaE": 0.1}, "_images": {"frame": 12, "name": name, "crops": crops}}


def measured(pid):
    return {"id": pid, "status": "measured", "reason": None}


def missing(pid, reason):
    return {"id": pid, "status": "notMeasurable", "reason": reason}


class Merge(unittest.TestCase):
    def test_each_player_from_the_region_that_measures_them(self):
        left = part("region", [measured("a"), missing("b", "noMask")])
        right = part("region-right", [missing("a", "noPose"), measured("b"), measured("c")], ball_ok=True, pitch=6.0)
        m = fidelity_moment.merge([left, right])
        self.assertEqual([(p["id"], p["status"]) for p in m["entry"]["players"]], [("a", "measured"), ("b", "measured"), ("c", "measured")])
        self.assertEqual(sorted(t["id"] for t in m["twins"]), ["a", "b", "c"])
        self.assertEqual(m["entry"]["ball"]["status"], "measured")
        self.assertEqual(m["entry"]["pitch"]["deltaE"], 5.0)
        self.assertIsNone(m["entry"]["pitch"]["stripeCorrelation"])
        self.assertEqual(m["entry"]["regions"], ["crops/0012/region.jpg", "crops/0012/region-right.jpg"])
        self.assertEqual([[c[0] for c in im["crops"]] for im in m["_images"]], [["a"], ["b", "c"]])

    def test_the_more_telling_reason_wins(self):
        m = fidelity_moment.merge([part("region", [missing("a", "noPose")]), part("region-right", [missing("a", "occluded")])])
        self.assertEqual(m["entry"]["players"][0]["reason"], "occluded")

    def test_one_region_keeps_its_entry(self):
        m = fidelity_moment.merge([part("region", [measured("a")])])
        self.assertEqual(m["entry"]["regions"], ["crops/0012/region.jpg"])
        self.assertEqual(len(m["_images"]), 1)


if __name__ == "__main__":
    unittest.main()
