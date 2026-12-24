"""Standard faces and the gate for individual faces (tools/face_standard.py; 019 T066a, T066b)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import face_standard as fs  # noqa: E402

FACES = {"narrow": 0.70, "oval-a": 0.76, "oval-b": 0.765, "round": 0.84}


class Pick(unittest.TestCase):
    def test_nearest_by_head_shape(self):
        out = fs.pick({"a": 0.69, "b": 0.86}, {"a": "own", "b": "own"}, FACES)
        self.assertEqual(out, {"a": "narrow", "b": "round"})

    def test_equally_near_faces_spread_over_the_team(self):
        teams = {"own-1": "own", "own-2": "own", "opp-1": "opponent"}
        out = fs.pick({"own-1": 0.762, "own-2": 0.762, "opp-1": 0.762}, teams, FACES)
        self.assertNotEqual(out["own-1"], out["own-2"])
        self.assertIn(out["opp-1"], ("oval-a", "oval-b"))
        self.assertEqual(out, fs.pick({"own-2": 0.762, "own-1": 0.762, "opp-1": 0.762}, teams, FACES))   # deterministic

    def test_unmeasured_players_spread_over_all_faces(self):
        teams = {f"opp-{i}": "opponent" for i in range(4)}
        out = fs.pick(dict.fromkeys(teams), teams, FACES)
        self.assertEqual(sorted(out.values()), sorted(FACES))          # four players, four different faces
        mixed = fs.pick({"a": 0.84, "b": None}, {"a": "own", "b": "own"}, FACES)
        self.assertEqual(mixed["a"], "round")
        self.assertNotEqual(mixed["b"], "round")                         # the measured player keeps the nearest face


def meta(frames, file="faces/own-6.png"):
    return {"entities": [{"id": "own-6", "kind": "player", "team": "own"}],
            "looks": {"face": {"own-6": {"file": file, "source": "ai-front"}},
                      "faceVideo": {"own-6": {"shape": 0.76, "frames": frames, "source": "video" if frames >= 6 else "default"}}}}


class Gate(unittest.TestCase):
    def test_individual_face_only_with_enough_frames(self):
        self.assertEqual(fs.gate(meta(12), "own-6"), (False, "individual face"))
        use, reason = fs.gate(meta(4), "own-6")
        self.assertTrue(use)
        self.assertIn("4 frontal frames", reason)
        self.assertEqual(fs.gate(meta(12, file=None), "own-6"), (True, "no individual face"))

    def test_a_face_from_a_broadcast_close_up_is_enough_information(self):
        m = meta(0)
        m["looks"]["face"]["own-6"]["source"] = "closeup-video"
        self.assertEqual(fs.gate(m, "own-6"), (False, "individual face"))

    def test_run_writes_face_and_origin(self):
        m = meta(4)
        out = fs.run(m, FACES)
        self.assertEqual(out["own-6"]["face"], "oval-a")
        self.assertTrue(m["looks"]["faceStandard"]["own-6"]["use"])
        self.assertEqual(m["looks"]["origin"]["players"]["own-6"]["faceDetail"], {"origin": "default", "source": "standard-face"})
        m = meta(12)
        fs.run(m, FACES)
        self.assertNotIn("origin", m["looks"])                     # the individual face keeps its own origin

    def test_a_face_measured_later_replaces_the_standard_origin(self):
        m = meta(4)
        fs.run(m, FACES)
        m["looks"]["faceVideo"] = meta(12)["looks"]["faceVideo"]
        self.assertFalse(fs.run(m, FACES)["own-6"]["use"])
        self.assertEqual(m["looks"]["origin"]["players"]["own-6"]["faceDetail"], {"origin": "image-ai", "source": "ai-front"})


if __name__ == "__main__":
    unittest.main()
