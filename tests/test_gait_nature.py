"""gait_nature: gait naturalness against published norms per speed band (feature 027, T012)."""
import json
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
from tests.gait_walker import FPS, runner, walker
import gait_nature as gn
from synth_poses import I


def summary(world, pos):
    res = gn.player_nature(world, pos, FPS, I)
    moving = {b: int(m.sum()) for b, m in res["moving"].items()}
    crouched = {b: int((res["crouch"] & m).sum()) for b, m in res["moving"].items()}
    return res, gn.bands_summary(res["steps"], crouched, moving)


class GaitNatureTest(unittest.TestCase):
    def test_a_natural_walk_is_inside_every_range(self):
        _, s = summary(*walker())
        for m in gn.MEASURES:
            with self.subTest(measure=m):
                self.assertIsNotNone(s["walk"][m])
                self.assertGreaterEqual(s["walk"][m]["inside"], 0.9, s["walk"][m])
        self.assertEqual(s["walk"]["crouch"]["share"], 0.0)

    def test_a_natural_run_is_inside_every_range(self):
        _, s = summary(*runner())
        for m in gn.MEASURES:
            with self.subTest(measure=m):
                self.assertGreaterEqual(s["run"][m]["inside"], 0.9, s["run"][m])
        self.assertEqual(s["run"]["crouch"]["share"], 0.0)

    def test_a_crouched_walk_fails_crouch_and_the_stance_knee(self):
        _, s = summary(*walker(pelvis=0.83))
        self.assertGreater(s["walk"]["crouch"]["share"], 0.5)
        self.assertLess(s["walk"]["stanceKnee"]["inside"], 0.5)

    def test_toes_folded_at_push_off_are_outside(self):
        _, s = summary(*walker(push=0))
        self.assertLess(s["walk"]["pushOff"]["median"], 0)
        self.assertLess(s["walk"]["pushOff"]["inside"], 0.5)

    def test_arms_in_step_with_the_legs_fail_arm_swing(self):
        _, s = summary(*walker(arms=-1))
        self.assertLess(s["walk"]["armSwing"]["median"], 45)
        self.assertEqual(s["walk"]["armSwing"]["inside"], 0.0)

    def test_still_arms_count_as_not_swinging(self):
        _, s = summary(*walker(arms=0))
        self.assertEqual(s["walk"]["armSwing"]["inside"], 0.0)

    def test_strides_with_the_ball_at_the_feet_leave_the_arm_swing_out(self):
        world, pos = walker(arms=-1)
        res = gn.player_nature(world, pos, FPS, I, ball=pos + [0.5, 0.0])
        arms = [s for s in res["steps"] if s["armAction"]]
        self.assertTrue(arms)
        self.assertTrue(all(np.isnan(s["armSwing"]) for s in arms))
        far = gn.player_nature(world, pos, FPS, I, ball=pos + [10.0, 0.0])
        self.assertFalse(any(s["armAction"] for s in far["steps"]))

    def test_a_raised_hand_leaves_its_strides_out_and_keeps_the_others(self):
        world, pos = walker()
        world = world.copy()
        T = len(world)
        world[: T // 2, I["rWrist"], 2] = world[: T // 2, I["rShoulder"], 2] + 0.2
        res = gn.player_nature(world, pos, FPS, I)
        early = [s for s in res["steps"] if s["frames"][1] < T // 2 - FPS]
        late = [s for s in res["steps"] if s["frames"][0] > T // 2]
        self.assertTrue(early and late)
        self.assertTrue(all(s["armAction"] and np.isnan(s["armSwing"]) for s in early))
        self.assertTrue(any(np.isfinite(s["armSwing"]) for s in late))

    def turned_feet(self, degrees):
        """The walker with each foot turned about its heel on the ground, + out (the walk goes along +x, the left foot is at +y)."""
        world, pos = walker()
        world = world.copy()
        for side, sign in (("l", 1), ("r", -1)):
            a = np.radians(sign * degrees)
            v = world[:, I[side + "Toe"], :2] - world[:, I[side + "Heel"], :2]
            world[:, I[side + "Toe"], :2] = world[:, I[side + "Heel"], :2] + np.column_stack(
                [v[:, 0] * np.cos(a) - v[:, 1] * np.sin(a), v[:, 0] * np.sin(a) + v[:, 1] * np.cos(a)])
        return world, pos

    def test_the_foot_along_the_leg_is_inside_and_a_turned_in_foot_is_not(self):
        _, s = summary(*walker())
        self.assertLess(abs(s["walk"]["footAlign"]["median"]), 3)
        _, s = summary(*self.turned_feet(12))
        self.assertAlmostEqual(s["walk"]["footAlign"]["median"], 12, delta=3)
        self.assertEqual(s["walk"]["footAlign"]["inside"], 1.0)
        _, s = summary(*self.turned_feet(-30))
        self.assertAlmostEqual(s["walk"]["footAlign"]["median"], -30, delta=3)
        self.assertEqual(s["walk"]["footAlign"]["inside"], 0.0)

    def test_a_band_with_few_steps_is_not_judged(self):
        _, s = summary(*walker(seconds=1.6))
        self.assertLess(s["walk"]["steps"], gn.MIN_STEPS)
        self.assertIsNone(s["walk"]["stanceKnee"])

    def test_the_same_input_gives_the_same_numbers(self):
        a = summary(*walker())[1]
        b = summary(*walker())[1]
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))

    def test_scene_rules_mark_crouched_frames_and_failing_steps(self):
        w1, p1 = walker(pelvis=0.83)
        w2, p2 = walker()
        world = np.stack([w1, w2], axis=1)
        ground = np.stack([p1, p2], axis=1)
        nature = gn.scene_nature(world, ground, np.ones(ground.shape[:2], bool), FPS, I)
        self.assertGreater(nature["crouch"], 0.05)
        crouch, gait, value, label = gn.rules(nature, ground.shape[:2])
        self.assertTrue(crouch[:, 0].any())
        self.assertFalse(crouch[:, 1].any())
        self.assertTrue(gait[:, 0].any())
        self.assertIn("stanceKnee walk", next(x for x in label[:, 0] if x))

    def test_a_natural_scene_breaks_no_rule(self):
        w, p = walker()
        nature = gn.scene_nature(w[:, None], p[:, None], np.ones((len(p), 1), bool), FPS, I)
        crouch, gait, _, _ = gn.rules(nature, (len(p), 1))
        self.assertFalse(crouch.any() or gait.any())

    def test_share_thresholds_use_full_precision(self):
        steps = [{"band": "walk", **{m: np.nan for m in gn.MEASURES}, "stanceKnee": 10.0} for _ in range(2001)]
        for step in steps[1800:]:
            step["stanceKnee"] = 30.0
        bands = gn.bands_summary(steps, {}, {})
        self.assertAlmostEqual(bands["walk"]["stanceKnee"]["inside"], 1800 / 2001)
        self.assertIn(("walk", "stanceKnee"), gn.failing(bands))
        exact_steps = [{"band": "walk", **{m: np.nan for m in gn.MEASURES}, "stanceKnee": 10.0} for _ in range(10)]
        exact_steps[-1]["stanceKnee"] = 30.0
        exact = gn.bands_summary(exact_steps, {}, {})
        self.assertEqual(exact["walk"]["stanceKnee"]["inside"], 0.9)
        self.assertNotIn(("walk", "stanceKnee"), gn.failing(exact))

    def test_crouch_rule_uses_full_precision_at_five_percent(self):
        crouched = np.zeros(2010, bool)
        crouched[:101] = True
        nature = {"crouch": 101 / 2010, "players": {0: {"crouch": crouched}}, "steps": [], "bands": {}}
        self.assertTrue(gn.rules(nature, (2010, 1))[0][:, 0].any())
        crouched[100] = False
        nature["crouch"] = 100 / 2000
        self.assertFalse(gn.rules(nature, (2010, 1))[0][:, 0].any())


if __name__ == "__main__":
    unittest.main()
