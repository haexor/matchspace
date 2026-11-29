import unittest
from dataclasses import dataclass

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import ball_motion as bm
import ball_output as bo
import ball_physics as bp
import scene_quality as sq

FPS = 29.97          # frame rate of the source video; the scenes are read out at 25 fps
GATE_M = sq.BALL_JUMP_MS / FPS     # largest ground step per source frame that the output keeps below the viewer gate


@dataclass
class Contact:
    frame: int
    time: float
    confidence: float = 0.5


def piece(frames, p0, v=(0.0, 0.0, 0.0)):
    """Rolling piece that is at p0 in frame 0 and moves with v (m/s)."""
    fit = bp.Fit("ground", np.array(p0, float), np.array(v, float), np.zeros(3), 0.0, 0.05, 0.0)
    return {"seg": bp.Segment(int(frames[0]), int(frames[-1]) + 1, "ground", fit, 0.05, 0.0), "frames": np.asarray(frames)}


def laid_out(step_m: float, apart: int = 1, a_end: int = 40, n: int = 80):
    """Two resting pieces whose positions differ by step_m in x at the join, `apart` frames apart; returns (pieces, xyz as build writes it)."""
    pieces = [piece(range(0, a_end + 1), [0, 0, 0.11]), piece(range(a_end + apart, n), [step_m, 0, 0.11])]
    xyz = np.full((n, 3), np.nan)
    for pc in pieces:
        xyz[pc["frames"]] = pc["seg"].fit.at(pc["frames"] / FPS)
    return pieces, xyz


class SoftenJoinsTest(unittest.TestCase):
    def test_a_step_above_the_viewer_gate_is_brought_down_to_it(self):
        pieces, xyz = laid_out(1.2)                        # inside the 1.5 m that drop_discontinuous accepts
        self.assertEqual(bm.drop_discontinuous(pieces, FPS), 0)
        self.assertEqual(bm.soften_joins(xyz, pieces, FPS), 1)
        self.assertAlmostEqual(float(np.linalg.norm(xyz[41, :2] - xyz[40, :2])), GATE_M)

    def test_the_path_stays_continuous_and_only_the_start_of_the_next_piece_moves(self):
        pieces, xyz = laid_out(1.2)
        before = xyz.copy()
        bm.soften_joins(xyz, pieces, FPS)
        np.testing.assert_array_equal(xyz[:41], before[:41])
        np.testing.assert_array_equal(xyz[41 + bm.SOFTEN_FRAMES:], before[41 + bm.SOFTEN_FRAMES:])
        self.assertTrue((np.abs(np.diff(xyz[:, 0])) <= 1.2).all())
        self.assertTrue((xyz[41:41 + bm.SOFTEN_FRAMES, 0] < before[41:41 + bm.SOFTEN_FRAMES, 0]).all())
        np.testing.assert_array_equal(xyz[:, 1:], before[:, 1:])

    def test_the_fade_does_not_push_a_fast_following_piece_over_the_limit(self):
        pieces = [piece(range(0, 41), [0, 0, 0.11]), piece(range(41, 80), [1.25 * GATE_M - 0.98 * sq.BALL_JUMP_MS * 41 / FPS, 0, 0.11], v=(0.98 * sq.BALL_JUMP_MS, 0, 0))]   # at 1.25 m/frame x gate at frame 41, then 98 % of the gate per frame
        xyz = np.full((80, 3), np.nan)
        for pc in pieces:
            xyz[pc["frames"]] = pc["seg"].fit.at(pc["frames"] / FPS)
        self.assertEqual(bm.drop_discontinuous(pieces, FPS), 0)
        self.assertEqual(bm.soften_joins(xyz, pieces, FPS), 1)
        self.assertLessEqual(float(np.linalg.norm(np.diff(xyz[40:, :2], axis=0), axis=1).max()), GATE_M + 1e-9)

    def test_a_step_below_the_gate_is_left_alone(self):
        pieces, xyz = laid_out(0.9 * GATE_M)
        before = xyz.copy()
        self.assertEqual(bm.soften_joins(xyz, pieces, FPS), 0)
        np.testing.assert_array_equal(xyz, before)

    def test_the_limit_comes_from_the_gate_constant(self):
        pieces, xyz = laid_out(0.5)                        # 15 m/s: fine at the gate of 25 m/s
        self.assertEqual(bm.soften_joins(xyz, pieces, FPS), 0)
        saved, sq.BALL_JUMP_MS = sq.BALL_JUMP_MS, 10.0
        try:
            pieces, xyz = laid_out(0.5)
            self.assertEqual(bm.soften_joins(xyz, pieces, FPS), 1)
        finally:
            sq.BALL_JUMP_MS = saved

    def test_a_hole_of_two_frames_may_hold_twice_the_step(self):
        pieces, xyz = laid_out(1.5, apart=2)               # 1.5 m over two frames: 0.75 m per frame, under the 0.834 m of the gate
        self.assertEqual(bm.soften_joins(xyz, pieces, FPS), 0)
        pieces, xyz = laid_out(1.9, apart=2)               # 0.95 m per frame
        self.assertEqual(bm.soften_joins(xyz, pieces, FPS), 1)
        self.assertAlmostEqual(float(np.linalg.norm(xyz[42, :2] - xyz[40, :2])), 2 * GATE_M)

    def test_height_alone_is_not_a_ground_step(self):
        pieces = [piece(range(0, 41), [0, 0, 0.11]), piece(range(41, 80), [0, 0, 1.0])]
        xyz = np.full((80, 3), np.nan)
        for pc in pieces:
            xyz[pc["frames"]] = pc["seg"].fit.at(pc["frames"] / FPS)
        self.assertEqual(bm.soften_joins(xyz, pieces, FPS), 0)

    def test_pieces_far_apart_are_not_a_join(self):
        pieces, xyz = laid_out(5.0, apart=20)
        self.assertEqual(bm.soften_joins(xyz, pieces, FPS), 0)

    def test_a_missing_position_is_not_a_step(self):
        pieces, xyz = laid_out(1.2)
        xyz[40] = np.nan
        self.assertEqual(bm.soften_joins(xyz, pieces, FPS), 0)

    def test_what_remains_of_an_accepted_join_never_trips_the_viewer_gate_at_the_output_rate(self):
        softened = 0
        for step in np.arange(0.0, 1.6, 0.05):
            for a_end in range(40, 46):                    # the join falls on every phase of the 25 fps output
                pieces, xyz = laid_out(float(step), a_end=a_end)
                if bm.drop_discontinuous(pieces, FPS):
                    continue
                softened += bm.soften_joins(xyz, pieces, FPS)
                out = bo.sample(xyz, int(len(xyz) / FPS * 25), FPS / 25)
                self.assertEqual(sq.ball_jumps(out[:, None, :2], 0, 25.0), 0, f"step {step:.2f} m, join after frame {a_end}")
        self.assertGreater(softened, 20)


