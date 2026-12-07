"""gait_shape.leg_plane and face_travel: where the image shows no limbs the legs swing in the trunk's forward plane and a running body faces
where it goes (feature 027 US3, seen from above)."""
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (puts tools/ on the path)
import gait_shape as gs
from synth_poses import I
from tests.test_gait_shape import DEG, FPS, knee, walk


def hinge_yaw(d, side):
    """Degrees the knee's hinge axis turns towards the trunk's forward: 0 where the knee bends in the forward plane (a thigh standing out
    tilts the hinge in the frontal plane, which is no turn)."""
    up, left, fwd = gs.frames(d)
    hinge = gs._unit(np.cross(d[:, I[side + "Knee"]], d[:, I[side + "Ankle"]]))
    return np.degrees(np.arcsin(np.clip(np.abs(gs._dot(hinge, fwd)[:, 0]), 0, 1)))


def abduction(d, side):
    up, left, fwd = gs.frames(d)
    sign = 1.0 if side == "l" else -1.0
    return np.degrees(np.arcsin(np.clip(sign * gs._dot(d[:, I[side + "Knee"]], left)[:, 0], -1, 1)))


def wobbly(seconds=4.0, speed=2.6):
    """A jog whose knees bend in a plane that turns ±35° about the thigh from frame to frame, and whose left thigh stands 25° out."""
    d, pos = walk(seconds, speed, crouch=40.0)
    T = len(d)
    rng = np.random.default_rng(3)
    for side in "lr":
        twist = rng.uniform(-35, 35, T) * DEG
        thigh = d[:, I[side + "Knee"]]
        for name in ("Ankle", "Heel", "Toe"):
            d[:, I[side + name]] = gs._unit(gs._turn(d[:, I[side + name]], thigh, twist[:, None]))
    up, left, fwd = gs.frames(d)
    for name in ("Knee", "Ankle", "Heel", "Toe"):   # the whole left leg turned 25° out to the left (about fwd: down x fwd = left)
        d[:, I["l" + name]] = gs._unit(gs._turn(d[:, I["l" + name]], fwd, np.full((T, 1), 25 * DEG)))
    return d, pos


class LegPlaneTest(unittest.TestCase):
    def inner(self, d):
        return slice(2 * gs.EASE, len(d) - 2 * gs.EASE)

    def test_the_fixture_wobbles_and_splays(self):
        d, _ = wobbly()
        s = self.inner(d)
        self.assertGreater(float(np.median(hinge_yaw(d, "l")[s])), 10)
        self.assertGreater(float(np.median(abduction(d, "l")[s])), 20)

    def test_without_detail_the_knee_bends_in_the_forward_plane(self):
        d, pos = wobbly()
        out, counts = gs.shape(d, pos, FPS, np.zeros(len(d)))
        self.assertGreater(counts["plane"], 0)
        s = self.inner(d)
        for side in "lr":
            bent = knee(out, side)[s] > 15
            self.assertLess(float(np.max(hinge_yaw(out, side)[s][bent])), 2.0, side)

    def test_without_detail_the_thigh_stands_out_at_most_leg_out(self):
        d, pos = wobbly()
        out, _ = gs.shape(d, pos, FPS, np.zeros(len(d)))
        s = self.inner(d)
        self.assertLessEqual(float(np.max(np.abs(abduction(out, "l")[s]))), gs.LEG_OUT + 0.5)

    def test_the_bend_and_the_forward_swing_stay(self):
        d, pos = wobbly()
        out = d.copy()
        up, left, fwd = gs.frames(out)
        s = self.inner(d)
        for side in "lr":
            gs.leg_plane(out, side, left, fwd, np.ones(len(d)))
            np.testing.assert_allclose(knee(out, side), knee(d, side), atol=1e-6)
            # the thigh's swing along the travel (−y) against the vertical, in the world: the trunk lean must not count
            swing = lambda x: np.degrees(np.arctan2(-x[:, I[side + "Knee"], 1], -x[:, I[side + "Knee"], 2]))[s]  # noqa: E731
            self.assertLess(float(np.max(np.abs(swing(out) - swing(d)))), 1.0, side)

    def test_a_trusted_reading_keeps_its_plane(self):
        d, pos = wobbly()
        out, counts = gs.shape(d, pos, FPS, np.ones(len(d)))
        np.testing.assert_allclose(out, d, atol=1e-12)
        self.assertEqual(counts["frames"], 0)

    def test_the_foot_turns_with_the_shank(self):
        d, pos = wobbly()
        out, _ = gs.shape(d, pos, FPS, np.zeros(len(d)))
        s = self.inner(d)
        for side in "lr":
            before = np.sum(d[:, I[side + "Ankle"]] * d[:, I[side + "Toe"]], axis=1)[s]
            after = np.sum(out[:, I[side + "Ankle"]] * out[:, I[side + "Toe"]], axis=1)[s]
            np.testing.assert_allclose(after, before, atol=1e-6)


if __name__ == "__main__":
    unittest.main()


def facing_off(d, pos):
    """Degrees (T,) between where the hips face and where the ground position goes."""
    _, _, fwd = gs.frames(d)
    travel = gs._travel(pos)
    flat = gs._unit(fwd * np.array([1.0, 1.0, 0.0]))
    return np.degrees(np.arccos(np.clip(gs._dot(flat, travel)[:, 0], -1, 1)))


def yawed(speed, angle):
    """A straight-legged walk or jog along −y whose whole body faces `angle`° away from the travel."""
    d, pos = walk(speed=speed)
    T = len(d)
    z = np.tile([0.0, 0.0, 1.0], (T, 1))
    for k in range(1, d.shape[1]):
        d[:, k] = gs._turn(d[:, k], z, np.full((T, 1), angle * DEG))
    return d, pos


class FaceTravelTest(unittest.TestCase):
    def inner(self, d):
        return slice(2 * gs.EASE, len(d) - 2 * gs.EASE)

    def test_a_jog_facing_far_off_its_path_turns_towards_it(self):
        d, pos = yawed(2.6, 60.0)
        s = self.inner(d)
        self.assertGreater(float(np.min(facing_off(d, pos)[s])), 55)
        out, counts = gs.shape(d, pos, FPS, np.zeros(len(d)))
        self.assertGreater(counts["face"], 0)
        self.assertLess(float(np.max(facing_off(out, pos)[s])), gs.FACE_OFF + 1.0)

    def test_a_jog_a_little_off_its_path_and_a_sideways_walk_stay(self):
        for speed, angle in ((2.6, 10.0), (1.3, 70.0)):
            d, pos = yawed(speed, angle)
            out, _ = gs.shape(d, pos, FPS, np.zeros(len(d)))
            s = self.inner(d)
            np.testing.assert_allclose(facing_off(out, pos)[s], facing_off(d, pos)[s], atol=0.5, err_msg=str(speed))

    def test_a_trusted_reading_keeps_its_facing(self):
        d, pos = yawed(2.6, 60.0)
        out, counts = gs.shape(d, pos, FPS, np.ones(len(d)))
        np.testing.assert_allclose(out, d, atol=1e-12)
