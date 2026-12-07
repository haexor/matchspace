"""viewer_body_lines: the report lines of forearm or hand in the trunk and of the joint range rule (027 US4)."""
import unittest

from tests import helpers  # noqa: F401  (makes tools/ importable)
import viewer_body_lines as vb


def _arms(inside, frames=10, worst=()):
    return {"tolerance": 0.005, "frames": frames, "inside": inside, "share": inside / frames, "worst": list(worst)}


def _range(violating, frames=10, worst=()):
    return {"tolerance": 3, "frames": frames, "violating": violating, "share": violating / frames, "worst": list(worst)}


class ArmTrunkLinesTest(unittest.TestCase):
    def test_lists_only_figures_with_frames_inside_and_the_total(self):
        deep = {"frame": 12, "side": "r", "part": "hand", "depth": 0.031}
        lines = vb.arm_trunk_lines({"figures": [{"id": "a", "armInTrunk": _arms(0)}, {"id": "b", "armInTrunk": _arms(3, worst=[deep])}]})
        self.assertEqual(len(lines), 3)
        self.assertIn("b    3/10  frames  30.0%  deepest: frame 12 hand.r 3.1 cm", lines[1])
        self.assertEqual(lines[-1], "arms in the trunk total: 3 of 20 figure frames (15.0%)")

    def test_says_nothing_without_the_measure(self):
        self.assertEqual(vb.arm_trunk_lines({"figures": [{"id": "a"}]}), [])


class JointRangeLinesTest(unittest.TestCase):
    def test_lists_the_largest_excesses(self):
        worst = [{"joint": "forearm", "direction": "pronation", "side": "l", "excess": 12.5, "frame": 40},
                 {"joint": "neck", "direction": "rotation", "side": None, "excess": 4, "frame": 8}]
        lines = vb.joint_range_lines({"figures": [{"id": "own-5", "jointRange": _range(2, worst=worst)}]})
        self.assertIn("forearm.pronation.l +12.5° (frame 40), neck.rotation +4° (frame 8)", lines[1])
        self.assertEqual(lines[-1], "joint range total: 2 of 10 figure frames (20.0%)")


if __name__ == "__main__":
    unittest.main()
