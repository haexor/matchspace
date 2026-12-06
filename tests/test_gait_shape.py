"""gait_shape: walking and running shaped into the published ranges where the video does not show the detail (feature 027 T040)."""
import unittest

import numpy as np

from tests import helpers
import gait_nature as gn
import gait_shape as gs
import pose_limits
from synth_poses import I

FPS = 25
DEG = np.pi / 180


def walk(seconds=4.0, speed=1.5, crouch=0.0, arms_in_step=False, swing=18.0):
    """Synthetic walk along −y: thighs swing ±swing° at the step rate of the speed, knees bent by `crouch`° throughout, the arms swing
    with (arms_in_step) or hang still. Returns directions (T, 20, 3) and ground positions (T, 2)."""
    T = int(seconds * FPS)
    d = pose_limits.directions_of(helpers.standing(T))
    up, left, fwd = np.array([0, 0, 1.0]), np.array([1.0, 0, 0]), np.array([0, -1.0, 0])
    t = np.arange(T) / FPS
    stride = speed / 1.4                                   # strides per second for a stride of 1.4 m
    for side, shift in (("l", 0.0), ("r", np.pi)):
        theta = swing * DEG * np.sin(2 * np.pi * stride * t + shift)
        thigh = np.cos(theta)[:, None] * -up + np.sin(theta)[:, None] * fwd
        shank = gs._turn(thigh, np.tile(left, (T, 1)), np.full((T, 1), crouch * DEG))
        d[:, I[side + "Knee"]], d[:, I[side + "Ankle"]] = thigh, shank
        if arms_in_step:
            arm = 0.8 * theta
            d[:, I[side + "Elbow"]] = np.cos(arm)[:, None] * -up + np.sin(arm)[:, None] * fwd
            d[:, I[side + "Wrist"]] = d[:, I[side + "Elbow"]]
    pos = np.column_stack([np.zeros(T), -speed * t])
    return d, pos


def knee(d, side):
    return gs.bend(d[:, I[side + "Knee"]], d[:, I[side + "Ankle"]]) / DEG


class DetailTest(unittest.TestCase):
    def test_small_players_show_no_detail_large_ones_do(self):
        det = gs.detail(3, height_px=np.array([40.0, 120.0, 200.0]), observed=np.ones(3))
        np.testing.assert_allclose(det, [0.0, 0.5, 1.0])

    def test_a_good_body_model_reading_counts_as_detail(self):
        det = gs.detail(2, height_px=np.array([40.0, 40.0]), observed=np.ones(2), trust=np.array([0.0, 0.3]))
        np.testing.assert_allclose(det, [0.0, 1.0])


