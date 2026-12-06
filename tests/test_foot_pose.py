"""foot_pose: the foot from the step phase (feature 027 T028, research R6)."""
import unittest

import numpy as np

from tests import helpers
from tests.test_gait_measure import FPS, jog
import foot_planting
import foot_pose
import gait_measure as gm
import joint_angles
import joint_ranges
import pose_limits
import visible_faults
from synth_poses import I

LENGTHS = pose_limits.bone_lengths(1.75)

DORSI_MAX = 30.0


def walk(speed=1.5, seconds=4.0):
    """A synthetic walk along x with the template's bone lengths: the jog fixture's footprints (stance 60 % of the cycle), the upper body
    lowered so the legs reach, the knees solved for the leg lengths. Returns grounded joints (T, 20, 3) and ground positions (T, 2)."""
    grounded, pos = jog(seconds=seconds, speed=speed, step_frames=14, stance_frames=17, dip=0.03)
    upper = [i for n, i in I.items() if not n[1:] in ("Knee", "Ankle", "Heel", "Toe")]
    grounded[:, upper, 2] -= 0.03
    world = grounded.copy()
    world[:, :, :2] += pos[:, None, :]
    for side in "lr":
        knee, ankle = foot_planting.reach_leg(world, side, world[:, I[side + "Ankle"]], LENGTHS)
        world[:, I[side + "Knee"]], world[:, I[side + "Ankle"]] = knee, ankle
    world[:, :, :2] -= pos[:, None, :]
    return world, pos


def standing(frames=40):
    joints = pose_limits.build(pose_limits.directions_of(helpers.standing(frames)), LENGTHS)
    return joints, np.zeros((frames, 2))


def pitch(joints, side):
    """The foot's angle above the ground (degrees, toes up positive)."""
    f = joints[:, I[side + "Toe"]] - joints[:, I[side + "Heel"]]
    return np.degrees(np.arctan2(f[:, 2], np.linalg.norm(f[:, :2], axis=1)))


def mid(measure, band):
    lo, hi = foot_pose.gait_nature.RANGES[measure][band]
    return 0.5 * (lo + hi)


class PhasesTest(unittest.TestCase):
    def test_a_still_player_stands(self):
        ph, bands = foot_pose.phases(*standing(), FPS)
        for side in "lr":
            self.assertTrue((ph[side] == "none").all())
        self.assertTrue(all(b is None for b in bands))

    def test_a_walk_has_landing_stance_push_off_and_swing_in_their_shares(self):
        joints, pos = walk()
        ph, bands = foot_pose.phases(joints, pos, FPS)
        world = joints.copy()
        world[:, :, :2] += pos[:, None, :]
        _, stand = gm.stances(world, pos, np.ones(len(pos), bool), FPS, I)
        self.assertIn("walk", set(bands))
        for side in "lr":
            p = ph[side]
            self.assertTrue({"landing", "stance", "pushOff", "swing"} <= set(p))
            for a, b in foot_pose.segments(stand[side] & (p != "none"), 1):
                n = b - a
                if a == 0 or b == len(p):
                    continue
                self.assertEqual(list(p[a:b]).count("landing"), max(1, round(0.15 * n)))
                self.assertLessEqual(list(p[a:b]).count("pushOff"), max(1, round(0.25 * n)))
                self.assertEqual(p[a], "landing")
                self.assertEqual(p[b - 1], "pushOff")
            self.assertTrue((p[~stand[side] & (p != "none")] == "swing").all())


