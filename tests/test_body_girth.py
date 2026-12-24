"""Body girth from person masks (tools/girth_measure.py, tools/body_girth.py; 019 T033)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import body_girth  # noqa: E402
import girth_measure as gm  # noqa: E402


def person(shape=(200, 120), chest=40, waist=34, thigh=14):
    """Upright synthetic mask with keypoints: shoulders at row 40, hips at row 100, knees at row 150 (u in the middle ± offsets)."""
    m = np.zeros(shape, bool)
    cx = shape[1] // 2
    for v in range(40, 101):          # torso: chest width near the shoulders, waist width near the hips
        share = (100 - v) / 60
        w = waist + (chest - waist) * share
        m[v, int(cx - w / 2):int(cx - w / 2) + int(round(w))] = True
    for side in (-1, 1):              # two thighs, `thigh` px wide, 8 px apart at the middle
        u = cx + side * (4 + thigh // 2)
        m[100:151, u - thigh // 2:u - thigh // 2 + thigh] = True
    kp = np.zeros((17, 3))
    kp[5], kp[6] = (cx - 15, 40, 0.9), (cx + 15, 40, 0.9)
    kp[11], kp[12] = (cx - 4 - thigh // 2, 100, 0.9), (cx + 4 + thigh // 2, 100, 0.9)
    kp[13], kp[14] = (cx - 4 - thigh // 2, 150, 0.9), (cx + 4 + thigh // 2, 150, 0.9)
    return m, kp


class Yaw(unittest.TestCase):
    def test_front_and_side(self):
        eye = np.array([0.0, -30.0, 6.0])
        facing_camera = np.array([[-0.2, 0, 1.4], [0.2, 0, 1.4]])      # shoulder line across the viewing ray
        side_on = np.array([[0, -0.2, 1.4], [0, 0.2, 1.4]])            # shoulder line along the ray
        self.assertGreater(gm.yaw_cos(facing_camera, eye), gm.FRONT)
        self.assertLess(gm.yaw_cos(side_on, eye), 0.05)
        self.assertTrue(np.isnan(gm.yaw_cos(np.zeros((2, 3)), eye)))


class Widths(unittest.TestCase):
    def test_front_widths(self):
        m, kp = person()
        w = gm.mask_widths(m, kp)
        self.assertAlmostEqual(w["chest"], 34 + 6 * 0.7, delta=1.5)     # 70 % of the way from the hips to the shoulders
        self.assertAlmostEqual(w["waist"], 34 + 6 * 0.25, delta=1.5)
        self.assertAlmostEqual(w["thigh"], 14, delta=1.0)

    def test_side_gives_depth_only(self):
        m, kp = person()
        self.assertEqual(set(gm.mask_widths(m, kp, side=True)), {"depth"})

    def test_missing_torso_keypoints(self):
        m, kp = person()
        kp[11, 2] = 0.2
        self.assertEqual(gm.mask_widths(m, kp), {})

    def test_run_width_outside(self):
        m, _ = person()
        self.assertEqual(gm.run_width(m, (2, 2), (1, 0)), 0.0)

    def test_ai_view_shares_of_height(self):
        m, _ = person(chest=40)
        w = gm.ai_widths(m)
        self.assertEqual(set(w), {"chest", "waist", "thigh"})
        self.assertTrue(all(0 < v < 1 for v in w.values()))


def samples(factor, n=20, start=0):
    return [(f, {"chest": 0.9 * factor, "waist": 0.8 * factor, "thigh": 0.35 * factor}) for f in range(start, start + n)]


class Decide(unittest.TestCase):
    def test_classes_relative_to_all_players(self):
        out = gm.decide({"a": samples(1.0), "b": samples(1.0), "c": samples(0.85), "d": samples(1.15), "e": samples(1.02)})
        self.assertEqual(out["a"]["girthClass"], "average")
        self.assertEqual(out["c"]["girthClass"], "slim")
        self.assertEqual(out["d"]["girthClass"], "broad")
        self.assertEqual(out["d"]["origin"], "measured")
        self.assertAlmostEqual(out["c"]["girth"], 0.85 / 1.0, places=2)

    def test_few_frames_stay_default(self):
        out = gm.decide({"a": samples(1.0), "b": samples(1.0), "c": samples(1.3, n=gm.MIN_FRAMES - 1)})
        self.assertEqual(out["c"], {"girth": None, "girthClass": "average", "frames": {"front": 14, "side": 0}, "origin": "default",
                                    "reason": "fewFrames"})
        self.assertAlmostEqual(out["a"]["girth"], 1.0)      # the player with few frames is not part of the reference

    def test_halves_that_disagree_stay_average(self):
        broad_even = [(f, {"chest": 0.9 * (1.3 if f % 2 == 0 else 0.98)}) for f in range(20)]
        out = gm.decide({"a": samples(1.0), "b": samples(1.0), "c": broad_even})
        self.assertEqual(out["c"]["reason"], "halvesDisagree")

    def test_halves_on_every_second_frame(self):
        every_second = [(2 * f, v) for f, v in samples(0.85)]          # --every 2: all frame numbers even
        out = gm.decide({"a": samples(1.0), "b": samples(1.0), "c": every_second})
        self.assertEqual(out["c"]["girthClass"], "slim")
        broad_even = [(2 * f, {"chest": 0.9 * (1.3 if f % 2 == 0 else 0.98)}) for f in range(20)]
        out = gm.decide({"a": samples(1.0), "b": samples(1.0), "c": broad_even})
        self.assertEqual(out["c"]["girthClass"], "average")
        self.assertEqual(out["c"]["origin"], "default")
        self.assertEqual(out["c"]["reason"], "halvesDisagree")

    def test_side_frames_counted(self):
        s = samples(1.0, n=10) + [(f, {"depth": 0.5}) for f in range(10, 16)]
        self.assertEqual(gm.decide({"a": s})["a"]["frames"], {"front": 10, "side": 6})

    def test_ai_views(self):
        out = gm.decide_ai({"a": {"chest": 0.2}, "b": {"chest": 0.2}, "c": {"chest": 0.25}})
        self.assertEqual(out["c"]["girthClass"], "broad")
        self.assertEqual(out["c"]["origin"], "image-ai")


class Apply(unittest.TestCase):
    def meta(self):
        return {"teams": {"own": {}, "opponent": {"figure": "adult-male"}},
                "entities": [{"id": "own-6", "kind": "player", "team": "own", "build": {"shoulder": 1.0}},
                             {"id": "opponent-7", "kind": "player", "team": "opponent", "figure": "old"}]}

    def test_writes_build_figure_and_origin(self):
        meta = self.meta()
        listing = {"default": "youth-14-male", "built": {"youth-14-male": {}, "youth-14-male-slim": {}, "adult-male": {}}}
        decisions = {"own-6": {"girth": 0.9, "girthClass": "slim", "frames": {"front": 20, "side": 3}, "origin": "measured", "reason": None},
                     "opponent-7": {"girth": 1.1, "girthClass": "broad", "frames": {"front": 18, "side": 0}, "origin": "measured", "reason": None}}
        warnings = body_girth.apply(meta, decisions, listing)
        own, opp = meta["entities"]
        self.assertEqual(own["build"], {"shoulder": 1.0, "girth": 0.9, "girthClass": "slim", "girthFrames": {"front": 20, "side": 3}})
        self.assertEqual(own["figure"], "youth-14-male-slim")
        self.assertNotIn("figure", opp)                     # adult-male-broad is not built: no figure, a warning
        self.assertEqual(warnings, ["opponent-7: adult-male-broad is not built (python tools/template_build.py adult-male-broad)"])
        self.assertEqual(meta["looks"]["origin"]["players"]["own-6"]["girth"]["origin"], "measured")

    def test_box_overlap(self):
        self.assertEqual(body_girth.box_overlap((0, 0, 10, 10), (20, 20, 30, 30)), 0.0)
        self.assertAlmostEqual(body_girth.box_overlap((0, 0, 10, 10), (5, 0, 10, 10)), 1.0)


class Save(unittest.TestCase):
    def test_players_with_another_figure_are_corrected_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            meta = {"entities": [{"id": "own-1", "kind": "player", "figure": "youth-14-male-slim"},
                                 {"id": "own-2", "kind": "player"}, {"id": "own-3", "kind": "player", "figure": "youth-14-male-broad"},
                                 {"id": "ball", "kind": "ball"}]}
            before = {"own-1": None, "own-2": None, "own-3": "youth-14-male-broad", "ball": None}
            with mock.patch.object(body_girth.body_collision, "correct_step") as step:
                changed = body_girth.save(tmp, meta, before, {"built": {}})
            self.assertEqual(changed, {"own-1"})
            step.assert_called_once_with(tmp, {"own-1"}, {"built": {}})
            self.assertEqual(json.loads((Path(tmp) / "meta.json").read_text()), meta)

    def test_an_interrupted_correction_restores_the_figures(self):
        with tempfile.TemporaryDirectory() as tmp:
            meta = {"entities": [{"id": "own-1", "kind": "player", "figure": "youth-14-male-slim"}]}
            with mock.patch.object(body_girth.body_collision, "correct_step", side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):
                    body_girth.save(tmp, meta, {"own-1": None}, {})
            self.assertNotIn("figure", json.loads((Path(tmp) / "meta.json").read_text())["entities"][0])

    def test_nothing_changed_needs_no_correction(self):
        with tempfile.TemporaryDirectory() as tmp:
            meta = {"entities": [{"id": "own-1", "kind": "player"}]}
            with mock.patch.object(body_girth.body_collision, "correct_step") as step:
                self.assertEqual(body_girth.save(tmp, meta, {"own-1": None}, {}), set())
            step.assert_not_called()


class VideoMasks(unittest.TestCase):
    def test_the_cache_folder_is_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            detections, cache = Path(tmp) / "det.json", Path(tmp) / "scene" / "fidelity" / "girth.npz"
            np.savez(f"{detections}.players_own.npz", x=np.zeros(1))
            masks = [np.eye(8, dtype=bool)]
            with mock.patch.object(body_girth.video_io, "open_video"), \
                    mock.patch.multiple(body_girth.fv, fingerprint=mock.Mock(return_value="fp"), keypoints_at=mock.Mock(return_value={}),
                                        read_region=mock.Mock(), detect_masks=mock.Mock(return_value=masks)):
                body_girth.video_masks("clip.mp4", detections, 0, (0, 0, 8, 8), [0], [], cache, model_loader=lambda: object())
            self.assertTrue(cache.exists())


class FrameSamples(unittest.TestCase):
    def test_front_frame_in_torso_shares(self):
        m, kp = person()
        eye = np.array([0.0, -30.0, 6.0])
        shoulders = {"a": np.array([[-0.2, 0, 1.4], [0.2, 0, 1.4]])}
        out = body_girth.frame_samples(0, [m], {"a": 0}, {"a": kp}, shoulders, eye, {"a": 0.01}, {"a": 0.5})
        kind, values = out["a"]
        self.assertEqual(kind, "front")
        self.assertAlmostEqual(values["thigh"], 14 * 0.01 / 0.5, delta=0.02)

    def test_cut_off_mask_is_skipped(self):
        m, kp = person()
        m[0, 10] = True
        shoulders = {"a": np.array([[-0.2, 0, 1.4], [0.2, 0, 1.4]])}
        self.assertEqual(body_girth.frame_samples(0, [m], {"a": 0}, {"a": kp}, shoulders, np.array([0, -30, 6.0]), {"a": 0.01}, {"a": 0.5}), {})


if __name__ == "__main__":
    unittest.main()
