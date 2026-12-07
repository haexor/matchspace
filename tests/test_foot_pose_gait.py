"""foot_pose in a gait (027 US3, FR-017): a standing foot keeps its heading and rolls over heel and toe without sliding, a swinging
foot clears the grass."""
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
from tests.test_foot_pose import LENGTHS, walk
from tests.test_gait_measure import FPS, jog
import foot_planting
import foot_pose
from scene_util import segments
from synth_poses import I


def yaw(joints, side):
    f = joints[:, I[side + "Toe"]] - joints[:, I[side + "Heel"]]
    return np.degrees(np.arctan2(f[:, 1], f[:, 0]))


class StanceHeadingTest(unittest.TestCase):
    def test_a_standing_foot_keeps_its_heading_while_the_knee_wobbles(self):
        joints, pos = walk()
        T = len(joints)
        for side, sign in (("l", 1), ("r", -1)):
            joints[:, I[side + "Knee"], 1] += sign * 0.06 * np.sin(2 * np.pi * np.arange(T) / 9)   # the knee's plane turns to and fro
        ph, bands = foot_pose.phases(joints, pos, FPS)
        out = foot_pose.apply(joints, pos, ph, bands, LENGTHS, fps=FPS)
        for side in "lr":
            turns = []
            for a, b in segments(np.isin(ph[side], ("landing", "stance", "pushOff")), 4):
                y = yaw(out[a:b], side)
                turns.append(float(np.ptp(y)))
            self.assertTrue(turns, side)
            self.assertLess(max(turns), 2.0, (side, turns))

    def test_a_body_turning_on_a_standing_foot_pivots_it(self):
        turn = np.radians(np.linspace(0, 90, 20))
        h = np.column_stack([np.cos(turn), np.sin(turn), np.zeros(20)])
        held = foot_pose._held(h)
        off = np.degrees(np.abs(np.angle(np.exp(1j * (np.arctan2(held[:, 1], held[:, 0]) - turn)))))
        self.assertLessEqual(off.max(), np.degrees(foot_pose.HOLD_TURN) + 1e-9)
        self.assertLess(np.ptp(np.degrees(np.arctan2(held[7:13, 1], held[7:13, 0]))), 1e-9)   # the middle keeps the mean heading


class SwingClearTest(unittest.TestCase):
    def test_a_swinging_foot_clears_the_grass_at_mid_swing(self):
        joints, pos = walk(speed=2.6)
        ph, bands = foot_pose.phases(joints, pos, FPS)
        out = foot_pose.apply(joints, pos, ph, bands, LENGTHS, fps=FPS)
        checked = 0
        for side, other in (("l", "r"), ("r", "l")):
            for a, b in segments(ph[side] == "swing", 5):
                if a == 0 or b == len(pos):
                    continue
                t = (a + b) // 2
                low = min(out[t, I[side + "Heel"], 2], out[t, I[side + "Toe"], 2])
                ground = min(out[t, I[other + "Heel"], 2], out[t, I[other + "Toe"], 2])
                band = bands[t] or "walk"
                self.assertGreaterEqual(low - ground, 0.8 * foot_pose.SWING_CLEAR[band], (side, t, band))
                checked += 1
        self.assertGreater(checked, 3)

    def test_in_a_flight_nothing_is_raised(self):
        joints, pos = walk(speed=2.6)
        ph, bands = foot_pose.phases(joints, pos, FPS)
        a, b = next((a, b) for a, b in segments(ph["l"] == "swing", 5) if a > 0 and b < len(pos))
        h = foot_pose.heading(joints, "l")
        plain, flight = joints.copy(), joints.copy()
        foot_pose._swing(plain, "l", a, b, h, LENGTHS, 0.0)
        foot_pose._swing(flight, "l", a, b, h, LENGTHS, foot_pose.SWING_CLEAR["jog"], np.zeros(b - a, bool))
        np.testing.assert_allclose(flight[:, I["lKnee"]], plain[:, I["lKnee"]], atol=1e-12)
        np.testing.assert_allclose(flight[:, I["lAnkle"]], plain[:, I["lAnkle"]], atol=1e-12)


def bent(joints, pos, lower):
    """The fixture with the upper body lowered by `lower` (m) and the knees solved for the template's leg lengths: knees bent as in a
    real gait, so a heel can rise about the toe."""
    upper = [i for n, i in I.items() if n[1:] not in ("Knee", "Ankle", "Heel", "Toe")]
    world = joints.copy()
    world[:, upper, 2] -= lower
    world[:, :, :2] += pos[:, None, :]
    for side in "lr":
        world[:, I[side + "Knee"]], world[:, I[side + "Ankle"]] = foot_planting.reach_leg(world, side, world[:, I[side + "Ankle"]], LENGTHS)
    world[:, :, :2] -= pos[:, None, :]
    return world, pos


class RollTest(unittest.TestCase):
    def test_heel_at_landing_and_toe_at_push_off_keep_their_place(self):
        for name, (joints, pos) in (("walk", bent(*walk(), 0.04)), ("jog", bent(*jog(speed=3.2), 0.12))):
            ph, bands = foot_pose.phases(joints, pos, FPS)
            out = foot_pose.apply(joints, pos, ph, bands, LENGTHS, fps=FPS)
            world = out.copy()
            world[:, :, :2] += pos[:, None, :]
            for phase, point in (("landing", "Heel"), ("pushOff", "Toe")):
                moves = []
                for side in "lr":
                    for a, b in segments(ph[side] == phase, 2):
                        xy = world[a:b, I[side + point], :2]
                        moves.extend(np.linalg.norm(np.diff(xy, axis=0), axis=1) * FPS)
                if not moves and (name, phase) == ("jog", "landing"):
                    continue   # a jog lands within a frame
                self.assertTrue(moves, (name, phase))
                self.assertLess(float(np.median(moves)), 0.1, (name, phase, np.round(moves, 2)))


if __name__ == "__main__":
    unittest.main()