class ShapeTest(unittest.TestCase):
    def inner(self, d):
        return slice(2 * gs.EASE, len(d) - 2 * gs.EASE)

    def test_a_crouched_walk_without_detail_stands_in_the_stance_range(self):
        d, pos = walk(crouch=60.0)
        out, counts = gs.shape(d, pos, FPS, np.zeros(len(d)))
        self.assertGreater(counts["stance"], 0)
        hi = gn.RANGES["stanceKnee"]["walk"][1]
        for side in "lr":
            theta = gs.thigh_swing(out, *gs.frames(out)[::2], side)
            stance = np.gradient(theta) < 0
            inner = np.zeros(len(d), bool)
            inner[self.inner(d)] = True
            self.assertLessEqual(float(np.max(knee(out, side)[stance & inner])), hi + 1.0)

    def test_a_straight_legged_walk_bends_the_swinging_knee(self):
        d, pos = walk(crouch=0.0)
        out, counts = gs.shape(d, pos, FPS, np.zeros(len(d)))
        self.assertGreater(counts["swing"], 0)
        lo = gn.RANGES["swingKnee"]["walk"][0]
        for side in "lr":
            k = knee(out, side)[self.inner(d)]
            self.assertGreaterEqual(float(np.max(k)), lo)

    def test_a_straight_legged_jog_keeps_the_knees_bent_all_through(self):
        d, pos = walk(speed=2.6, crouch=0.0)
        out, _ = gs.shape(d, pos, FPS, np.zeros(len(d)))
        lo = gn.RANGES["stanceKnee"]["jog"][0]
        for side in "lr":
            self.assertGreaterEqual(float(np.min(knee(out, side)[self.inner(d)])), lo - 1.0, side)

    def test_an_overstretched_knee_is_bent_the_right_way(self):
        d, pos = walk(crouch=-8.0)
        self.assertLess(float(np.max(gs.knee_flexion(d, "l", np.array([0, 1.0, 0])))), 0.0)
        out, _ = gs.shape(d, pos, FPS, np.zeros(len(d)))
        up, left, fwd = gs.frames(out)
        for side in "lr":
            flex = gs.knee_flexion(out, side, -fwd)[self.inner(d)] / DEG
            self.assertGreaterEqual(float(np.min(flex)), -0.5, side)
            self.assertGreaterEqual(float(np.max(flex)), gn.RANGES["swingKnee"]["walk"][0], side)

    def test_a_trusted_reading_is_not_changed(self):
        d, pos = walk(crouch=60.0, arms_in_step=True)
        out, counts = gs.shape(d, pos, FPS, np.ones(len(d)))
        np.testing.assert_allclose(out, d, atol=1e-12)
        self.assertEqual(counts["frames"], 0)

    def test_arms_in_step_swing_opposite_afterwards(self):
        d, pos = walk(arms_in_step=True)
        out, _ = gs.shape(d, pos, FPS, np.zeros(len(d)))
        up, left, fwd = gs.frames(out)
        s = self.inner(d)
        for side in "lr":
            theta = gs.thigh_swing(out, up, fwd, side)[s]
            arm = np.arctan2(gs._dot(out[:, I[side + "Elbow"]], fwd)[:, 0], -gs._dot(out[:, I[side + "Elbow"]], up)[:, 0])[s]
            self.assertLess(float(np.corrcoef(theta, arm)[0, 1]), -0.8, side)

    def test_a_raised_arm_is_left_as_read(self):
        d, pos = walk()
        T = len(d)
        d[:, I["rElbow"]] = np.tile([0.3, 0, 0.95], (T, 1))
        d[:, I["rWrist"]] = np.tile([0, 0, 1.0], (T, 1))
        d[:, I["rElbow"]] /= np.linalg.norm(d[:, I["rElbow"]], axis=1, keepdims=True)
        out, _ = gs.shape(d, pos, FPS, np.zeros(T))
        for name in ("lElbow", "rElbow", "lWrist", "rWrist"):
            np.testing.assert_allclose(out[:, I[name]][self.inner(d)], d[:, I[name]][self.inner(d)], atol=1e-9, err_msg=name)

    def test_the_thighs_and_so_the_timing_and_place_of_the_steps_stay(self):
        d, pos = walk(crouch=60.0, arms_in_step=True)
        out, _ = gs.shape(d, pos, FPS, np.zeros(len(d)))
        for side in "lr":
            np.testing.assert_allclose(out[:, I[side + "Knee"]], d[:, I[side + "Knee"]], atol=1e-9)
        np.testing.assert_allclose(out[:, I["lHip"]], d[:, I["lHip"]], atol=1e-9)

    def test_near_the_ball_and_standing_still_nothing_changes(self):
        d, pos = walk(crouch=60.0)
        out, counts = gs.shape(d, pos, FPS, np.zeros(len(d)), ball=pos.copy())
        np.testing.assert_allclose(out, d, atol=1e-12)
        still = np.zeros_like(pos)
        out, counts = gs.shape(d, still, FPS, np.zeros(len(d)))
        np.testing.assert_allclose(out, d, atol=1e-12)

    def test_a_head_tilted_back_comes_forward_and_still_looks_ahead(self):
        d, pos = walk()
        T = len(d)
        back = gs._turn(d[:, I["head"]], np.tile([1.0, 0, 0], (T, 1)), np.full((T, 1), -30 * DEG))   # tilted back: x × z = −y is forward
        d[:, I["head"]] = back
        d[:, I["nose"]] = gs._unit(np.tile([0, -0.95, -0.3], (T, 1)))
        out, counts = gs.shape(d, pos, FPS, np.zeros(T))
        self.assertGreater(counts["head"], 0)
        s = self.inner(d)
        head, nose = out[s, I["head"]], out[s, I["nose"]]
        self.assertTrue(np.all(head[:, 1] < 0), "head leans forward (−y)")
        pitch = np.degrees(np.arctan2(nose[:, 2], np.linalg.norm(nose[:, :2], axis=1)))
        self.assertTrue(np.all((pitch > -22) & (pitch < -13)), (pitch.min(), pitch.max()))   # pose_limits default: 17.5° below level

    def test_directions_stay_unit(self):
        d, pos = walk(crouch=60.0, arms_in_step=True)
        out, _ = gs.shape(d, pos, FPS, np.zeros(len(d)))
        lengths = np.linalg.norm(out[:, 1:], axis=-1)
        np.testing.assert_allclose(lengths, 1.0, atol=1e-9)


if __name__ == "__main__":
    unittest.main()
