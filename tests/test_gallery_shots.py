"""The shot list of the inventory gallery (feature 031, task T012): coverage of distances, scenes, teams and roles, and a shot list the pair renderer accepts."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import blind_pairs as bp  # noqa: E402

spec = importlib.util.spec_from_file_location("gallery", ROOT / "specs" / "031-figure-and-face-quality" / "gallery.py")
gallery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gallery)


class GalleryShots(unittest.TestCase):
    def setUp(self):
        self.shots = gallery.build_shots()

    def test_the_pair_renderer_accepts_the_shot_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "shots.json"
            path.write_text(json.dumps({"shots": self.shots}))
            self.assertEqual(len(bp.read_shots(path)), len(self.shots))

    def test_every_distance_is_covered_for_every_player_in_both_scenes(self):
        for scene, (_, _, players) in gallery.SCENES.items():
            for player in players:
                got = {s["distance"] for s in self.shots if s["scene"] == scene and s["player"] == player}
                self.assertEqual(got, set(gallery.DISTANCES), f"{scene} {player}")
        self.assertEqual({s["scene"] for s in self.shots}, set(gallery.SCENES))

    def test_moving_and_neutral_poses_both_appear_and_faces_are_close_page_shots(self):
        self.assertEqual({s["pose"] for s in self.shots}, {"moving", "neutral"})
        for s in self.shots:
            if s["distance"].startswith("D3"):
                self.assertEqual(s["page"], "player")
                self.assertIn("cam=1.32,0.5,", s["query"])
                self.assertEqual(s["crop"], [0, 96, 1200, 704])
            if s["distance"] in ("D0", "D1", "D2"):
                self.assertNotIn("page", s)

    def test_names_are_unique_and_carry_scene_player_and_distance(self):
        names = [s["name"] for s in self.shots]
        self.assertEqual(len(names), len(set(names)))
        for s in self.shots:
            self.assertTrue(s["name"].endswith(f"-{s['player']}-{s['distance']}"))

    def test_players_exist_in_the_scene_data_cover_both_teams_and_goalkeepers(self):
        for scene, (_, _, players) in gallery.SCENES.items():
            meta = ROOT / "web" / "data" / scene / "meta.json"
            if not meta.exists():
                self.skipTest(f"no scene data for {scene} in this checkout")
            entities = {e["id"]: e for e in json.loads(meta.read_text())["entities"]}
            self.assertTrue(set(players) <= set(entities), f"{scene}: {set(players) - set(entities)}")
            self.assertEqual({entities[p]["team"] for p in players}, {"own", "opponent"})
            self.assertTrue(any(entities[p].get("role") == "goalkeeper" for p in players), scene)


if __name__ == "__main__":
    unittest.main()
