"""Importing a kit sheet records its origin and keeps the measured number print (tools/kit_sheet.py to_scene; 019 T045)."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit_sheet  # noqa: E402
import test_kit_sheet  # noqa: E402  (module import: its tests are not collected twice)


class Import(unittest.TestCase):
    def test_origins_and_number_print(self):
        number = {"colour": "#f0f0f0", "centre": 0.45, "height": 0.33, "frames": 12, "source": "video"}
        meta = {"teams": {}, "entities": [{"id": "own-6", "kind": "player", "team": "own"},
                                          {"id": "opponent-1002", "kind": "player", "team": "own", "role": "goalkeeper", "kit": {"shirt": "#000000"}},
                                          {"id": "opponent-7", "kind": "player", "team": "opponent"}],
                "looks": {"kit": {"teams": {"own": {"file": "kit/old.png", "number": number}}}}}
        with tempfile.TemporaryDirectory() as tmp:
            scene = Path(tmp) / "scene"
            scene.mkdir()
            (scene / "meta.json").write_text(json.dumps(meta))
            sheet = Path(tmp) / "own_kit.png"
            cv2.imwrite(str(sheet), test_kit_sheet.ToSceneTest.sheet_with_sleeves(None))
            with contextlib.redirect_stdout(io.StringIO()):
                kit_sheet.to_scene(sheet, scene, "own")
            m = json.loads((scene / "meta.json").read_text())
        team = m["looks"]["kit"]["teams"]["own"]
        self.assertEqual(team["file"], "kit/own.png")
        self.assertEqual(team["number"], number)
        players = m["looks"]["origin"]["players"]
        self.assertEqual({a: players["own-6"][a]["origin"] for a in ("shirt", "shorts", "socks", "sleeves")},
                         dict.fromkeys(("shirt", "shorts", "socks", "sleeves"), "image-ai"))
        self.assertEqual(players["own-6"]["shirt"]["source"], "kit-sheet")
        self.assertNotIn("opponent-1002", players)
        self.assertNotIn("opponent-7", players)


if __name__ == "__main__":
    unittest.main()
