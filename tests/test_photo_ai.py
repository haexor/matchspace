"""Image AI integration (tools/photo_ai.py, photo_ai_bench.py) and team detection (team_detect.py)."""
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


class RunTest(unittest.TestCase):
    """cmd_run with a player whose only crop is from the side; the image service is a fake."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "cand" / "own-6").mkdir(parents=True)
        self.crop(90)
        (self.root / "cand" / "index.json").write_text(json.dumps({"own-6": {"team": "own", "views": {"left": {}}}}))
        (self.root / "teams.json").write_text(json.dumps({"own": TEAM}))

    def crop(self, value):
        cv2.imwrite(str(self.root / "cand" / "own-6" / "left.png"), np.full((60, 30, 3), value, np.uint8))

    def run_all(self, value):
        """Runs all views; every generated picture is filled with `value`. Returns the generated views in order."""
        calls = []

        def paid(folder, case_id, *args, **kwargs):
            calls.append(case_id)
            return mock.Mock(cost=0.01, raw=cv2.imencode(".png", np.full((8, 8, 3), value, np.uint8))[1].tobytes())
        args = argparse.Namespace(candidates=str(self.root / "cand"), teams=str(self.root / "teams.json"), output=str(self.root / "ai"),
                                  views="back,front,left,right", players=None, model="m/x", fallback="", max_cost=5.0, dry_run=False)
        with mock.patch.object(photo_ai.api, "image_models", return_value=[{"id": "m/x"}]), mock.patch.object(photo_ai.api, "paid_image", side_effect=paid), \
                mock.patch.object(photo_ai, "price_stats", return_value=(0.01, 0.01, 0.01)), redirect_stdout(io.StringIO()):
            photo_ai.cmd_run(args)
        return calls

    def test_back_and_front_come_in_the_same_run_and_nothing_is_paid_twice(self):
        self.assertEqual(sorted(self.run_all(10)), ["own-6-back", "own-6-front", "own-6-left"])
        self.assertEqual(self.run_all(10), [])

    def test_the_mirrored_side_follows_a_new_picture_of_the_other(self):
        self.run_all(10)
        self.crop(200)
        self.assertEqual(self.run_all(70), ["own-6-left"])
        self.assertEqual(int(cv2.imread(str(self.root / "ai" / "own-6" / "right.png")).mean()), 70)


class BroadcastTest(unittest.TestCase):
    """Feature 032: adult professionals from a broadcast, number and name from close-ups, close-up face and back as references."""

    def make(self, folder, closeup=True):
        d = Path(folder)
        (d / "own-1005").mkdir(parents=True)
        for v in ("back", "front"):
            cv2.imwrite(str(d / "own-1005" / f"{v}.png"), np.full((60, 30, 3), 90, np.uint8))
        entry = {"team": "own", "source": "broadcast", "views": {"back": {}, "front": {}}}
        if closeup:
            for name in ("face.png", "back-closeup.png"):
                cv2.imwrite(str(d / "own-1005" / name), np.full((40, 40, 3), 150, np.uint8))
            entry.update({"closeup": {"face": "face.png", "back": "back-closeup.png"}, "number": 9, "backName": "NAME"})
        (d / "index.json").write_text(json.dumps({"own-1005": entry}))
        return d

    def test_professional_prompt_with_number_name_and_close_ups(self):
        with tempfile.TemporaryDirectory() as tmp:
            jobs = {j["case"]["view"]: j for j in photo_ai.jobs(self.make(tmp), {"own": TEAM}, ("back", "front"), set())}
            back, front = jobs["back"], jobs["front"]
            self.assertIn("adult professional player", back["prompt"])
            self.assertNotIn("youth", back["prompt"])
            self.assertIn('"9"', back["prompt"])
            self.assertIn('"NAME"', back["prompt"])
            self.assertEqual([r.name for r in back["refs"]], ["back-closeup.png"])
            self.assertIn("Image 2 is a sharp close-up of the same player's back", back["prompt"])
            self.assertEqual([r.name for r in front["refs"]], ["face.png"])
            self.assertIn("Image 2 is a sharp close-up photograph of the same player's face", front["prompt"])
            self.assertIn("it must be the face of the close-up photograph", front["prompt"])

    def test_broadcast_without_close_ups_has_no_number_and_no_extra_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            back = photo_ai.jobs(self.make(tmp, closeup=False), {"own": TEAM}, ("back",), set())[0]
            self.assertEqual(back["refs"], [])
            self.assertIn("do not invent digits or letters", back["prompt"])
            self.assertIn("adult professional", back["prompt"])

    def test_a_missing_close_up_file_is_not_promised_in_the_prompt(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = self.make(tmp)
            (folder / "own-1005" / "face.png").unlink()
            front = photo_ai.jobs(folder, {"own": TEAM}, ("front",), set())[0]
            self.assertEqual(front["refs"], [])
            self.assertNotIn("close-up photograph", front["prompt"])

    def test_goalkeeper_kit_when_described(self):
        keeper = dict(TEAM, shirt="yellow")
        self.assertEqual(photo_ai.kit_of({"own": TEAM, "own-gk": keeper}, {"team": "own", "kit": "own-gk"}), keeper)
        self.assertEqual(photo_ai.kit_of({"own": TEAM}, {"team": "own", "kit": "own-gk"}), TEAM)
        self.assertEqual(photo_ai.kit_of({"own": TEAM, "own-gk": keeper}, {"team": "own"}), TEAM)

    def test_panorama_prompt_is_unchanged(self):
        prompt = bench.prompt_for(case("front", "6"), TEAM)
        self.assertIn("youth football player", prompt)
        self.assertIn("neutral overcast daylight", prompt)
        self.assertIn("Show the face clearly and sharply with the same features as in the crop", prompt)
        self.assertNotIn("professional", prompt)

    def test_filled_view_numbers_close_ups_after_the_finished_views(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.make(tmp)
            out = Path(tmp) / "ai"
            (out / "own-1005").mkdir(parents=True)
            for v in ("front", "back"):
                (out / "own-1005" / f"{v}.png").write_bytes(cv2.imencode(".png", np.zeros((8, 8, 3), np.uint8))[1].tobytes())
            left = photo_ai.fill_jobs(d, {"own": TEAM}, ("left",), set(), out, "side")[0]
            self.assertEqual([r.name for r in left["refs"]], ["front.png", "back.png", "face.png"])
            self.assertIn("Image 3 is a sharp close-up photograph of the same player's face", left["prompt"])


class TeamDetectTest(unittest.TestCase):
    def test_colour_names_from_hue_and_saturation(self):
        for rgb, name in (((200, 30, 40), "red"), ((110, 0, 0), "red"), ((20, 130, 40), "green"), ((111, 142, 170), "white"), ((10, 10, 10), "black"), ((110, 110, 110), "grey")):
            self.assertEqual(team_detect.colour_name(np.array(rgb[::-1], float)), name, rgb)


if __name__ == "__main__":
    unittest.main()
