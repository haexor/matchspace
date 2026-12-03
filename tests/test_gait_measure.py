"""gait_measure: planted share, slip, bounce, cadence and jitter of a stored motion (023 T006)."""
import math
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import gait_measure as gm
from synth_poses import NAMES

I = {n: i for i, n in enumerate(NAMES)}
FPS = 25


def jog(seconds=6.0, speed=3.0, step_frames=10, stance_frames=8, dip=0.06, slide=0.0, noise=0.0):
    """A synthetic run along x: each foot stands `stance_frames` of every double step (2 × step_frames) on its footprint (or slides
    forward at `slide` m/s), the pelvis is lowest at mid-stance by `dip` peak to peak. Returns grounded joints (T, 20, 3) and ground
    positions (T, 2)."""
    T = int(seconds * FPS)
    t = np.arange(T)
    pos = np.column_stack([speed * t / FPS, np.zeros(T)])
    if noise:
        pos = pos + np.random.default_rng(1).normal(0, noise, pos.shape)
    world = np.zeros((T, 20, 3))
    cycle = 2 * step_frames
    for side, offset, y in (("l", 0, 0.1), ("r", step_frames, -0.1)):
        for f in t:
            k = (f - offset) // cycle
            into = (f - offset) - k * cycle
            mid = k * cycle + offset + stance_frames // 2
            if into < stance_frames:                                   # stance on the footprint
                x = speed * mid / FPS + slide * (into - stance_frames / 2) / FPS
                z = 0.08
            else:                                                      # swing to the next footprint
                share = (into - stance_frames) / (cycle - stance_frames)
                x0, x1 = speed * mid / FPS, speed * (mid + cycle) / FPS
                x = x0 + (x1 - x0) * share
                z = 0.08 + 0.2 * math.sin(math.pi * share)
            world[f, I[side + "Ankle"]] = (x, y, z)
            world[f, I[side + "Heel"]] = (x - 0.05, y, z - 0.06)
            world[f, I[side + "Toe"]] = (x + 0.15, y, z - 0.06)
    # pelvis: lowest at every mid-stance (frames offset + stance/2 + n × step_frames)
    height = 0.95 + dip / 2 * np.cos(2 * math.pi * (t - stance_frames // 2 - step_frames / 2) / step_frames)
    for name, dy, dz in (("pelvis", 0, 0), ("lHip", 0.1, 0), ("rHip", -0.1, 0), ("neck", 0, 0.55), ("head", 0, 0.7),
                         ("lShoulder", 0.18, 0.5), ("rShoulder", -0.18, 0.5), ("lElbow", 0.22, 0.25), ("rElbow", -0.22, 0.25),
                         ("lWrist", 0.24, 0.02), ("rWrist", -0.24, 0.02)):
        world[:, I[name]] = np.column_stack([pos[:, 0], np.full(T, dy), height + dz])
    for side in "lr":
        world[:, I[side + "Knee"]] = (world[:, I[side + "Hip"]] + world[:, I[side + "Ankle"]]) / 2
    grounded = world.copy()
    grounded[:, :, :2] -= pos[:, None, :]
    return grounded, pos


class GaitTest(unittest.TestCase):
    def test_a_jog_on_still_feet_is_planted_carried_and_bounces_at_mid_stance(self):
        g = gm.player_gait(*jog(), FPS, I)
        self.assertAlmostEqual(g["plantedShare"]["jog"], 0.4, delta=0.06)
        self.assertLess(g["slip"], 0.05)
        self.assertAlmostEqual(g["bounce"]["jog"], 0.06, delta=0.01)
        self.assertTrue(gm.MIDDLE[0] <= g["bounce"]["phase"] <= gm.MIDDLE[1])
        self.assertGreaterEqual(g["bounce"]["inRange"], 0.8)
        self.assertGreaterEqual(g["cadence"]["within15"], 0.8)
        self.assertIsNone(g["plantedShare"]["sprint"])                 # fewer than MIN_STEPS steps in that band

    def test_sliding_feet_show_as_slip(self):
        g = gm.player_gait(*jog(slide=1.0), FPS, I)
        self.assertGreater(g["slip"], 0.5)

    def test_a_shaking_path_shows_as_jitter(self):
        calm = gm.player_gait(*jog(), FPS, I)["jitter"]["path"]
        shaky = gm.player_gait(*jog(noise=0.01), FPS, I)["jitter"]["path"]
        self.assertGreater(shaky, calm + 1.0)

    def test_scene_medians_and_the_planted_rule(self):
        g = gm.player_gait(*jog(), FPS, I)
        scene = gm.scene_gait({"a": g, "b": g})
        self.assertEqual(scene["slip"], g["slip"])
        self.assertTrue(gm.planted_ok(0.33, "jog"))
        self.assertFalse(gm.planted_ok(0.2, "jog"))
        self.assertTrue(gm.planted_ok(None, "walk"))

    def test_a_heel_rising_about_the_standing_toe_is_standing_and_not_slip(self):
        n = 20
        body = np.column_stack([3.0 * np.arange(n) / FPS, np.zeros(n)])
        toe = np.tile([0.5, 0.0, 0.0], (n, 1))
        rise = np.clip((np.arange(n) - 8) / 10, 0, 1) * 0.6                  # radians, from frame 8
        heel = toe - 0.19 * np.column_stack([np.cos(rise), np.zeros(n), -np.sin(rise)])
        stand, slip = gm.standing(heel, toe, body, FPS)
        self.assertTrue(stand[2:].all())
        self.assertEqual(float(np.nanmax(slip)), 0.0)
        heel[:, 0] += 0.04 * np.arange(n)                                    # both ends slide: that is slip
        toe[:, 0] += 0.04 * np.arange(n)
        _, slid = gm.standing(heel, toe, body, FPS)
        self.assertAlmostEqual(float(np.nanmin(slid[1:])), 1.0, places=6)

    def test_bands(self):
        self.assertEqual([gm.band_of(v) for v in (0.5, 1.5, 3.0, 6.0)], [None, "walk", "jog", "sprint"])


if __name__ == "__main__":
    unittest.main()
