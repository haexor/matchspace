import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import broadcast_candidates as bc


def person(x=100.0, facing="front", height=80.0):
    """17 keypoints of a standing person, feet at y = 200, seen from the front, back or a side."""
    kp = np.zeros((17, 3))
    kp[:, 2] = 0.9
    top = 200 - height * (1 - bc.HEAD_TOP)
    kp[:, :2] = [x, top + 40]   # elbows, wrists and knees inside the body
    kp[:5, :2] = [x, top]
    half = {"front": 8.0, "back": -8.0, "left": 0.5, "right": 0.5}[facing]
    kp[bc.L_SHOULDER, :2] = [x + half, top + 12]
    kp[bc.R_SHOULDER, :2] = [x - half, top + 12]
    kp[bc.L_HIP, :2] = [x + half / 2, top + 36]
    kp[bc.R_HIP, :2] = [x - half / 2, top + 36]
    kp[bc.L_ANKLE, :2] = [x + 4, 200]
    kp[bc.R_ANKLE, :2] = [x - 4, 200]
    kp[bc.NOSE, 0] = x + {"left": -3.0, "right": 3.0}.get(facing, 0.0)
    return kp


class FacingTest(unittest.TestCase):
    def test_sides_from_shoulders_and_nose(self):
        for side in bc.VIEWS:
            self.assertEqual(bc.facing(person(facing=side))[0], side)

    def test_half_turned_is_no_view(self):
        kp = person()
        kp[bc.L_SHOULDER, 0], kp[bc.R_SHOULDER, 0] = 104.0, 98.0   # offset between side and front
        self.assertIsNone(bc.facing(kp))

    def test_unsure_shoulders_give_nothing(self):
        kp = person()
        kp[bc.L_SHOULDER, 2] = 0.1
        self.assertIsNone(bc.facing(kp))


class BoxTest(unittest.TestCase):
    def test_box_reaches_above_the_head(self):
        box, height = bc.body_box(person(height=80.0))
        self.assertAlmostEqual(height, 80.0)
        self.assertAlmostEqual(box[3], 200.0)

    def test_without_feet_no_box(self):
        kp = person()
        kp[[bc.L_ANKLE, bc.R_ANKLE], 2] = 0.0
        self.assertIsNone(bc.body_box(kp))

    def test_own_box_is_not_cover(self):
        box = np.array([90.0, 120.0, 110.0, 200.0])
        others, own = bc.others_of(box, [[89.0, 121.0, 111.0, 201.0], [300.0, 120.0, 320.0, 200.0]])
        self.assertEqual(own, [89.0, 121.0, 111.0, 201.0])
        self.assertEqual(bc.overlap(box, others), 0.0)

    def test_crowded_on_the_pitch(self):
        xy = np.array([[[0.0, 0.0], [0.6, 0.0], [5.0, 5.0]]])
        self.assertTrue(bc.crowded(xy, 0, 0))
        self.assertFalse(bc.crowded(xy, 2, 0))


class CandidatesTest(unittest.TestCase):
    def players(self, sides, height=80.0):
        kp = np.stack([person(facing=s, height=height) for s in sides]).astype(np.float32)
        return {"p.kp": kp, "p.down": np.zeros(len(sides), bool)}

    def test_each_side_found_and_small_ones_dropped(self):
        players = self.players(["front", "back", "left", "right"])
        out = bc.candidates(players, ["p"], [[] for _ in range(4)])
        self.assertEqual({v: [c[1] for c in out["p"][v]] for v in bc.VIEWS}, {"back": [1], "front": [0], "left": [2], "right": [3]})
        small = bc.candidates(self.players(["front"], height=30.0), ["p"], [[]])
        self.assertEqual(small["p"]["front"], [])

    def test_a_head_cut_off_by_the_picture_edge_is_no_view(self):
        players = self.players(["front"])
        players["p.kp"][0, :, 1] -= bc.body_box(players["p.kp"][0])[0][1] + 5.0   # the face points stay inside, the top of the head not
        self.assertEqual(bc.candidates(players, ["p"], [[]])["p"]["front"], [])

    def test_covered_and_hugging_frames_are_dropped(self):
        players = self.players(["front", "front", "front"])
        people = [[[60.0, 120.0, 140.0, 200.0]],             # own box twice as wide as the body: two people in it
                  [[85.0, 150.0, 115.0, 205.0], [95.0, 160.0, 130.0, 200.0]],   # another person in front of him
                  []]
        out = bc.candidates(players, ["p"], people)
        self.assertEqual([c[1] for c in out["p"]["front"]], [2])
        xy = np.array([[[0.0, 0.0]], [[0.0, 0.0]], [[0.0, 0.0]]])
        xy = np.concatenate([xy, xy + [0.5, 0.0]], axis=1)      # a second player half a metre away in every frame
        self.assertEqual(bc.candidates(players, ["p"], [[] for _ in range(3)], xy, {"p": 0})["p"]["front"], [])


class CloseupRefsTest(unittest.TestCase):
    def test_only_confirmed_links_of_the_scene(self):
        closeups = {"items": [{"id": "a", "face": {"crop": "a-face.png", "frontal": 0.9, "widthPx": 150}, "back": None},
                              {"id": "b", "face": {"crop": "b-face.png", "frontal": 0.5, "widthPx": 200},
                               "back": {"crop": "b-back.png", "sharpness": 300.0}}],
                    "links": [{"scene": "s", "player": "own-6", "items": ["a", "b"], "number": 6, "name": "X", "confirmed": True},
                              {"scene": "s", "player": "own-7", "items": ["b"], "confirmed": False},
                              {"scene": "t", "player": "own-8", "items": ["a"], "confirmed": True}]}
        refs = bc.closeup_refs(closeups, "s")
        self.assertEqual(list(refs), ["own-6"])
        self.assertEqual(refs["own-6"], {"face": "a-face.png", "back": "b-back.png", "number": 6, "name": "X"})


if __name__ == "__main__":
    unittest.main()
