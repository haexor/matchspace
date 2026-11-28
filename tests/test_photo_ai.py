"""Image AI integration (tools/photo_ai.py, photo_ai_bench.py), team detection (team_detect.py) and mapping of the photos onto the avatar (looks_from_photo.py)."""
import argparse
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
import photo_ai
import photo_ai_bench as bench
import team_detect

TEAM = {"shirt": "green", "shorts": "white", "socks": "white", "backText": [], "extra": "black long undershirt sleeves"}


def case(view, number):
    return {"id": f"x-{view}", "player": "x", "team": "t", "view": view, "number": number}


class PromptTest(unittest.TestCase):
    def test_unknown_number_without_text_gives_plain_back(self):
        p = bench.prompt_for(case("back", "?"), TEAM)
        self.assertIn("completely plain", p)
        self.assertNotIn("player number", p)

    def test_known_number_and_text(self):
        p = bench.prompt_for(case("back", "7"), dict(TEAM, backText=["SV Test"]))
        self.assertIn('"7"', p)
        self.assertIn('"SV Test"', p)

    def test_known_number_without_text_adds_no_lettering(self):
        p = bench.prompt_for(case("back", "7"), TEAM)
        self.assertIn('"7"', p)
        self.assertNotIn("above it", p)

    def test_front_is_plain_by_default(self):
        self.assertIn("completely plain", bench.prompt_for(case("front", "7"), TEAM))
        self.assertIn("a crest", bench.prompt_for(case("front", "7"), dict(TEAM, front="a crest")))


