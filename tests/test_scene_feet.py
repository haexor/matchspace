"""scene_feet: footfalls carry a moving player; standing feet stay, the upper body keeps its directions (023 T016)."""
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import check_motion
import foot_planting
import footfalls as ff
import pose_fit
import pose_limits
import scene_feet
from synth_poses import NAMES

I = {n: i for i, n in enumerate(NAMES)}
FPS = 25
LENGTHS = pose_limits.bone_lengths(1.75)
UPPER_BONES = [I[n] for n in ("neck", "head", "lShoulder", "rShoulder", "lElbow", "rElbow", "lWrist", "rWrist", "lHip", "rHip")]


def runner(speed, seconds=6.0):
    """A player along x at `speed`, legs and arms from the gait prior: grounded joints (T, 20, 3) and the path (T, 2)."""
    T = int(seconds * FPS)
    pos = np.column_stack([speed * np.arange(T) / FPS, np.zeros(T)])
    d, _ = pose_fit.natural_motion(pos, None, FPS, LENGTHS)
    return pose_limits.build(pose_limits.limit_directions(d), LENGTHS), pos


def plan_of(joints, pos):
    """The footfalls scene_feet.walk plans for one stretch covering the whole run."""
    pace = foot_planting.body_pace(pos, FPS)
    (a, b), = ff.moving_stretches(pace, np.ones(len(pos), bool), FPS, np.zeros(len(pos), bool))
    world = joints.copy()
    world[:, :, :2] += pos[:, None]
    return ff.schedule(world[a:b], pos[a:b], pace[a:b], FPS), a, pace


def on_pitch(joints, pos):
    world = joints.copy()
    world[:, :, :2] += pos[:, None]
    return world


class WalkTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = {}
        for speed in (1.4, 3.0, 6.0):
            joints, pos = runner(speed)
            out, weight, counts, _ = scene_feet.walk(joints, pos, FPS, LENGTHS)
            cls.runs[speed] = (joints, pos, out, weight, counts)

    def test_standing_feet_stay_and_lie_on_their_footprint_at_mid_stance(self):
        for speed, (joints, pos, out, weight, _) in self.runs.items():
            plan, a, _ = plan_of(joints, pos)
            world = on_pitch(out, pos)
            for f in plan.falls:
                t = np.arange(f.down, f.up) + a
                if weight[t].min() < 1:
                    continue
                heel, toe = world[t, I[f.side + "Heel"], :2], world[t, I[f.side + "Toe"], :2]
                moved = np.minimum(np.linalg.norm(np.diff(heel, axis=0), axis=1), np.linalg.norm(np.diff(toe, axis=0), axis=1))
                # 1.5 cm: in a sprint stance of four frames the foot may hand over from its heel to its toe without lying flat between
                self.assertLess(moved.max(initial=0.0), 0.015, msg=f"{speed} m/s, frame {f.down + a}")
                share = (plan.phase[f.mid] - f.k) / (2 * plan.duty[f.mid])
                flat = max(world[f.mid + a, I[f.side + "Heel"], 2], world[f.mid + a, I[f.side + "Toe"], 2]) < 0.005
                if ff.LAND_TO <= share <= ff.RISE_FROM and flat:   # flat (not rolled for reach): the ankle is on the footprint
                    self.assertLess(np.linalg.norm(world[f.mid + a, I[f.side + "Ankle"], :2] - f.place), 0.01)

    def test_swing_feet_rise_with_the_pace_and_land_on_the_next_footprint(self):
        for speed, (joints, pos, out, weight, _) in self.runs.items():
            plan, a, pace = plan_of(joints, pos)
            world = on_pitch(out, pos)
            for side in "lr":
                mine = [f for f in plan.falls if f.side == side]
                for prev, nxt in zip(mine, mine[1:]):
                    t = np.arange(prev.up, nxt.down) + a
                    if not len(t) or weight[t].min() < 1:
                        continue
                    peak = world[t, I[side + "Ankle"], 2].max()
                    self.assertGreater(peak, ff.ankle_height(LENGTHS) + 0.5 * ff.table(speed, ff.LIFT), msg=f"{speed} m/s")
                    landed = world[nxt.down + a, I[side + "Toe"], :2] if ff.table(speed, ff.LAND_PITCH) >= 0 else world[nxt.down + a, I[side + "Heel"], :2]
                    back = ff._foot_shape(LENGTHS, side)[0]
                    flat = nxt.place + nxt.fwd * (LENGTHS[side + "Toe"] - back) if ff.table(speed, ff.LAND_PITCH) >= 0 else nxt.place - nxt.fwd * back
                    self.assertLess(np.linalg.norm(landed - flat), 0.02, msg=f"{speed} m/s, {side}")

    def test_the_upper_body_keeps_its_directions(self):
        for speed, (joints, pos, out, *_rest) in self.runs.items():
            before = pose_limits.directions_of(joints)[:, UPPER_BONES]
            after = pose_limits.directions_of(out)[:, UPPER_BONES]
            np.testing.assert_allclose(after, before, atol=1e-6, err_msg=f"{speed} m/s")

    def test_after_the_final_limits_bones_limits_and_balance_hold(self):
        for speed, (joints, pos, out, weight, _) in self.runs.items():
            final = scene_feet.settle(out, weight, LENGTHS, pose_limits.MAX_LEAN, None)
            again = pose_limits.limit_directions(pose_limits.directions_of(final))
            np.testing.assert_allclose(again, pose_limits.directions_of(final), atol=1e-6)
            self.assertGreaterEqual(float(np.nanmin(final[:, :, 2] - pose_limits.CLEARANCE)), -1e-9)
            lean, _ = check_motion.balance(final[:, None], I, pos[:, None], FPS)
            self.assertLess(float(np.mean(np.nan_to_num(lean) > 0.30)), 0.01, msg=f"{speed} m/s")

    def test_counters(self):
        _, pos, _, weight, counts = self.runs[3.0]
        self.assertGreaterEqual(counts["frames"], len(pos) - 2)  # the pace starts from rest
        self.assertAlmostEqual(counts["footfalls"], 6.0 * ff.table(3.0, ff.RATE), delta=2)   # 6 s at the pace's step rate
        self.assertEqual(counts["anchored"], 0)                 # nothing read from the video
        self.assertEqual(float(weight[scene_feet.EDGE + 2:].min()), 1.0)   # faded in after the slow start, no fading at the end


class GroundTest(unittest.TestCase):
    def test_frames_on_the_ground_and_slow_frames_are_left_to_the_older_passes(self):
        joints, pos = runner(3.0)
        down = np.zeros(len(pos), bool)
        down[100:] = True
        out, weight, _, _ = scene_feet.walk(joints, pos, FPS, LENGTHS, down=down)
        np.testing.assert_array_equal(out[100:], joints[100:])
        self.assertEqual(float(weight[100:].max()), 0.0)
        still = np.repeat(pos[:1], len(pos), axis=0)
        planted, *_ = foot_planting.plant_feet(joints, still, FPS, LENGTHS)
        out, weight, counts, _ = scene_feet.walk(joints, still, FPS, LENGTHS)
        np.testing.assert_array_equal(out, planted)
        self.assertEqual(counts["footfalls"], 0)


if __name__ == "__main__":
    unittest.main()
