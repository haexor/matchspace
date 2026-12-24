import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import entity_align as ea
import motion_update as mu

FRAMES, JOINTS, MISSING = 6, 2, -32768


def entity(i, team="own"):
    return {"id": i, "kind": "ball" if i == "ball" else "player", **({} if i == "ball" else {"team": team})}


def write(folder: Path, ids, paths, extra=None):
    """A scene folder: each entity's track from paths[id] (x per frame in cm, None = missing); its pose joints hold the x too."""
    folder.mkdir(parents=True, exist_ok=True)
    ents = [entity(i, "opponent" if i.startswith("opponent") else "own") for i in ids]
    tracks = np.full((FRAMES, len(ids), 3), MISSING, np.int16)
    players = [i for i in ids if i != "ball"]
    poses = np.full((FRAMES, len(players), JOINTS, 3), MISSING, np.int16)
    for k, i in enumerate(ids):
        for f, x in enumerate(paths.get(i, [None] * FRAMES)):
            if x is not None:
                tracks[f, k] = (x, 100, 0)
                if i != "ball":
                    poses[f, players.index(i)] = x
    tracks.tofile(folder / "tracks.bin")
    (folder / "poses").mkdir(exist_ok=True)
    poses[:4].tofile(folder / "poses" / "000.bin")
    poses[4:].tofile(folder / "poses" / "001.bin")
    meta = {"frames": FRAMES, "entities": ents, "tracks": {"file": "tracks.bin", "scale": 0.01, "missing": MISSING},
            "poses": {"path": "poses/{chunk}.bin", "chunkFrames": 4, "chunks": 2, "missing": MISSING,
                      "skeleton": {"joints": [{}] * JOINTS}}, **(extra or {})}
    (folder / "meta.json").write_text(json.dumps(meta))
    return meta


WALK = [100, 110, 120, 130, 140, 150]
STAND = [500] * FRAMES
LATE = [None, None, None, 300, 310, 320]


class AlignTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_renames_and_reorders_the_rebuild_to_the_scene(self):
        scene_meta = write(self.root / "scene", ["own-1005", "own-1006", "own-1016", "ball"],
                           {"own-1005": WALK, "own-1006": STAND, "ball": LATE})
        write(self.root / "build", ["own-7", "own-9", "own-1016", "opponent-1016", "ball"],
              {"own-7": STAND, "own-9": [x + 1 for x in WALK], "ball": LATE},
              {"filled": {"own-9": [[0, 1]], "own-7": [[5, 5]]},
               "bodyCollision": {"before": {"players": [{"id": "own-7"}, {"id": "own-9"}]}},
               "spacing": {"pairs": [["own-7", "own-9", 0, 3]]}})
        raw = self.root / "build" / "motion"
        raw.mkdir()
        np.savez_compressed(raw / "raw.npz", ids=np.array(["own-7", "own-9"]), fps=np.float32(25))

        renamed = ea.align(self.root / "build", self.root / "scene", scene_meta)

        self.assertEqual(renamed, {"own-9": "own-1005", "own-7": "own-1006"})
        meta = json.loads((self.root / "build" / "meta.json").read_text())
        self.assertEqual([e["id"] for e in meta["entities"]], ["own-1005", "own-1006", "own-1016", "ball"])
        self.assertEqual(meta["filled"], {"own-1005": [[0, 1]], "own-1006": [[5, 5]]})
        self.assertEqual([p["id"] for p in meta["bodyCollision"]["before"]["players"]], ["own-1006", "own-1005"])
        self.assertEqual(meta["spacing"]["pairs"], [["own-1006", "own-1005", 0, 3]])
        tracks = ea.read_tracks(self.root / "build", meta)
        self.assertEqual(tracks[:, 0, 0].tolist(), [x + 1 for x in WALK])
        self.assertEqual(tracks[:, 1, 0].tolist(), STAND)
        self.assertTrue((tracks[:, 2] == MISSING).all())
        poses = np.concatenate([np.fromfile(self.root / "build" / "poses" / f"{k:03d}.bin", "<i2") for k in range(2)]).reshape(FRAMES, 3, JOINTS, 3)
        self.assertEqual(poses[:, 0, 0, 0].tolist(), [x + 1 for x in WALK])
        self.assertEqual(poses[:, 1, 1, 2].tolist(), STAND)
        self.assertTrue((poses[:, 2] == MISSING).all())
        with np.load(raw / "raw.npz") as z:
            self.assertEqual(z["ids"].tolist(), ["own-1006", "own-1005"])

    def test_fragments_joined_by_the_rebuild_give_their_track_to_the_longest(self):
        scene_meta = write(self.root / "scene", ["own-1", "own-2", "own-3", "ball"],
                           {"own-1": WALK[:2] + [None] * 4, "own-2": [None] * 2 + WALK[2:], "own-3": [None] * 5 + [700]})
        write(self.root / "build", ["own-9", "ball"], {"own-9": WALK})
        ea.align(self.root / "build", self.root / "scene", scene_meta)
        meta = json.loads((self.root / "build" / "meta.json").read_text())
        tracks = ea.read_tracks(self.root / "build", meta)
        self.assertEqual([e["id"] for e in meta["entities"]], ["own-1", "own-2", "own-3", "ball"])
        self.assertTrue((tracks[:, 0] == MISSING).all())        # joined into own-2's track
        self.assertEqual(tracks[:, 1, 0].tolist(), WALK)
        self.assertTrue((tracks[:, 2] == MISSING).all())        # one frame: removed as noise

    def test_the_ball_pairs_wherever_it_flies(self):
        scene_meta = write(self.root / "scene", ["own-1", "ball"], {"own-1": WALK, "ball": STAND})
        write(self.root / "build", ["own-2", "ball"], {"own-2": WALK, "ball": WALK})
        ea.align(self.root / "build", self.root / "scene", scene_meta)
        meta = json.loads((self.root / "build" / "meta.json").read_text())
        self.assertEqual(ea.read_tracks(self.root / "build", meta)[:, 1, 0].tolist(), WALK)

    def test_a_track_without_partner_is_refused(self):
        scene_meta = write(self.root / "scene", ["own-1", "ball"], {"own-1": WALK})
        write(self.root / "build", ["own-1", "ball"], {"own-1": STAND})
        with self.assertRaises(ea.Unpaired):
            ea.align(self.root / "build", self.root / "scene", scene_meta)

    def test_another_team_is_no_partner(self):
        scene_meta = write(self.root / "scene", ["own-1", "ball"], {"own-1": WALK})
        write(self.root / "build", ["opponent-1", "ball"], {"opponent-1": WALK})
        with self.assertRaises(ea.Unpaired):
            ea.align(self.root / "build", self.root / "scene", scene_meta)


class UpdateWithMatchTest(unittest.TestCase):
    def test_motion_update_takes_a_rebuild_with_other_ids_only_when_asked(self):
        with tempfile.TemporaryDirectory() as tmp:
            scene = Path(tmp) / "scene"
            write(scene, ["own-1005", "own-1006", "ball"], {"own-1005": WALK, "own-1006": STAND})
            build = lambda out: write(Path(out), ["own-7", "own-9", "ball"], {"own-7": STAND, "own-9": WALK})   # noqa: E731
            with self.assertRaises(mu.Mismatch):
                mu.update(scene, build, version="abc")
            mu.update(scene, build, version="abc", match_tracks=True)
            meta = json.loads((scene / "meta.json").read_text())
            self.assertEqual([e["id"] for e in meta["entities"]], ["own-1005", "own-1006", "ball"])
            self.assertEqual(ea.read_tracks(scene, meta)[:, 1, 0].tolist(), STAND)


if __name__ == "__main__":
    unittest.main()
