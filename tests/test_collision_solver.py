import json
import unittest
from pathlib import Path

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
from tests.helpers import standing
import body_model
import collision_solver as cs
import collision_terms
import pose_limits
import range_projection
from synth_poses import I, NAMES, PARENT

MODEL = json.loads((Path(__file__).parent / "fixtures" / "body-model.json").read_text())["model"]
NAMES_OF = [p["name"] for p in MODEL["parts"]]
PAIRS = body_model.forbidden(MODEL)
FPS = 25


def bump(frames, a, b):
    """0 outside [a, b], rising and falling smoothly to 1 in its middle."""
    t = np.arange(frames)
    w = np.zeros(frames)
    inside = (t >= a) & (t <= b)
    w[inside] = np.sin(np.pi * (t[inside] - a) / (b - a)) ** 2
    return w


def bent(frames):
    """The standing pose with the knees bent a little, as a player stands."""
    p = standing(frames)
    for side in "lr":
        p[:, I[side + "Knee"], 1] -= 0.05
        p[:, I[side + "Knee"], 2] -= 0.003
    return p


def crossing(frames=60, a=25, b=35):
    """The left leg swings across through the standing right leg in frames a..b (0.4 s), lifted by 8 cm."""
    p = bent(frames)
    w = bump(frames, a, b)
    for joint in ("lKnee", "lAnkle", "lHeel", "lToe"):
        p[:, I[joint], 0] -= 0.12 * w
    for joint in ("lAnkle", "lHeel", "lToe"):
        p[:, I[joint], 2] += 0.08 * w
    return feet_in_range(p)


def feet_in_range(p):
    """The feet turned into the ankle's range against the leg (feature 027), each bone keeping its length in every frame: the scene build
    hands the correction poses within the ranges, so the limits do not act differently on the pose before and after it."""
    d = range_projection.project(pose_limits.directions_of(p))
    for side in "lr":
        ankle, heel, toe = (I[side + n] for n in ("Ankle", "Heel", "Toe"))
        heel_len = np.linalg.norm(p[:, heel] - p[:, ankle], axis=-1, keepdims=True)
        toe_len = np.linalg.norm(p[:, toe] - p[:, heel], axis=-1, keepdims=True)
        p[:, heel] = p[:, ankle] + d[:, heel] * heel_len
        p[:, toe] = p[:, heel] + d[:, toe] * toe_len
    return p


def towards(p, joint, to, w):
    p[:, I[joint]] += w[:, None] * (np.asarray(to) - p[:, I[joint]])


def depths(p):
    return body_model.depths(body_model.place(MODEL, p, body_model.scale(MODEL, p[:1])), PAIRS)


def pair(a, b):
    return next(n for n, (x, y) in enumerate(PAIRS) if {NAMES_OF[x], NAMES_OF[y]} == {a, b})


def correct(p):
    return cs.correct(MODEL, p, np.zeros((len(p), 2)), FPS)


def bones(p):
    return np.stack([np.linalg.norm(p[:, I[n]] - p[:, I[PARENT[n]]], axis=-1) for n in NAMES if n != "pelvis"], axis=1)


class CrossingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = crossing()
        cls.after, cls.info = correct(cls.before)

    def test_the_swing_leg_no_longer_passes_through_the_standing_leg(self):
        self.assertGreater(depths(self.before).max(), 0.05)
        self.assertLessEqual(depths(self.after).max(), cs.TOLERANCE)
        self.assertEqual(self.info["left"], [])

    def test_the_correction_is_smooth(self):
        step = np.linalg.norm(np.diff(self.after - self.before, axis=0), axis=-1)
        self.assertLessEqual(np.percentile(step, 99), 0.01)
        self.assertLessEqual(step.max(), 0.03)

    def test_the_standing_foot_keeps_one_place_and_its_height(self):
        foot = self.after[:, [I["rAnkle"], I["rHeel"], I["rToe"]]]
        self.assertLess(np.ptp(foot, axis=0).max(), 1e-6)
        self.assertLess(np.abs(foot[:, :, 2] - self.before[:, [I["rAnkle"], I["rHeel"], I["rToe"]], 2]).max(), 1e-6)

    def test_bone_lengths_and_joint_limits_hold(self):
        self.assertLess(np.abs(bones(self.after) - bones(self.before)).max(), 0.001)
        lean = np.maximum(cs.leans(self.before), pose_limits.MAX_LEAN) + 1e-3
        self.assertLessEqual(cs.limit_hits(self.after, lean), cs.limit_hits(self.before, lean))