class BuildWiringTest(unittest.TestCase):
    """bm.build runs the softening: a track in which the pieces on both sides of a contact miss each other by 1.2 m leaves it below the gate."""

    def test_build_softens_the_join(self):
        n, contact = 60, 30
        fits = [bp.Fit("ground", np.array([0.0, 0.0, 0.11]), np.zeros(3), np.zeros(3), 0.0, 0.05, 0.0),
                bp.Fit("ground", np.array([1.2, 0.0, 0.11]), np.zeros(3), np.zeros(3), 0.0, 0.05, 0.0)]

        def segment_track(origins, dirs, t, ranges, frames):
            fit = fits[0 if frames[0] < contact else 1]
            return [bp.Segment(int(frames[0]), int(frames[-1]) + 1, "ground", fit, 0.05, 0.0)]

        saved = bm.observations, bm.prune_flight_contacts, bm.ball_physics.segment_track
        bm.observations = lambda cam, pix: (np.zeros((n, 3)), np.tile([0.0, 1.0, 0.0], (n, 1)), np.full(n, 30.0))
        bm.prune_flight_contacts = lambda *args: [Contact(contact, contact / FPS)]
        bm.ball_physics.segment_track = segment_track
        try:
            motion = bm.build(None, np.tile([0.0, 100.0, 100.0], (n, 1)), [], FPS)
        finally:
            bm.observations, bm.prune_flight_contacts, bm.ball_physics.segment_track = saved
        steps = np.linalg.norm(np.diff(motion.xyz[:, :2], axis=0), axis=1)
        self.assertEqual(int(np.isnan(motion.xyz[:, 0]).sum()), 0)
        self.assertGreater(steps.max(), 0.0)
        self.assertLessEqual(steps.max(), GATE_M + 1e-9)


if __name__ == "__main__":
    unittest.main()
