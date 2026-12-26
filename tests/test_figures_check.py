import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import body_pose as bp
from figures import check, spacing

FRAMES = 60


def runner() -> tuple[dict, np.ndarray]:
    """Movement of an upright runner (4 m/s) without a fault, and readings that agree."""
    x = np.arange(FRAMES) * 4.0 / check.FPS
    hip = np.column_stack([x, np.zeros(FRAMES), np.full(FRAMES, 0.9)])
    joints = np.repeat(hip[:, None], 22, axis=1)
    for joint, height in {12: 1.5, 15: 1.65, 16: 1.4, 17: 1.4, 18: 1.1, 19: 1.1, 4: 0.5, 5: 0.5, 7: 0.1, 8: 0.1}.items():
        joints[:, joint, 2] = height
    soles = np.zeros((FRAMES, 4, 3))                       # both feet stand still on the grass
    readings = np.full((FRAMES, 70, 3), np.nan)
    for pairs in check.LIMBS:
        for joint, point in zip(*pairs):
            readings[:, point] = joints[:, joint] - hip
    motion = {"seen": np.ones(FRAMES, bool), "sole": soles, "hip": hip, "joints": joints, "low": np.zeros(FRAMES), "error": np.ones(FRAMES)}
    return motion, readings


class MeasureTest(unittest.TestCase):
    def test_a_good_movement_passes(self):
        values = check.measure(*runner())
        self.assertEqual([name for name, limit in check.LIMITS.items() if values[name] > limit], [])
        self.assertEqual((values["seen"], values["speed"], values["image"], values["lean"]), (100, 4.0, 1.0, 0))

    def test_each_fault_shows_in_its_number(self):
        motion, readings = runner()
        motion["sole"][:, :2, 0] = motion["hip"][:, :1]    # the left foot glides along
        motion["low"][20:40] = 0.1
        motion["joints"][:, 18, 2] = 1.7                   # an upper arm points up instead of down
        motion["joints"][:6, 15, 2] = 0.1                  # upside down
        values = check.measure(motion, readings)
        self.assertEqual(values["upside"], 10)
        self.assertEqual((values["glide"], values["both"], values["hover"]), (100, 0, 20))
        self.assertAlmostEqual(values["off"], 100 / len(check.LIMBS), places=1)

    def test_a_player_who_is_suddenly_somewhere_else_is_noticed(self):
        motion, readings = runner()
        motion["hip"][30:, 0] += 1.5
        self.assertAlmostEqual(check.measure(motion, readings)["jump"], 1.66)

    def test_the_pace_of_a_short_scene_is_not_smoothed_away(self):
        motion, readings = runner()
        short = {name: values[:5] for name, values in motion.items()}
        self.assertEqual(check.measure(short, readings[:5])["speed"], 4.0)

    def test_a_player_nobody_saw_has_numbers_too(self):
        motion, readings = runner()
        motion["seen"][:] = False
        self.assertEqual([check.measure(motion, readings)[name] for name in ("seen", "image", "off")], [0, 0.0, 0.0])


class SpacingTest(unittest.TestCase):
    def test_two_in_one_place_are_led_apart_and_a_third_stays(self):
        motion, _ = runner()
        third = motion["joints"] + [0, 10, 0]
        joints = np.stack([motion["joints"], motion["joints"] + [0, 0.05, 0], third], axis=1)
        shift, line = spacing.shifts(joints, joints[:, :, 0, :2])
        self.assertGreater(np.abs(shift[:, :2]).max(), 0.05)
        self.assertEqual(np.abs(shift[:, 2]).max(), 0)
        self.assertIn("after (0,", line)


if __name__ == "__main__":
    unittest.main()
