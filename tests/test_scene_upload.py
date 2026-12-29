import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tests import helpers  # noqa: F401  (makes tools/ importable)
import scene_service
import scene_upload as upload

TEAM = "11111111-2222-3333-4444-555555555555"


@unittest.skipUnless(shutil.which("rsync"), "needs rsync")
class Upload(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.data, self.built = root / "server", root / "work" / "web"
        for name in ("games", "scenes"):
            (self.data / name).mkdir(parents=True)
        self.built.mkdir(parents=True)
        (self.built / "scene.json").write_text("{}")
        (root / "figure.bin").write_bytes(b"figure")
        (self.built / "p1.bin").symlink_to(root / "figure.bin")
        (self.built / "fidelity").mkdir()
        (self.built / "fidelity" / "crop.jpg").write_bytes(b"a child")
        self.scene = root / "nah-1466"
        self.scene.symlink_to(self.built, target_is_directory=True)

    def send(self, *extra, scene=None, team=TEAM, opponent="SV Gäste 04"):
        return upload.main([str(scene or self.scene), "--team", team, "--opponent", opponent, "--date", "2026-11-01", "--minute", "14",
                            "--to", str(self.data), *extra])

    def games(self):
        return scene_service.games_of(self.data, TEAM)

    def test_the_service_lists_the_game_and_has_the_files(self):
        self.assertEqual(self.send(), 0)
        (game,) = self.games().values()
        self.assertEqual(game, {"opponentName": "SV Gäste 04", "playedOn": "2026-11-01", "scenes": [{"id": "nah-1466", "matchMinute": 14, "title": None}]})
        copied = self.data / "scenes" / "nah-1466"
        self.assertFalse((copied / "p1.bin").is_symlink())
        self.assertEqual((copied / "p1.bin").read_bytes(), b"figure")

    def test_nothing_but_the_files_of_the_page_leaves_the_computer(self):
        self.send()
        self.assertEqual(sorted(path.name for path in (self.data / "scenes" / "nah-1466").iterdir()), ["p1.bin", "scene.json"])

    def test_a_second_scene_joins_the_game_and_a_repeated_one_replaces_itself(self):
        self.send()
        other = self.built.parent / "fern-20"
        shutil.copytree(self.built, other)
        self.send(scene=other)
        self.send("--title", "Das 1:0")
        (game,) = self.games().values()
        self.assertEqual([(scene["id"], scene["title"]) for scene in game["scenes"]], [("fern-20", None), ("nah-1466", "Das 1:0")])

    def test_a_game_of_another_team_is_not_touched(self):
        self.send("--game", "g1")
        before = (self.data / "games" / "g1.json").read_text()
        with self.assertRaises(SystemExit):
            self.send("--game", "g1", team="99999999-2222-3333-4444-555555555555")
        self.assertEqual((self.data / "games" / "g1.json").read_text(), before)

    def test_what_the_service_could_not_show_is_refused_before_anything_is_copied(self):
        for extra in (["--date", "1.11.2026"], ["--team", "herren"], ["--game", "../x"]):
            with self.assertRaises(SystemExit, msg=extra):
                self.send(*extra)
        (self.built / "scene.json").unlink()
        with self.assertRaises(SystemExit):
            self.send()
        self.assertEqual(list((self.data / "scenes").iterdir()), [])
        self.assertEqual(json.dumps(self.games()), "{}")


if __name__ == "__main__":
    unittest.main()
