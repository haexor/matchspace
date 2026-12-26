import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
from figures import fill_motion as fm

FRAMES = 120


def walker(speed: float = 3.0, frames: int = FRAMES, direction: float = 0.0, start=(0.0, 0.0)) -> dict:
    """Solved movement of somebody who walks straight ahead, upright, with swinging feet."""
    t = np.arange(frames) / fm.FPS
    ahead = np.array([np.cos(direction), np.sin(direction)])
    hip = np.column_stack([np.asarray(start) + (speed * t)[:, None] * ahead, np.full(frames, 0.93)])
    # x left, y up, z ahead of the body in pitch axes
    left, up = np.array([-ahead[1], ahead[0], 0]), np.array([0, 0, 1.0])
    root = fm.Rotation.from_matrix(np.column_stack([left, up, [*ahead, 0]])).as_rotvec()
    joints = np.zeros((frames, 22, 3))
    height = {0: 0.95, fm.NECK: 1.45, fm.HEAD: 1.6, fm.L_ANKLE: 0.08, fm.R_ANKLE: 0.08, fm.L_WRIST: 0.9, fm.R_WRIST: 0.9}
    for joint, z in height.items():
        joints[:, joint] = np.column_stack([hip[:, :2], np.full(frames, z)])
    swing = 0.3 * np.sin(2 * np.pi * 1.5 * t)[:, None] * ahead
    joints[:, fm.L_ANKLE, :2] += swing
    joints[:, fm.R_ANKLE, :2] -= swing
    return {"root": np.tile(root, (frames, 1)), "body": np.zeros((frames, 21, 3)), "hip": hip, "joints": joints, "seen": np.ones(frames, bool), "qual": np.ones(frames),
            "blind": np.zeros(frames, bool), "scale": np.float64(1.0)}


class PieceTest(unittest.TestCase):
    def test_only_well_read_people_on_their_feet_serve_as_example(self):
        motion = walker()
        motion["qual"][:50] = 0.4
        motion["joints"][90:, fm.L_WRIST, 2] = 1.7         # arms up
        pieces = fm.pieces_of(motion)
        self.assertEqual([len(p) for p in pieces], [40, 40])
        self.assertEqual(fm.pieces_of({**motion, "seen": np.zeros(FRAMES, bool)}), [])

    def test_the_mirrored_piece_walks_to_the_other_side_with_the_other_foot(self):
        piece = fm.pieces_of(walker(direction=0.5))[0]
        other = piece.mirrored()
        np.testing.assert_allclose(other.heading, -piece.heading, atol=1e-9)
        np.testing.assert_allclose(other.hip[:, 1], -piece.hip[:, 1])
        np.testing.assert_allclose(other.joints[:, fm.L_ANKLE, 0], piece.joints[:, fm.R_ANKLE, 0])
        np.testing.assert_allclose(other.mirrored().root, piece.root, atol=1e-9)


class GapTest(unittest.TestCase):
    def test_short_gaps_stay_and_jumping_readings_belong_to_the_gap(self):
        blind = np.zeros(100, bool)
        blind[10:15] = blind[40:60] = True
        place = np.zeros((100, 2))
        self.assertEqual(fm.gaps(blind, place), [(40, 60)])
        place[63:] = 2.0                                   # jumps shortly after the player is back
        self.assertEqual(fm.gaps(blind, place), [(40, 64)])
        place[35:] += 2.0
        self.assertEqual(fm.gaps(blind, place), [(35, 64)])


class FillTest(unittest.TestCase):
    def setUp(self):
        self.library = fm.Library([p for speed in (0.5, 1.5, 3.0, 5.0) for p in fm.pieces_of(walker(speed))])

    def fill(self, start, end, direction=1.0):
        motion = walker(3.0, direction=direction, start=(5, 5))
        track = motion["hip"][:, :2].copy()
        motion["hip"][start:end], motion["root"][start:end] = 0, 0        # nobody read them there
        motion["joints"][start:end] = 0
        filler = fm.Filler(self.library, motion, track, None)
        filler.fill(start, end)
        return filler, track

    def test_a_gap_follows_the_path_at_its_pace_without_a_jump(self):
        filler, track = self.fill(40, 90)
        self.assertEqual(np.flatnonzero(filler.use).tolist(), list(range(40, 90)))
        self.assertLess(np.linalg.norm(filler.hip[:, :2] - track, axis=1).max(), 0.4)
        self.assertLess(np.linalg.norm(np.diff(filler.hip[:, :2], axis=0), axis=1).max(), 0.2)     # 3 m/s are 0.12 m per frame
        np.testing.assert_allclose(fm.heading(filler.root[40:90]), 1.0, atol=0.1)

    def test_gaps_at_the_ends_of_the_scene(self):
        for start, end in ((0, 40), (80, FRAMES)):
            filler, track = self.fill(start, end)
            self.assertFalse(np.isnan(filler.hip).any())
            self.assertLess(np.linalg.norm(filler.hip[:, :2] - track, axis=1).max(), 0.4)

    def test_a_standing_player_looks_at_the_ball(self):
        motion = walker(0.0)
        track = motion["hip"][:, :2].copy()
        library = fm.Library(fm.pieces_of(walker(0.0)))
        filler = fm.Filler(library, motion, track, np.tile([0.0, 30.0], (FRAMES, 1)))
        self.assertAlmostEqual(filler._wanted_heading(track[0], track[0], 0, FRAMES, track[0], 0.0), np.pi / 2)
        filler.fill(50, FRAMES)
        facing = fm.heading(filler.root[49:])
        self.assertGreater(facing[-1], np.radians(60))                      # turns there although nobody in the examples turns
        self.assertLess(np.abs(np.diff(facing)).max(), np.radians(6))

    def test_a_jump_in_the_last_frame_belongs_to_the_gap_before_it(self):
        blind, place = np.zeros(100, bool), np.zeros((100, 2))
        blind[70:90], place[99] = True, (2, 0)
        self.assertEqual(fm.gaps(blind, place), [(70, 100)])


if __name__ == "__main__":
    unittest.main()
