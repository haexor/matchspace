"""footfalls: step schedule, anchors, footprints and moving stretches (023 T014)."""
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import footfalls as ff
import pose_limits
from synth_poses import NAMES

I = {n: i for i, n in enumerate(NAMES)}
FPS = 25


def straight(speed, seconds=6.0, ankle_z=0.5):
    """A player moving along x: hips across the path (left = +y), ankles off the grass (no stances to anchor on)."""
    T = int(seconds * FPS)
    pos = np.column_stack([speed * np.arange(T) / FPS, np.zeros(T)])
    world = np.zeros((T, 20, 3))
    world[:, :, :2] = pos[:, None]
    world[:, :, 2] = 0.9
    world[:, I["lHip"], 1] += 0.1
    world[:, I["rHip"], 1] -= 0.1
    for side in "lr":
        world[:, I[side + "Ankle"], 2] = ankle_z
    return world, pos, np.full(T, float(speed))


class ScheduleTest(unittest.TestCase):
    def test_rate_and_duty_follow_the_pace(self):
        for speed, rate, duty in ((1.4, 1.9, 0.60), (3.0, 2.7, 0.38), (6.0, 3.75, 0.27)):
            world, pos, pace = straight(speed)
            plan = ff.schedule(world, pos, pace, FPS)
            downs = sorted(f.down for f in plan.falls if 0 < f.down and f.up < len(pos))
            measured = (len(downs) - 1) / ((downs[-1] - downs[0]) / FPS)
            self.assertAlmostEqual(measured, rate, delta=0.1 * rate, msg=f"{speed} m/s")
            inner = [f for f in plan.falls if 0 < f.down and f.up < len(pos)]
            cycle = 2 * FPS / ff.table(speed, ff.RATE)
            self.assertAlmostEqual(np.mean([f.up - f.down for f in inner]) / cycle, duty, delta=0.03, msg=f"{speed} m/s")

    def test_a_shorter_leg_takes_more_and_narrower_steps_at_the_same_pace(self):
        world, pos, pace = straight(3.0)
        size = 0.8
        tall, short = ff.schedule(world, pos, pace, FPS), ff.schedule(world, pos, pace, FPS, size=size)
        rate = lambda plan: (plan.phase[-1] - plan.phase[0]) / (len(pos) - 1) * FPS   # noqa: E731
        self.assertAlmostEqual(rate(short) / rate(tall), ff.table(3.0 / size ** 0.5, ff.RATE) / ff.table(3.0, ff.RATE) / size ** 0.5, places=6)
        self.assertGreater(rate(short), rate(tall))
        self.assertLess(abs(short.falls[2].place[1]), abs(tall.falls[2].place[1]))
        self.assertAlmostEqual(ff.leg_size(pose_limits.bone_lengths(1.75)), 1.0)

    def test_feet_alternate_and_do_not_overlap(self):
        world, pos, pace = straight(3.0)
        plan = ff.schedule(world, pos, pace, FPS)
        sides = [f.side for f in plan.falls]
        self.assertTrue(all(a != b for a, b in zip(sides, sides[1:])))
        for side in "lr":
            mine = [f for f in plan.falls if f.side == side]
            self.assertTrue(all(a.up <= b.down for a, b in zip(mine, mine[1:])))


class AnchorTest(unittest.TestCase):
    def test_a_read_stance_pulls_the_phase_onto_it(self):
        pace = np.full(150, 3.0)
        duty = ff.table(pace, ff.DUTY)
        phi, used = ff.phase(pace, FPS, [(40, "r")], duty)
        self.assertEqual(used, [40])
        self.assertAlmostEqual(np.mod(phi[40] - 1, 2), duty[40], places=6)     # right foot at mid-stance

    def test_between_anchors_the_rate_stays_in_range_and_a_wild_anchor_is_dropped(self):
        pace = np.full(150, 3.0)
        duty = ff.table(pace, ff.DUTY)
        free_rate = ff.table(3.0, ff.RATE) / FPS
        phi, used = ff.phase(pace, FPS, [(20, "l"), (50, "l"), (54, "r")], duty)
        self.assertEqual(used, [20, 50])                                       # the right foot 4 frames later would need a rate of 2.5
        rate = (phi[50] - phi[20]) / 30 / free_rate
        self.assertTrue(ff.RATE_RANGE[0] <= rate <= ff.RATE_RANGE[1])
        self.assertTrue(np.all(np.diff(phi) > 0))

    def test_anchored_footfalls_come_from_seen_stances(self):
        world, pos, pace = straight(3.0)
        world[38:43, I["lAnkle"], 2] = 0.08                                    # a clear stance of the left foot, read from the video
        world[38:43, I["lAnkle"], :2] = pos[40]
        seen = np.zeros(len(pos), bool)
        seen[30:50] = True
        plan = ff.schedule(world, pos, pace, FPS, seen)
        hit = [f for f in plan.falls if f.down <= 40 < f.up]
        self.assertEqual(len(hit), 1)
        self.assertEqual(hit[0].side, "l")
        self.assertTrue(hit[0].anchored)
        self.assertEqual(plan.anchors, 1)


class FootprintTest(unittest.TestCase):
    def test_on_the_path_at_mid_stance_offset_by_half_the_step_width(self):
        world, pos, pace = straight(3.0)
        plan = ff.schedule(world, pos, pace, FPS)
        half = ff.table(3.0, ff.STEP_WIDTH) / 2
        for f in plan.falls:
            self.assertAlmostEqual(f.place[0], pos[f.mid, 0], places=6)
            self.assertAlmostEqual(f.place[1], half if f.side == "l" else -half, places=6)
            np.testing.assert_allclose(f.fwd, (1.0, 0.0), atol=1e-9)
            self.assertFalse(f.read)

    def test_the_read_ankle_is_the_footprint_when_close(self):
        for offset, taken in ((0.2, True), (0.3, False)):
            world, pos, pace = straight(3.0)
            plan = ff.schedule(world, pos, pace, FPS)
            f = next(f for f in plan.falls if f.down > FPS)
            world[f.mid, I[f.side + "Ankle"]] = (*(f.place + (offset, 0.0)), 0.08)
            seen = np.ones(len(pos), bool)
            again = next(g for g in ff.schedule(world, pos, pace, FPS, seen).falls if g.mid == f.mid and g.side == f.side)
            self.assertEqual(again.read, taken, msg=f"{offset} m")
            if taken:
                np.testing.assert_allclose(again.place, f.place + (offset, 0.0))


class StretchTest(unittest.TestCase):
    def test_slow_and_on_the_ground_have_no_footfalls(self):
        T = 200
        pace = np.full(T, 3.0)
        pace[60:100] = 0.6
        present = np.ones(T, bool)
        down = np.zeros(T, bool)
        down[150:] = True
        stretches = ff.moving_stretches(pace, present, FPS, down)
        self.assertEqual(stretches, [(0, 60), (100, 150)])

    def test_short_dips_do_not_split_and_short_stretches_are_left_alone(self):
        T = 100
        pace = np.full(T, 3.0)
        pace[40:44] = 0.8
        self.assertEqual(ff.moving_stretches(pace, np.ones(T, bool), FPS), [(0, T)])
        pace = np.full(T, 0.5)
        pace[40:50] = 2.0
        self.assertEqual(ff.moving_stretches(pace, np.ones(T, bool), FPS), [])


if __name__ == "__main__":
    unittest.main()