class PlanTest(unittest.TestCase):
    def test_number_of(self):
        self.assertEqual(photo_ai.number_of("own-6"), "6")
        self.assertEqual(photo_ai.number_of("opponent-15"), "15")
        self.assertEqual(photo_ai.number_of("opponent-1001"), "?")     # IDs from 1000 on are not shirt numbers

    def make(self, folder):
        d = Path(folder)
        (d / "own-6").mkdir(parents=True)
        cv2.imwrite(str(d / "own-6" / "back.png"), np.full((60, 30, 3), 90, np.uint8))
        (d / "index.json").write_text(json.dumps({"own-6": {"team": "own", "views": {"back": {}}}}))
        return d

    def test_jobs_digest_changes_with_input_and_prompt_and_cache_hits(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.make(tmp)
            jobs = photo_ai.jobs(d, {"own": TEAM}, ("back", "front"), set())
            self.assertEqual([j["case"]["id"] for j in jobs], ["own-6-back"])       # front: no crop
            again = photo_ai.jobs(d, {"own": TEAM}, ("back",), set())
            self.assertEqual(jobs[0]["digest"], again[0]["digest"])
            other = photo_ai.jobs(d, {"own": dict(TEAM, backText=["FC X"])}, ("back",), set())
            self.assertNotEqual(jobs[0]["digest"], other[0]["digest"])
            out = Path(tmp) / "ai"
            (out / "own-6").mkdir(parents=True)
            (out / "own-6" / "back.png").write_bytes(b"x")
            index = {"own-6": {"back": {"ok": True, "model": photo_ai.MODEL, "digest": jobs[0]["digest"]}}}
            self.assertTrue(photo_ai.cached(index, jobs[0], photo_ai.MODEL, out))
            fallback_index = {"own-6": {"back": dict(index["own-6"]["back"], model=photo_ai.FALLBACK)}}
            self.assertTrue(photo_ai.cached(fallback_index, jobs[0], (photo_ai.MODEL, photo_ai.FALLBACK), out))
            self.assertFalse(photo_ai.cached(fallback_index, jobs[0], photo_ai.MODEL, out))
            self.assertFalse(photo_ai.cached(index, other[0], photo_ai.MODEL, out))
            self.assertFalse(photo_ai.cached(index, jobs[0], "other/model", out))

    def test_front_gets_back_as_reference_once_it_exists(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.make(tmp)
            cv2.imwrite(str(d / "own-6" / "front.png"), np.full((60, 30, 3), 120, np.uint8))
            index = json.loads((d / "index.json").read_text())
            index["own-6"]["views"]["front"] = {}
            (d / "index.json").write_text(json.dumps(index))
            out = Path(tmp) / "ai"
            front = lambda: [j for j in photo_ai.jobs(d, {"own": TEAM}, ("back", "front"), set(), out) if j["case"]["view"] == "front"][0]   # noqa: E731
            self.assertEqual(front()["refs"], [])
            (out / "own-6").mkdir(parents=True)
            (out / "own-6" / "back.png").write_bytes(cv2.imencode(".png", np.zeros((8, 8, 3), np.uint8))[1].tobytes())
            self.assertEqual(len(front()["refs"]), 1)
            self.assertIn("Image 2", front()["prompt"])

    def test_side_view_gets_front_and_back_as_references_and_a_facing_direction(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.make(tmp)
            for v in ("front", "left"):
                cv2.imwrite(str(d / "own-6" / f"{v}.png"), np.full((60, 30, 3), 120, np.uint8))
            index = json.loads((d / "index.json").read_text())
            index["own-6"]["views"].update({"front": {}, "left": {}})
            (d / "index.json").write_text(json.dumps(index))
            out = Path(tmp) / "ai"
            (out / "own-6").mkdir(parents=True)
            for v in ("front", "back"):
                (out / "own-6" / f"{v}.png").write_bytes(cv2.imencode(".png", np.zeros((8, 8, 3), np.uint8))[1].tobytes())
            side = [j for j in photo_ai.jobs(d, {"own": TEAM}, ("left",), set(), out)][0]
            self.assertEqual([r.name for r in side["refs"]], ["front.png", "back.png"])
            self.assertIn("Image 2 shows the same player from the front", side["prompt"])
            self.assertIn("Image 3 shows the same player from behind", side["prompt"])
            self.assertIn("toward the left edge", side["prompt"])

    def test_plan_returns_new_jobs_and_views_without_a_crop_and_prints_the_price(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.make(Path(tmp) / "cand")
            (Path(tmp) / "teams.json").write_text(json.dumps({"own": TEAM}))
            ledger = Path(tmp) / "costs.jsonl"
            ledger.write_text("\n".join(json.dumps({"kind": "image", "model": "m/x", "source": "openrouter", "cost": c}) for c in (0.04, 0.06)))
            args = argparse.Namespace(candidates=str(d), teams=str(Path(tmp) / "teams.json"), output=None, views="back,front", players=None, model="m/x", fallback="")
            out = io.StringIO()
            with mock.patch.object(photo_ai, "BENCH_LEDGER", ledger), redirect_stdout(out):
                new, gen = photo_ai.cmd_plan(args)
            self.assertEqual(([j["case"]["id"] for j in new], gen), (["own-6-back"], 1))     # the front is generated from the back
            self.assertIn("Price m/x: avg 0.050, 0.040–0.060 USD per image", out.getvalue())
            self.assertIn("New: avg 0.12 USD", out.getvalue())     # (1 new + 1 generated) * 0.05 * 1.25
            self.assertIn("Without a crop: 1 views are generated", out.getvalue())


class TeamDetectTest(unittest.TestCase):
    def test_colour_names_from_hue_and_saturation(self):
        for rgb, name in (((200, 30, 40), "red"), ((110, 0, 0), "red"), ((20, 130, 40), "green"), ((111, 142, 170), "white"), ((10, 10, 10), "black"), ((110, 110, 110), "grey")):
            self.assertEqual(team_detect.colour_name(np.array(rgb[::-1], float)), name, rgb)


class PhotoMappingTest(unittest.TestCase):
    def test_arm_is_rotated_from_t_pose_into_the_photo_arm(self):
        # left arm in the T: shoulder (0.2, 1.4), elbow (0.5, 1.4); in the photo (back view) it hangs: shoulder (400, 300), elbow (400, 600)
        joints = {"upperarm_l": np.array([0.2, 1.4, 0.0]), "lowerarm_l": np.array([0.5, 1.4, 0.0]), "hand_l": np.array([0.8, 1.4, 0.0])}
        kp = np.zeros((17, 2))
        kp[5], kp[7], kp[9] = (400, 300), (400, 600), (400, 900)
        fm = {"kp": kp, "conf": np.ones(17), "view": "back"}
        pts = np.array([[0.2, 1.4, 0.0], [0.5, 1.4, 0.0], [0.35, 1.45, 0.0]])        # shoulder, elbow, middle 5 cm above
        u, v = lfp.project_arm(fm, "upperarm_l", pts, joints)
        self.assertAlmostEqual(u[0], 400, delta=1e-6)
        self.assertAlmostEqual(v[0], 300, delta=1e-6)
        self.assertAlmostEqual(u[1], 400, delta=1e-6)       # elbow in the photo
        self.assertAlmostEqual(v[1], 600, delta=1e-6)
        self.assertAlmostEqual(v[2], 450, delta=1e-6)       # half the distance
        self.assertAlmostEqual(u[2], 400, delta=1e-6)       # only the bone axis is mapped: the offset across the bone is dropped (no jagged edges at the arm)

    def test_unsure_keypoints_skip_the_arm(self):
        conf = np.ones(17)
        conf[7] = 0.2
        fm = {"kp": np.zeros((17, 2)), "conf": conf, "view": "front"}
        joints = {"upperarm_l": np.zeros(3), "lowerarm_l": np.array([0.3, 0, 0]), "hand_l": np.array([0.6, 0, 0])}
        self.assertIsNone(lfp.project_arm(fm, "upperarm_l", np.zeros((1, 3)), joints))

    def test_side_view_maps_depth_to_the_image_width_in_the_facing_direction(self):
        # side view: figure looks towards the left of the image (dir −1), 100 px per metre; front (+z) lies left of the plane centre
        fm = {"side": True, "dir": -1.0, "scale": 100.0, "view": "left",
              "y": np.array([0.0, 1.0, 2.0]), "v": np.array([500.0, 300.0, 100.0]), "u": np.array([400.0, 400.0, 400.0]), "z": np.array([0.0, 0.0, 0.0])}
        pts = np.array([[0.0, 1.0, 0.0], [0.0, 1.0, 0.2], [0.0, 1.0, -0.1], [5.0, 1.0, 0.0]])
        u, v = lfp.project(fm, pts)
        self.assertEqual(list(v), [300.0] * 4)
        self.assertAlmostEqual(u[0], 400.0)
        self.assertAlmostEqual(u[1], 380.0)         # 20 cm forward: 20 px to the left
        self.assertAlmostEqual(u[2], 410.0)         # 10 cm backward: 10 px to the right
        self.assertAlmostEqual(u[3], 400.0)         # width (x) plays no role in the side view

    def test_camera_directions_of_the_four_views(self):
        self.assertEqual(list(lfp.FACE["left"]), [1.0, 0.0, 0.0])      # camera left of the player: avatar +x
        self.assertEqual(list(lfp.FACE["back"]), [0.0, 0.0, -1.0])
        self.assertEqual(set(lfp.FACE), {"back", "front", "left", "right"})

    def test_snap_inside_moves_gap_pixels_to_the_nearest_sleeve_pixel(self):
        inner = np.zeros((20, 20), bool)
        inner[:, :5] = True
        sy, sx, dist = lfp.snap_inside(inner)
        self.assertEqual((sy[7, 12], sx[7, 12]), (7, 4))
        self.assertEqual(sx[3, 2], 2)
        self.assertGreater(dist[7, 12], 0)

    def test_grass_mask_ignores_the_person_and_catches_grass_in_a_gap(self):
        img = np.zeros((60, 60, 3), np.uint8)
        img[:] = (52, 125, 100)           # grass (BGR)
        img[:, 25:35] = (20, 20, 160)     # person (red)
        person = np.zeros((60, 60), bool)
        person[:, 20:40] = True           # mask larger than the person (fills the gap)
        grass = lfp.grass_mask(img, person)
        self.assertTrue(grass[30, 22])    # grass inside the mask
        self.assertFalse(grass[30, 30])   # shirt

    def test_hole_fill_uses_only_the_neighbours_of_the_hole_not_the_whole_row(self):
        tile = np.zeros((9, 40, 3), np.uint8)
        tile[:] = (0, 0, 200)                  # shirt red
        tile[:, 0:6] = (255, 255, 255)         # shirt number far away (white)
        hole = np.zeros((9, 40), bool)
        hole[3:6, 20:26] = True
        out = lfp.fill_holes_median(tile, hole, np.ones((9, 40), bool))
        self.assertTrue((out[4, 20:26] == (0, 0, 200)).all())

    def test_skin_like_keeps_skin_and_drops_jersey_and_grass(self):
        img = np.zeros((4, 4, 3), np.uint8)
        img[0, 0] = (110, 140, 200)            # skin (BGR)
        img[0, 1] = (30, 30, 200)              # red shirt
        img[0, 2] = (40, 140, 50)              # grass
        ref = lfp.cv2.cvtColor(np.uint8([[[110, 140, 200]]]), lfp.cv2.COLOR_BGR2LAB)[0, 0].astype(np.float32)
        like = lfp.skin_like(img, np.ones((4, 4), bool), ref)
        self.assertTrue(like[0, 0])
        self.assertFalse(like[0, 1])
        self.assertFalse(like[0, 2])

    def test_old_scene_layout_gets_the_big_head_area(self):
        f = 4
        looks = {"tile": 512, "columns": 2, "segments": [{"name": "torso", "rect": [0, 0, 256, 256], "t": [-0.45, 1.25]}, {"name": "head", "rect": [256, 0, 128, 128], "t": [0.0, 1.0]}]}
        atlas = np.zeros((512, 1024, 3), np.uint8)
        atlas[0:128, 256:384] = (10, 20, 30)           # old head area, player 0
        atlas[0:128, 768:896] = (40, 50, 60)           # player 1
        out, new = lfp.migrate_layout(atlas, looks, f)
        want = next(tuple(v * f for v in rect) for name, rect, _, _ in lfp.vl.SEGMENTS if name == "head")
        self.assertEqual(tuple(new["segments"][1]["rect"]), want)
        x, y, w, h = want
        self.assertTrue((out[y + 5, x + 5] == (10, 20, 30)).all())
        self.assertTrue((out[y + 5, 512 + x + 5] == (40, 50, 60)).all())
        again, same = lfp.migrate_layout(out, new, f)
        self.assertIs(same, new)                          # already in the new layout: nothing changes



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
        skipped, calls = self.run_all([lfp.UnusablePhoto("front.png: no person found"), None])
        self.assertEqual((skipped, calls), (["own-6"], 2))

    def test_any_other_error_stops_the_run(self):
        with self.assertRaises(ValueError):
            self.run_all([ValueError("bug"), None])


if __name__ == "__main__":
    unittest.main()