class ApplyTest(unittest.TestCase):
    def setUp(self):
        self.joints, self.pos = walk()
        self.ph, self.bands = foot_pose.phases(self.joints, self.pos, FPS)
        self.out = foot_pose.apply(self.joints, self.pos, self.ph, self.bands, LENGTHS)
        self.angles = joint_angles.angles(self.out)

    def frames(self, side, name):
        return np.flatnonzero(self.ph[side] == name)

    def test_landing_puts_the_toes_up_by_the_band_angle(self):
        for side in "lr":
            firsts = [a for a in self.frames(side, "landing") if a > 0 and self.ph[side][a - 1] != "landing"]
            self.assertTrue(firsts)
            for a in firsts:
                self.assertAlmostEqual(pitch(self.out[a:a + 1], side)[0], mid("landing", self.bands[a]), delta=1.0)

    def test_stance_is_flat_unless_the_ankle_needs_the_heel_up(self):
        for side in "lr":
            k = self.frames(side, "stance")
            p = pitch(self.out[k], side)
            self.assertTrue((p <= 0.01).all())
            self.assertGreater(np.mean(np.abs(p) < 0.5), 0.5)

    def test_the_ankle_never_passes_its_dorsiflexion_and_the_heel_rises_in_push_off(self):
        for side in "lr":
            dorsi = self.angles[f"ankle.dorsiflexion.{side}"]
            contact = np.isin(self.ph[side], ("landing", "stance", "pushOff"))
            self.assertLessEqual(float(np.nanmax(dorsi[contact])), DORSI_MAX)
            lasts = [b for b in self.frames(side, "pushOff") if b + 1 < len(self.out) and self.ph[side][b + 1] != "pushOff"]
            self.assertTrue(lasts)
            for b in lasts:
                self.assertLess(pitch(self.out[b:b + 1], side)[0], -0.5 * mid("pushOff", self.bands[b]))

    def test_the_swinging_foot_relaxes(self):
        for side in "lr":
            values = []
            for a, b in foot_pose.segments(self.ph[side] == "swing", 1):
                if a > 0 and b < len(self.out):
                    k = a + int(round(0.4 * (b - a + 1))) - 1
                    values.append(float(self.angles[f"ankle.dorsiflexion.{side}"][k] - self.angles[f"ankle.plantarflexion.{side}"][k]))
            self.assertTrue(values)
            self.assertAlmostEqual(float(np.median(values)), np.degrees(foot_pose.RELAX), delta=3.0)

    def test_the_foot_is_never_below_the_ground_and_keeps_its_lengths(self):
        for side in "lr":
            for j in ("Heel", "Toe"):
                self.assertGreaterEqual(float(self.out[:, I[side + j], 2].min()), -1e-6)
            for j, parent in (("Heel", "Ankle"), ("Toe", "Heel"), ("Knee", "Hip"), ("Ankle", "Knee")):
                d = np.linalg.norm(self.out[:, I[side + j]] - self.out[:, I[side + parent]], axis=1)
                np.testing.assert_allclose(d, LENGTHS[side + j], atol=1e-6)

    def test_standing_feet_stay_where_they_are(self):
        joints, pos = standing()
        ph, bands = foot_pose.phases(joints, pos, FPS)
        out = foot_pose.apply(joints, pos, ph, bands, LENGTHS)
        for side in "lr":
            for j in ("Heel", "Toe"):
                drift = np.linalg.norm(out[:, I[side + j]] - out[0, I[side + j]], axis=1)
                self.assertLess(float(drift.max()), 1e-3)
            self.assertLess(abs(float(pitch(out, side).max())), 0.5)

    def test_a_trusted_reading_is_kept(self):
        trust = np.ones(len(self.joints))
        out = foot_pose.apply(self.joints, self.pos, self.ph, self.bands, LENGTHS, trust=trust)
        np.testing.assert_allclose(out, self.joints, atol=1e-9)

    def test_trusted_reading_is_kept_when_the_ankles_cross(self):
        joints, pos = walk()
        joints[:, I["lAnkle"], 1] = joints[:, I["rAnkle"], 1] - 0.3
        ph, bands = foot_pose.phases(joints, pos, FPS)
        trust = np.ones(len(joints))
        seen = {side: np.ones(len(joints), bool) for side in "lr"}
        out = foot_pose.apply(joints, pos, ph, bands, LENGTHS, trust=trust, seen=seen)
        np.testing.assert_allclose(out, joints, atol=1e-9)

    def test_a_seen_foot_stays_put_while_the_unseen_foot_uncrosses(self):
        joints, pos = walk()
        _, left, _ = foot_pose._frames(joints)
        joints[:, I["lAnkle"]] = joints[:, I["rAnkle"]] - left * 0.3
        ph, bands = foot_pose.phases(joints, pos, FPS)
        seen = {"l": np.ones(len(joints), bool), "r": np.zeros(len(joints), bool)}
        out = foot_pose.apply(joints, pos, ph, bands, LENGTHS, seen=seen)
        np.testing.assert_allclose(out[:, [I["lAnkle"], I["lHeel"], I["lToe"]]],
                                   joints[:, [I["lAnkle"], I["lHeel"], I["lToe"]]], atol=1e-9)
        _, left, _ = foot_pose._frames(out)
        before = np.sum((joints[:, I["lAnkle"]] - joints[:, I["rAnkle"]]) * left, axis=1)
        after = np.sum((out[:, I["lAnkle"]] - out[:, I["rAnkle"]]) * left, axis=1)
        self.assertTrue(np.any(after > before + 1e-8))

    def test_phase_compatible_planted_feet_are_not_displaced(self):
        joints, pos = standing()
        ph, bands = foot_pose.phases(joints, pos, FPS)
        for side in "lr":
            joints[:, I[side + "Toe"]] = joints[:, I[side + "Heel"]] + foot_pose.heading(joints, side) * LENGTHS[side + "Toe"]
        out = foot_pose.apply(joints, pos, ph, bands, LENGTHS)
        np.testing.assert_allclose(out, joints, atol=1e-9)

    def test_lying_players_keep_their_feet(self):
        skip = np.ones(len(self.joints), bool)
        out = foot_pose.apply(self.joints, self.pos, self.ph, self.bands, LENGTHS, skip=skip)
        np.testing.assert_allclose(out, self.joints, atol=1e-9)



class UncrossTest(unittest.TestCase):
    def test_crossed_ankles_of_a_moving_player_are_moved_apart(self):
        joints, pos = walk()
        world = joints.copy()
        world[:, :, :2] += pos[:, None, :]
        frames = slice(40, 52)
        target = world[frames, I["lAnkle"]] + np.array([0.0, -0.3, 0.0])     # left ankle 10 cm right of the right one
        knee, ankle = foot_planting.reach_leg(world[frames], "l", target, LENGTHS)
        joints[frames, I["lKnee"]], joints[frames, I["lAnkle"]] = knee - np.pad(pos[frames], ((0, 0), (0, 1))), \
            ankle - np.pad(pos[frames], ((0, 0), (0, 1)))
        moving = np.ones(len(joints), bool)
        self.assertTrue(visible_faults.legs_crossed(joints, moving)[0][frames].all())
        ph, bands = foot_pose.phases(joints, pos, FPS)
        out = foot_pose.apply(joints, pos, ph, bands, LENGTHS)
        self.assertFalse(visible_faults.legs_crossed(out, moving)[0].any())
        for side in "lr":
            for j, parent in (("Knee", "Hip"), ("Ankle", "Knee")):
                d = np.linalg.norm(out[:, I[side + j]] - out[:, I[side + parent]], axis=1)
                np.testing.assert_allclose(d, LENGTHS[side + j], atol=1e-6)
        step = lambda j: np.linalg.norm(np.diff(j[:, I["lAnkle"]], axis=0), axis=1).max()  # noqa: E731
        self.assertLessEqual(float(step(out)), float(step(joints)))     # the correction eases in: no jump beyond the input's


if __name__ == "__main__":
    unittest.main()
