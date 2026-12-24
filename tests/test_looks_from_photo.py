"""Composition of the photos into the tiles of a scene (tools/looks_from_photo.py): head region migration, ear region, part composition, scene output, all players."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import looks_from_photo as lfp
import looks_surface
from photo_mapping import UnusablePhoto


class MigrateLayoutTest(unittest.TestCase):
    def test_old_scene_layout_gets_the_big_head_area(self):
        f = 4
        looks = {"tile": 512, "columns": 2, "segments": [{"name": "torso", "rect": [0, 0, 256, 256], "t": [-0.45, 1.25]}, {"name": "head", "rect": [256, 0, 128, 128], "t": [0.0, 1.0]}]}
        atlas = np.zeros((512, 1024, 3), np.uint8)
        atlas[0:128, 256:384] = (10, 20, 30)           # old head area, player 0
        atlas[0:128, 768:896] = (40, 50, 60)           # player 1
        out, new = lfp.migrate_layout(atlas, looks, f)
        want = next(tuple(v * f for v in rect) for name, rect, _, _ in looks_surface.SEGMENTS if name == "head")
        self.assertEqual(tuple(new["segments"][1]["rect"]), want)
        x, y, w, h = want
        self.assertTrue((out[y + 5, x + 5] == (10, 20, 30)).all())
        self.assertTrue((out[y + 5, 512 + x + 5] == (40, 50, 60)).all())
        again, same = lfp.migrate_layout(out, new, f)
        self.assertIs(same, new)                          # already in the new layout: nothing changes


class EarZoneTest(unittest.TestCase):
    def test_marks_the_texels_in_the_ear_region_that_have_mesh(self):
        px = np.array([0.07, 0.07, 0.055, 0.03, 0.07])
        py = np.array([1.60, 1.80, 1.60, 1.60, 1.60])
        ok = np.array([True, True, True, True, False])
        zone = lfp.ear_zone(px, py, ok, (1, 5))
        self.assertEqual(zone.tolist(), [[True, False, True, False, False]])      # high up, too close to the median plane and without mesh: no ear


class FakeMesh:
    """Mesh whose 16 texels (a 4 × 4 part of an 8 × 8 tile) lie on the front of a thigh, looking at the camera."""
    wear = None

    def rest_points(self, index):
        n = len(index)
        P = np.zeros((n, 3))
        P[:, 0] = np.linspace(-0.2, 0.2, n)
        P[:, 1] = 1.0
        return P, np.tile([0.0, 0.0, 1.0], (n, 1))

    def joints(self):
        return {"neck_01": np.array([0.0, 1.5, 0.0])}


class ComposePartTest(unittest.TestCase):
    SEG = looks_surface.Segment("thigh_l", (0, 0, 4, 4), (0.0, 1.0))

    def fits(self):
        mask = np.zeros((200, 200), bool)
        mask[5:195, 50:150] = True
        fm = {"view": "front", "mask": mask, "bg": np.zeros((200, 200), bool), "y": np.array([0.0, 2.0]), "v": np.array([190.0, 10.0]),
              "u": np.array([100.0, 100.0]), "sx": np.array([100.0, 100.0])}
        return {"front": fm}, {"front": np.full((200, 200, 3), (0, 0, 200), np.float32)}

    def test_part_seen_by_the_photo_takes_its_colour_unchanged(self):
        fits, images = self.fits()
        tile, coverage = lfp.compose_part(self.SEG, FakeMesh(), np.zeros((8, 8, 3), np.uint8), fits, images, None, None, None)
        self.assertEqual(tile.shape, (4, 4, 3))
        self.assertTrue((tile == (0, 0, 200)).all())
        self.assertEqual(coverage, 1.0)

    def test_without_photos_there_is_no_new_tile(self):
        self.assertIsNone(lfp.compose_part(self.SEG, FakeMesh(), np.zeros((8, 8, 3), np.uint8), {}, {}, None, None, None))


class WriteSceneTest(unittest.TestCase):
    def write(self, tmp, fits, images, skin_bgr):
        scene, out_dir = Path(tmp) / "scene", Path(tmp) / "out"
        scene.mkdir()
        (scene / "poses").mkdir()
        (scene / "poses" / "a.json").write_text("{}")
        (scene / "tracks.bin").write_bytes(b"x")
        meta = {"looks": {"players": {"own-5": 3}}}
        J = {"upperarm_l": np.array([0.2, 1.4, 0.0]), "upperarm_r": np.array([-0.2, 1.4, 0.0]), "pelvis": np.array([0.0, 0.9, 0.0])}
        lfp.write_scene(scene, out_dir, meta, np.zeros((16, 16, 3), np.uint8), fits, images, J, 3, "own-5", {"front": Path("x/front.png")}, skin_bgr)
        return out_dir, json.loads((out_dir / "meta.json").read_text())

    def test_copies_the_other_files_and_records_the_photos_and_the_skin(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir, meta = self.write(tmp, {}, {}, np.array([100.0, 150.0, 200.0], np.float32))
            self.assertTrue((out_dir / "looks.png").exists() and (out_dir / "tracks.bin").exists() and (out_dir / "poses" / "a.json").exists())
            self.assertFalse((out_dir / "backs.png").exists())      # no back photo
            self.assertEqual(meta["looks"]["fromPhoto"], {"own-5": {"front": "front.png"}})
            self.assertEqual(meta["looks"]["skin"], {"own-5": [200, 150, 100]})      # RGB
            self.assertTrue(meta["looks"]["faceFromModel"])

    def test_an_older_output_gets_the_files_of_the_scene_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = Path(tmp) / "out"
            (old / "poses").mkdir(parents=True)
            (old / "poses" / "a.json").write_text("old")
            (old / "tracks.bin").write_bytes(b"old")
            self.write(tmp, {}, {}, None)
            self.assertEqual(((old / "tracks.bin").read_bytes(), (old / "poses" / "a.json").read_text()), (b"x", "{}"))

    def test_back_photo_gives_the_back_patch_in_its_cell_of_backs_png(self):
        n = 300
        cols, rows = np.meshgrid(np.arange(n), np.arange(n))
        image = np.stack([cols, rows, np.zeros_like(cols)], axis=-1).astype(np.float32).clip(0, 255)
        back = {"view": "back", "y": np.array([0.0, 2.0]), "v": np.array([250.0, 50.0]), "u": np.array([150.0, 150.0]), "sx": np.array([300.0, 300.0])}
        with tempfile.TemporaryDirectory() as tmp:
            out_dir, meta = self.write(tmp, {"back": back}, {"back": image}, None)
            sheet = cv2.imread(str(out_dir / "backs.png"), cv2.IMREAD_UNCHANGED)
            self.assertEqual(sheet.shape, (lfp.BACK_CELL, lfp.BACK_COLUMNS * lfp.BACK_CELL, 4))
            cell = sheet[:, 3 * lfp.BACK_CELL:4 * lfp.BACK_CELL]
            self.assertTrue((cell[..., 3] == 255).all())
            self.assertEqual(sheet[:, :3 * lfp.BACK_CELL, 3].max(), 0)       # the other cells stay empty
            self.assertEqual(meta["looks"]["backPatch"]["players"], {"own-5": 3})
            self.assertNotIn("skin", meta["looks"])


class AllPlayersTest(unittest.TestCase):
    """looks_from_photo.all_players with main replaced: which failures skip a player."""

    def run_all(self, outcomes):
        with tempfile.TemporaryDirectory() as tmp:
            scene, ai_dir = Path(tmp) / "scene", Path(tmp) / "ai"
            scene.mkdir()
            ai_dir.mkdir()
            (scene / "meta.json").write_text(json.dumps({"looks": {"players": {"own-6": 0, "own-7": 1}}}))
            (ai_dir / "index.json").write_text(json.dumps({p: {"front": {"ok": True}} for p in ("own-6", "own-7")}))
            with mock.patch.object(lfp, "main", side_effect=outcomes) as main, redirect_stdout(io.StringIO()):
                return lfp.all_players(scene, ai_dir, "mesh.pkl", Path(tmp) / "out"), main.call_count

    def test_a_player_with_an_unusable_photo_is_skipped_and_reported(self):
        skipped, calls = self.run_all([UnusablePhoto("front.png: no person found"), None])
        self.assertEqual((skipped, calls), (["own-6"], 2))

    def test_any_other_error_stops_the_run(self):
        with self.assertRaises(ValueError):
            self.run_all([ValueError("bug"), None])


if __name__ == "__main__":
    unittest.main()
