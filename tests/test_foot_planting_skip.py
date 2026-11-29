"""Frames in `skip` (player on the ground) must come out of foot_planting.plant_feet exactly as they went in."""
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import foot_planting
import pose_limits
from synth_poses import I

FPS = 25
FRAMES = 120


def running_figure():
    """A figure running at 4 m/s with swinging legs; returns joints (T, 20, 3), positions (T, 2) and bone lengths."""
    t = np.arange(FRAMES)
    positions = np.column_stack([t * 4.0 / FPS, np.zeros(FRAMES)])
    lengths = pose_limits.bone_lengths(1.75)
    d = np.zeros((FRAMES, 20, 3))
    for name in ("neck", "head"):
        d[:, I[name]] = [0, 0, 1]
    d[:, I["nose"]] = [1, 0, 0]
    for side, y in (("l", 1), ("r", -1)):
        d[:, I[side + "Shoulder"]] = [0, y, 0]
        d[:, I[side + "Hip"]] = [0, y, 0]
        d[:, I[side + "Elbow"]] = [0, 0, -1]
        d[:, I[side + "Wrist"]] = [0, 0, -1]
        swing = 0.5 * np.sin(2 * np.pi * t / 25 + (0 if side == "l" else np.pi))
        d[:, I[side + "Knee"]] = np.column_stack([swing, np.zeros(FRAMES), -np.ones(FRAMES)])
        d[:, I[side + "Ankle"]] = np.column_stack([-0.3 * swing, np.zeros(FRAMES), -np.ones(FRAMES)])
        d[:, I[side + "Heel"]] = [-0.5, 0, -0.8]
        d[:, I[side + "Toe"]] = [1, 0, -0.3]
    d /= np.maximum(np.linalg.norm(d, axis=2, keepdims=True), 1e-9)
    return pose_limits.build(d, lengths), positions, lengths


class SkipTest(unittest.TestCase):
    def test_frames_in_skip_are_returned_unchanged(self):
        joints, positions, lengths = running_figure()
        skip = np.zeros(FRAMES, bool)
        skip[40:80] = True
        out, *_ = foot_planting.plant_feet(joints, positions, FPS, lengths, skip=skip)
        self.assertTrue(np.array_equal(out[skip], joints[skip]))

    def test_the_other_frames_are_still_corrected(self):
        joints, positions, lengths = running_figure()
        skip = np.zeros(FRAMES, bool)
        skip[40:80] = True
        out, *_ = foot_planting.plant_feet(joints, positions, FPS, lengths, skip=skip)
        self.assertGreater(np.abs(out - joints)[~skip].max(), 0.01)


if __name__ == "__main__":
    unittest.main()