class JacobianTest(unittest.TestCase):
    def test_the_overlap_rows_follow_their_finite_differences(self):
        base = crossing()
        k = body_model.scale(MODEL, base[:1])
        rows = collision_terms.segment_rows(MODEL, base, k, PAIRS, cs.NEAR)
        part = body_model.place(MODEL, base[:1], k).part
        moving = collision_terms.movable(MODEL, set(part[rows[1]]) | set(part[rows[2]]))
        lengths, lean = cs.player_lengths(base), np.maximum(cs.leans(base), pose_limits.MAX_LEAN) + 1e-3
        none = {"l": np.zeros(len(base), bool), "r": np.zeros(len(base), bool)}
        window = collision_terms.Window(MODEL, base, k, 1, len(base) - 1, moving, none, cs.WEIGHTS, rows,
                                        np.full(len(rows[0]), cs.TARGET), lambda j, f: cs.limited(j, lengths, lean[f]))
        rng = np.random.default_rng(1)
        z, dz = rng.normal(0, 0.005, window.size), rng.normal(0, 1e-5, window.size)
        n = len(window.f)
        here, there = window.residuals(z)[:n], window.residuals(z + dz)[:n]
        clear = (here > 0.05) & (there > 0.05)              # rows well inside an overlap in several frames (not at the hinge)
        self.assertGreater(len(np.unique(window.f[clear])), 3)
        predicted = (window.jacobian(z) @ dz)[:n]
        miss = np.linalg.norm(predicted[clear] - (there - here)[clear]) / np.linalg.norm((there - here)[clear])
        self.assertLess(miss, 0.2)          # the closest points are taken as fixed for a step: close, not exact


class WindowEndTest(unittest.TestCase):
    def test_frames_away_from_the_overlap_stay_bit_for_bit_and_the_window_ends_are_zero(self):
        before = crossing(120, 60, 70)
        after, info = correct(before)
        changed = np.flatnonzero(np.any(after != before, axis=(1, 2)))
        self.assertEqual(info["windows"], 1)
        self.assertGreater(changed.min(), 60 - FPS - 1)         # the window reaches one second before the overlap, not further
        self.assertLess(changed.max(), 70 + FPS + 1)
        step = np.linalg.norm(np.diff(after - before, axis=0), axis=-1)
        self.assertLessEqual(step.max(), 0.03)
        self.assertLessEqual(depths(after).max(), cs.TOLERANCE)

    def test_a_motion_without_overlap_comes_back_bit_for_bit(self):
        before = bent(40)
        after, info = correct(before)
        self.assertTrue(np.array_equal(after, before))
        self.assertEqual(info["windows"], 0)


class ArmsTest(unittest.TestCase):
    def test_a_forearm_through_the_waist_ends_outside(self):
        p = bent(50)
        w = bump(50, 18, 32)
        towards(p, "lElbow", (0.2, -0.05, 1.2), w)
        towards(p, "lWrist", (0.03, -0.05, 1.08), w)
        self.assertGreater(depths(p)[:, pair("foreArm.l", "trunk.waist")].max(), 0.02)
        after, info = correct(p)
        self.assertLessEqual(depths(after)[:, pair("foreArm.l", "trunk.waist")].max(), 0.0)
        self.assertEqual(info["left"], [])

    def test_a_hand_into_the_head_ends_touching(self):
        p = bent(50)
        w = bump(50, 18, 32)
        towards(p, "rElbow", (-0.28, -0.2, 1.45), w)
        towards(p, "rWrist", (-0.1, -0.12, 1.62), w)
        self.assertGreater(depths(p)[:, pair("hand.r", "head")].max(), 0.05)
        after, _ = correct(p)
        self.assertLessEqual(depths(after)[:, pair("hand.r", "head")].max(), cs.TOLERANCE)


class LeftTest(unittest.TestCase):
    def test_an_overlap_that_trunk_and_head_cannot_give_way_to_is_reported(self):
        p = bent(30)
        p[:, I["head"]] = p[:, I["neck"]] + np.array([0, -0.05, -0.16])        # the head hangs down into the waist
        p[:, I["nose"]] = p[:, I["head"]] + np.array([0, -0.1, 0])
        _, info = correct(p)
        left = {entry["pair"]: entry for entry in info["left"]}
        self.assertIn("trunk.waist/head", left)
        self.assertEqual(left["trunk.waist/head"]["frames"], 30)


class WindowsTest(unittest.TestCase):
    def test_overlaps_are_widened_merged_and_pinned_inside_the_run(self):
        over = np.zeros(100, bool)
        over[[40, 50]] = True
        present = np.ones(100, bool)
        none = {"l": np.zeros(100, bool), "r": np.zeros(100, bool)}
        self.assertEqual(cs.windows(over, present, none, 10), [(30, 61, True, True)])

    def test_the_start_of_a_run_is_not_pinned(self):
        over = np.zeros(100, bool)
        over[3] = True
        present = np.ones(100, bool)
        present[60:] = False
        none = {"l": np.zeros(100, bool), "r": np.zeros(100, bool)}
        self.assertEqual(cs.windows(over, present, none, 10), [(0, 14, False, True)])

    def test_a_short_stand_is_taken_in_whole_a_long_one_is_cut(self):
        over = np.zeros(100, bool)
        over[50] = True
        present = np.ones(100, bool)
        short = {"l": np.zeros(100, bool), "r": np.zeros(100, bool)}
        short["l"][55:66] = True                       # reaches 5 frames past the window [40, 61)
        self.assertEqual(cs.windows(over, present, short, 10), [(40, 66, True, True)])
        long = {"l": np.ones(100, bool), "r": np.zeros(100, bool)}
        self.assertEqual(cs.windows(over, present, long, 10), [(40, 61, True, True)])


if __name__ == "__main__":
    unittest.main()
