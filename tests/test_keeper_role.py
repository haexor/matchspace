"""Players in a kit of their own from the shirt colour in the video (tools/keeper_role.py)."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import keeper_role as kr  # noqa: E402

GREEN, BLACK, RED = (48.0, -41.0, 30.0), (20.0, 0.0, 0.0), (38.0, 60.0, 42.0)


def frames(lab, n=20, noise=1.0, seed=0):
    rng = np.random.default_rng(seed)
    return {"shirt": list(np.asarray(lab) + rng.normal(0, noise, (n, 3))), "shorts": [], "socks": []}


class OwnKits(unittest.TestCase):
    def test_a_shirt_far_from_every_team_is_a_kit_of_its_own(self):
        colours = {f"g{i}": frames(GREEN, seed=i) for i in range(5)} | {"k": frames(BLACK), "x": frames(BLACK, seed=7)}
        colours |= {f"r{i}": frames(RED, seed=10 + i) for i in range(4)}
        teams = {p: ("own" if p[0] == "r" else "opponent") for p in colours}
        out = kr.own_kits(colours, teams)
        self.assertEqual(sorted(p for p, v in out.items() if v["ownKit"]), ["k", "x"])

    def test_a_shirt_of_the_other_team_is_no_own_kit(self):
        colours = {f"g{i}": frames(GREEN, seed=i) for i in range(4)} | {f"r{i}": frames(RED, seed=10 + i) for i in range(4)}
        teams = {p: ("own" if p[0] == "r" else "opponent") for p in colours} | {"g0": "own"}    # g0 wrongly in the red team
        self.assertFalse(kr.own_kits(colours, teams)["g0"]["ownKit"])

    def test_too_few_frames(self):
        colours = {f"g{i}": frames(GREEN, seed=i) for i in range(4)} | {"k": frames(BLACK, n=kr.MIN_FRAMES - 1)}
        self.assertNotIn("k", kr.own_kits(colours, dict.fromkeys(colours, "t")))


class Parts(unittest.TestCase):
    def person(self):
        lab = np.zeros((80, 40, 3))
        lab[10:40] = GREEN                 # shirt
        lab[40:52] = BLACK                 # shorts
        lab[52:80] = RED                   # legs and socks
        mask = np.zeros((80, 40), bool)
        mask[5:78, 8:32] = True
        kp = np.zeros((17, 3))
        kp[5], kp[6], kp[11], kp[12] = (12, 10, 0.9), (28, 10, 0.9), (14, 40, 0.9), (26, 40, 0.9)
        kp[13], kp[14], kp[15], kp[16] = (14, 58, 0.9), (26, 58, 0.9), (14, 76, 0.9), (26, 76, 0.9)
        return lab, mask, kp

    def test_shirt_shorts_socks(self):
        got = kr.part_colours(*self.person())
        np.testing.assert_allclose(got["shirt"], GREEN)
        np.testing.assert_allclose(got["shorts"], BLACK)
        np.testing.assert_allclose(got["socks"], RED)

    def test_missing_keypoints_leave_the_part_out(self):
        lab, mask, kp = self.person()
        kp[13:, 2] = 0.1
        self.assertEqual(set(kr.part_colours(lab, mask, kp)), {"shirt"})

    def test_hex_and_unseen_parts(self):
        kit = kr.kit_of({"shirt": [np.array([0.0, 0.0, 0.0])] * 3, "shorts": [np.array([100.0, 0.0, 0.0])], "socks": []})
        self.assertEqual(kit, {"shirt": "#000000", "shorts": "#ffffff", "socks": "#000000"})

    def test_roles(self):
        e = {"id": "a", "role": "goalkeeper"}
        self.assertTrue(kr.set_role(e, 0.0))
        self.assertNotIn("role", e)
        e = {"id": "b"}
        self.assertFalse(kr.set_role(e, 0.9))
        self.assertEqual(e["role"], "goalkeeper")
        e = {"id": "c", "role": "captain"}
        self.assertFalse(kr.set_role(e, 0.0))
        self.assertEqual(e["role"], "captain")

    def test_a_removed_goalkeeper_loses_the_track_name_too(self):
        e = {"id": "own-1001", "role": "goalkeeper", "label": "GK"}
        kr.set_role(e, 0.0, {"T1", "GK", None})
        self.assertEqual(e["label"], "T2")
        e = {"id": "own-1", "role": "goalkeeper", "number": 1}
        kr.set_role(e, 0.0)
        self.assertNotIn("label", e)

    def test_on_pitch_share(self):
        xy = np.array([[0.0, 0.0], [0.0, 30.0], [np.nan, np.nan], [40.0, 0.0]])
        self.assertAlmostEqual(kr.on_pitch_share(xy, {"length": 90.0, "width": 55.0}), 2 / 3)


if __name__ == "__main__":
    unittest.main()
