import tempfile
import unittest
from pathlib import Path

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import ball_motion as bm
import ball_physics as bp
import own_scene


class SampleTest(unittest.TestCase):
    def test_interpolates_between_valid_neighbours(self):
        v = np.array([[0.0, 0.0], [10.0, 0.0], [20.0, 0.0]])
        out = bm.sample(v, 3, 0.5)
        np.testing.assert_allclose(out[:, 0], [0.0, 5.0, 10.0])

    def test_nan_is_not_smeared(self):
        v = np.array([[0.0, 0.0], [np.nan, np.nan], [20.0, 0.0], [30.0, 0.0]])
        out = bm.sample(v, 4, 1.0)
        self.assertTrue(np.isnan(out[1]).all())
        self.assertEqual(out[2, 0], 20.0)

    def test_takes_valid_neighbour_at_a_gap_edge(self):
        v = np.array([[0.0], [10.0], [np.nan]])
        self.assertEqual(bm.sample(v, 2, 1.2)[1, 0], 10.0)
        self.assertTrue(np.isnan(bm.sample(v, 2, 1.5)[1, 0]))

    def test_one_dimension(self):
        out = bm.sample(np.array([0.0, 4.0, 8.0]), 5, 0.5)
        np.testing.assert_allclose(out, [0, 2, 4, 6, 8])


class OutputTrackTest(unittest.TestCase):
    def write(self, xyz, kind, inferred, contacts):
        d = tempfile.mkdtemp()
        path = Path(d) / "x.ball3d.npz"
        np.savez(path, xyz=xyz, kind=kind, inferred=inferred, z_sigma=np.zeros(len(kind)), fps=30.0,
                 contacts=np.array(contacts, float).reshape(-1, 5))
        return path

    def test_height_is_measured_at_the_ball_bottom(self):
        xyz = np.tile([1.0, 2.0, bp.RADIUS + 1.0], (10, 1))
        path = self.write(xyz, np.full(10, bm.FLIGHT), np.zeros(10, bool), [])
        t = bm.output_track(path, 8, 1.2)
        np.testing.assert_allclose(t.z, 1.0)
        self.assertTrue(t.flight.all())

    def test_ground_ball_has_height_zero(self):
        xyz = np.tile([1.0, 2.0, bp.RADIUS], (10, 1))
        t = bm.output_track(self.write(xyz, np.full(10, bm.GROUND), np.zeros(10, bool), []), 8, 1.2)
        np.testing.assert_allclose(t.z, 0.0)

    def test_contacts_are_mapped_to_output_frames(self):
        xyz = np.tile([1.0, 2.0, bp.RADIUS], (60, 1))
        path = self.write(xyz, np.ones(60, np.uint8), np.zeros(60, bool), [[30, 0, 5, 5, 1.0]])
        t = bm.output_track(path, 50, 30 / 25)
        self.assertEqual(list(t.contacts), [25])

    def test_unknown_stretch_has_no_position(self):
        xyz = np.full((10, 3), np.nan)
        t = bm.output_track(self.write(xyz, np.zeros(10, np.uint8), np.zeros(10, bool), []), 8, 1.2)
        self.assertTrue(np.isnan(t.xy).all())
        self.assertTrue((t.z == 0).all())


def piece(kind, rms, frames, at):
    fit = bp.Fit(kind, np.array(at, float), np.zeros(3), np.zeros(3), 0.0, rms, 0.0)
    seg = bp.Segment(int(frames[0]), int(frames[-1]) + 1, kind, fit, rms, 0.0)
    return {"seg": seg, "frames": np.asarray(frames)}


class ContinuityTest(unittest.TestCase):
    def test_matching_pieces_stay(self):
        pieces = [piece("ground", 0.05, range(0, 10), [1, 1, 0.1]), piece("flight", 0.02, range(11, 30), [1.2, 1, 0.1])]
        self.assertEqual(bm.drop_discontinuous(pieces, 30.0), 0)
        self.assertEqual(len(pieces), 2)

    def test_ground_yields_to_flight_at_a_jump(self):
        pieces = [piece("ground", 0.05, range(0, 10), [-38, -22, 0.1]), piece("flight", 0.02, range(11, 30), [-24, -26, 2.4])]
        self.assertEqual(bm.drop_discontinuous(pieces, 30.0), 1)
        self.assertEqual(pieces[0]["seg"].kind, "flight")

    def test_same_kind_larger_residual_goes(self):
        pieces = [piece("ground", 0.30, range(0, 10), [0, 0, 0.1]), piece("ground", 0.05, range(11, 30), [20, 0, 0.1])]
        bm.drop_discontinuous(pieces, 30.0)
        self.assertEqual([p["seg"].rms for p in pieces], [0.05])

    def test_distant_pieces_are_not_compared(self):
        pieces = [piece("ground", 0.05, range(0, 10), [0, 0, 0.1]), piece("ground", 0.05, range(100, 130), [50, 0, 0.1])]
        self.assertEqual(bm.drop_discontinuous(pieces, 30.0), 0)


class AttachActiveTest(unittest.TestCase):
    def test_only_active_frames_are_pulled(self):
        T = 40
        feet = np.zeros((T, 1, 2))
        ball = np.tile([0.5, 0.0], (T, 1))
        active = np.zeros(T, bool)
        active[18:23] = True
        out = own_scene.attach_ball(ball, feet, 25, active)
        self.assertLess(np.linalg.norm(out[20]), 0.5)
        np.testing.assert_allclose(out[5], ball[5])
        np.testing.assert_allclose(out[35], ball[35])

    def test_none_means_everywhere(self):
        T = 40
        feet = np.zeros((T, 1, 2))
        ball = np.tile([0.5, 0.0], (T, 1))
        np.testing.assert_allclose(own_scene.attach_ball(ball, feet, 25, None), own_scene.attach_ball(ball, feet, 25))


class AttachLimitTest(unittest.TestCase):
    EYE = np.array([0.0, -30.0])

    def scene(self, ball, toe):
        T = 12
        feet = np.full((T, 1, 2), np.nan)
        feet[:] = toe
        return np.tile(ball, (T, 1)), feet

    def test_lateral_pull_is_small(self):
        ball, feet = self.scene([0.0, 0.0], [0.6, 0.0])         # foot 0.6 m across the viewing direction (y)
        out = own_scene.attach_ball(ball, feet, 25, None, eye=self.EYE)
        self.assertLessEqual(abs(out[6, 0] - ball[6, 0]), own_scene.MAX_LATERAL + 1e-6)

    def test_radial_pull_may_be_larger(self):
        ball, feet = self.scene([0.0, 0.0], [0.0, 0.5])         # foot 0.5 m further back in the viewing direction
        free = own_scene.attach_ball(ball, feet, 25, None)
        out = own_scene.attach_ball(ball, feet, 25, None, eye=self.EYE)
        self.assertGreater(out[6, 1], 0.1)
        self.assertLessEqual(out[6, 1], free[6, 1] + 1e-6)

    def test_without_eye_nothing_changes(self):
        ball, feet = self.scene([0.0, 0.0], [0.6, 0.0])
        a = own_scene.attach_ball(ball, feet, 25, None)
        self.assertGreater(abs(a[6, 0]), own_scene.MAX_LATERAL)


class FillRawTest(unittest.TestCase):
    FPS = 30.0

    def arrays(self, n, found_at):
        origin = np.tile([0.0, -30.0, 8.0], (n, 1))
        direction = np.tile([0.0, 1.0, 0.0], (n, 1))
        rng = np.zeros(n)
        found = np.zeros(n, bool)
        for f, y in found_at.items():                # detection on the ground at (0, y): point = origin + direction * range
            rng[f] = y + 30.0
            found[f] = True
        return origin, direction, rng, found

    def run_fill(self, kind0, found_at, n=30, after=None):
        """kind0: fitted frames at the origin; after: fitted flight frames at the given place."""
        origin, direction, rng, found = self.arrays(n, found_at)
        xyz, kind = np.full((n, 3), np.nan), np.zeros(n, np.uint8)
        inferred, zs = np.zeros(n, bool), np.zeros(n)
        for f, k in kind0.items():
            kind[f], xyz[f] = k, [0.0, 0.0, 0.11]
        for f, place in (after or {}).items():
            kind[f], xyz[f] = bm.FLIGHT, place
        got = bm.fill_raw(xyz, kind, inferred, zs, origin, direction, rng, found, self.FPS)
        return got, xyz, kind

    def test_detection_near_the_last_known_place_is_taken(self):
        got, xyz, kind = self.run_fill({5: bm.GROUND}, {8: 0.3, 10: 0.5})
        self.assertEqual(got, 2)
        self.assertEqual(kind[8], bm.GROUND)

    def test_jump_is_not_taken_and_does_not_move_the_anchor(self):
        got, _, kind = self.run_fill({5: bm.GROUND}, {8: 9.0, 9: 0.2})   # 9 m in 0.1 s: no; afterwards close to the anchor again
        self.assertEqual(kind[8], 0)
        self.assertEqual(kind[9], bm.GROUND)

    def test_a_run_that_jumps_into_the_following_piece_is_not_taken(self):
        # the ray of a ball in the air hits the ground far behind: the points fit the place before them, not the flight after them
        got, xyz, kind = self.run_fill({5: bm.GROUND}, {7: 0.3, 9: 0.6, 11: 0.9}, after={12: [0.0, 10.0, 1.5]})
        self.assertEqual(got, 0)
        self.assertEqual([int(kind[f]) for f in (7, 9, 11)], [0, 0, 0])
        self.assertTrue(np.isnan(xyz[[7, 9, 11]]).all())

    def test_a_run_that_leads_into_the_following_piece_is_kept(self):
        got, _, kind = self.run_fill({5: bm.GROUND}, {7: 0.3, 9: 0.6, 11: 0.9}, after={12: [0.0, 1.0, 0.11]})
        self.assertEqual(got, 3)
        self.assertEqual([int(kind[f]) for f in (7, 9, 11)], [bm.GROUND] * 3)

    def test_nothing_without_an_anchor(self):
        got, _, _ = self.run_fill({}, {8: 0.3})
        self.assertEqual(got, 0)

    def test_too_old_anchor_is_not_used(self):
        got, _, _ = self.run_fill({0: bm.GROUND}, {25: 0.3})        # 0.83 s
        self.assertEqual(got, 0)


class BridgeTest(unittest.TestCase):
    FPS = 25.0

    def track(self, n, known):
        xy = np.full((n, 2), np.nan)
        z = np.zeros(n)
        for f, p in known.items():
            xy[f] = p
        return xy, z

    def test_plausible_gap_is_a_straight_roll(self):
        xy, z = self.track(30, {4: (0.0, 0.0), 22: (7.2, 0.0)})     # 18 frames = 0.72 s: 10 m/s
        out, oz = bm.bridge(xy, z, self.FPS)
        self.assertFalse(np.isnan(out[10:22, 0]).any())
        self.assertTrue((np.diff(out[4:23, 0]) > 0).all())
        self.assertGreater(oz[13], 0.0)                                # fast and short: flight with an arc

    def test_slow_gap_stays_on_the_ground(self):
        xy, z = self.track(40, {4: (0.0, 0.0), 19: (2.4, 0.0)})        # 0.6 s: 4 m/s
        out, oz = bm.bridge(xy, z, self.FPS)
        self.assertTrue((oz[5:19] == 0).all())
        self.assertFalse(np.isnan(out[5:19, 0]).any())

    def test_gap_over_a_second_is_not_invented(self):
        xy, z = self.track(80, {4: (0.0, 0.0), 54: (10.0, 0.0)})      # 2 s, 5 m/s: credibly fast, but unseen for too long
        out, _ = bm.bridge(xy, z, self.FPS)
        self.assertTrue(np.isnan(out[10:50, 0]).all())

    def test_impossible_speed_leaves_the_gap_empty(self):
        xy, z = self.track(30, {4: (0.0, 0.0), 14: (20.0, 0.0)})    # 20 m in 0.4 s: 50 m/s
        out, _ = bm.bridge(xy, z, self.FPS)
        self.assertTrue(np.isnan(out[5:14, 0]).all())
        np.testing.assert_allclose(out[4], [0.0, 0.0])
        np.testing.assert_allclose(out[14], [20.0, 0.0])

    def test_long_gap_is_not_bridged(self):
        xy, z = self.track(200, {4: (0.0, 0.0), 180: (5.0, 0.0)})   # 7 s
        out, _ = bm.bridge(xy, z, self.FPS)
        self.assertTrue(np.isnan(out[10:170, 0]).all())

    def test_start_and_end_hold_only_briefly(self):
        xy, z = self.track(100, {30: (1.0, 2.0), 60: (1.0, 2.0)})
        out, _ = bm.bridge(xy, z, self.FPS)
        self.assertTrue(np.isnan(out[:5, 0]).all())
        np.testing.assert_allclose(out[10], [1.0, 2.0])               # held for 1 s before the first position
        self.assertTrue(np.isnan(out[95, 0]))
        np.testing.assert_allclose(out[70], [1.0, 2.0])

    def test_no_position_stays_empty(self):
        xy, z = self.track(10, {})
        out, _ = bm.bridge(xy, z, self.FPS)
        self.assertTrue(np.isnan(out).all())


class FlightContactsTest(unittest.TestCase):
    """A throw, seen from the edge: contacts in mid-flight are none, a kink in the path is one; the flight reaches back to the release."""
    FPS = 30.0
    CAM = np.array([0.0, -40.0, 8.0])

    def rays(self, pts):
        v = pts - self.CAM
        rng = np.linalg.norm(v, axis=1)
        return np.tile(self.CAM, (len(pts), 1)), v / rng[:, None], rng

    def flight(self, n=42, kick_at=None):
        t = np.arange(n) / self.FPS
        v = np.array([8.0, 1.0, 7.0])
        pts = np.array([0.0, 0.0, 1.0]) + t[:, None] * v - 0.5 * bp.G * (t ** 2)[:, None] * np.array([0.0, 0.0, 1.0])
        if kick_at is not None:           # a different direction after the contact (speed and direction change abruptly)
            u = t[kick_at:] - t[kick_at]
            v2 = np.array([-5.0, 3.0, 4.0])
            pts[kick_at:] = pts[kick_at] + u[:, None] * v2 - 0.5 * bp.G * (u ** 2)[:, None] * np.array([0.0, 0.0, 1.0])
        return pts

    def contact(self, frame, confidence=0.5):
        return type("C", (), {"frame": frame, "confidence": confidence})()

    def test_contact_inside_a_smooth_flight_is_dropped(self):
        o, d, r = self.rays(self.flight())
        kept = bm.prune_flight_contacts(o, d, r, np.ones(len(r), bool), [self.contact(20)], self.FPS)
        self.assertEqual(kept, [])

    def test_kick_in_flight_stays(self):
        o, d, r = self.rays(self.flight(kick_at=20))
        kept = bm.prune_flight_contacts(o, d, r, np.ones(len(r), bool), [self.contact(20)], self.FPS)
        self.assertEqual([c.frame for c in kept], [20])

    def test_flight_reaches_back_to_the_release(self):
        pts = self.flight()
        pts[:10] = pts[10]                # before that the ball is in the hand
        o, d, r = self.rays(pts)
        found = np.ones(len(r), bool)
        kind, fit = bp.choose(o[14:], d[14:], np.arange(14, len(r)) / self.FPS, r[14:])
        self.assertEqual(kind, "flight")
        self.assertEqual(bm.reach(fit, o, d, found, 14, -1, self.FPS), 10)

    def test_reach_stops_at_the_limit(self):
        o, d, r = self.rays(self.flight())
        kind, fit = bp.choose(o[14:], d[14:], np.arange(14, len(r)) / self.FPS, r[14:])
        self.assertEqual(bm.reach(fit, o, d, np.ones(len(r), bool), 14, 8, self.FPS), 9)


class _AirTruth(unittest.TestCase):
    """Helper for the flight tests: a shot from the ground with a known parabola (not a test of its own)."""
    FPS = 25.0
    V = np.array([8.0, 2.0, 9.0])       # m/s: launched from rest on the ground, flight duration 2*9/9.81 = 1.83 s

    def truth(self, t):
        c = ball_zero = bm.ball_physics.RADIUS
        pos = np.array([0.0, 0.0, c]) + self.V * t - 0.5 * bm.ball_physics.G * t * t * np.array([0.0, 0.0, 1.0])
        return pos

    def build(self, seen, n=100, roll_to=None):
        xy, z = np.full((n, 2), np.nan), np.zeros(n)
        for f in seen:
            p = self.truth(f / self.FPS)
            xy[f], z[f] = p[:2], max(p[2] - bm.ball_physics.RADIUS, 0.0)
        if roll_to is not None:
            for f, q in roll_to.items():
                xy[f], z[f] = q, 0.0
        return xy, z


class AirBridgeTest(_AirTruth):
    """A high shot: the start of the flight is visible, then not any more; the gap is filled from the projectile parabola if what was seen determines it."""

    def test_start_of_flight_seen_and_landing_seen_fills_the_arc(self):
        land = self.truth(1.83)[:2]
        xy, z = self.build(range(0, 13), roll_to={f: land + [0.4 * (f - 50) / 25, 0] for f in range(50, 60)})     # start 0–0.5 s, ball on the ground again from 2.0 s (landing 1.83 s)
        out, oz = bm.bridge(xy, z, self.FPS)
        self.assertFalse(np.isnan(out[13:50, 0]).any())
        self.assertGreater(oz[13:50].max(), 3.5)                         # the apex is at 4.1 m
        self.assertAlmostEqual(float(oz[34]), self.truth(34 / self.FPS)[2] - bm.ball_physics.RADIUS, delta=0.15)

    def test_long_unseen_roll_after_the_landing_stays_empty(self):
        land = self.truth(1.83)[:2]
        xy, z = self.build(range(0, 13), roll_to={f: land + [3.0, 0] for f in range(90, 100)})     # landing at 1.83 s, next position only at 3.6 s
        out, oz = bm.bridge(xy, z, self.FPS)
        self.assertFalse(np.isnan(out[14:44, 0]).any())          # the flight up to the landing is drawn
        self.assertGreater(oz[14:44].max(), 3.5)
        self.assertTrue(np.isnan(out[50:88, 0]).all())            # the rolling afterwards is not

    def test_both_sides_in_the_air_one_parabola(self):
        xy, z = self.build(list(range(0, 10)) + list(range(36, 44)))     # gap 0.4–1.4 s = 1 s
        out, oz = bm.bridge(xy, z, self.FPS)
        self.assertFalse(np.isnan(out[10:36, 0]).any())
        for f in (15, 25, 30):
            np.testing.assert_allclose(out[f], self.truth(f / self.FPS)[:2], atol=0.1)
            self.assertAlmostEqual(float(oz[f]), self.truth(f / self.FPS)[2] - bm.ball_physics.RADIUS, delta=0.1)

    def test_landing_far_from_the_calculated_place_leaves_the_gap_empty(self):
        xy, z = self.build(range(0, 13), roll_to={f: np.array([-30.0, 20.0]) for f in range(50, 60)})
        out, _ = bm.bridge(xy, z, self.FPS)
        self.assertTrue(np.isnan(out[14:49, 0]).all())

    def test_flight_seen_only_after_the_gap_comes_from_the_ground_where_it_was(self):
        xy, z = self.build(range(0, 0))
        xy[:6], z[:6] = np.array([0.0, 0.0]), 0.0                        # ball lies still on the ground until 0.2 s
        for f in range(30, 40):                                           # flight visible from 1.2 s
            p = self.truth(f / self.FPS - 0.2 - 0.0)                       # launch at 0.2 s
            if p[2] > bm.ball_physics.RADIUS + 0.3:
                xy[f], z[f] = p[:2] - self.truth(0.0)[:2], p[2] - bm.ball_physics.RADIUS
        out, oz = bm.bridge(xy, z, self.FPS)
        self.assertFalse(np.isnan(out[10:30, 0]).any())
        self.assertGreater(oz[10:30].max(), 0.5)

    def test_too_few_flight_frames_do_not_make_a_flight(self):
        xy, z = self.build(range(0, 3), roll_to={f: np.array([14.0, 3.0]) for f in range(50, 60)})
        out, _ = bm.bridge(xy, z, self.FPS)
        self.assertTrue(np.isnan(out[5:49, 0]).all())


class AirContactTest(_AirTruth):
    """A high ball is controlled with the head: the flight holds up to the player, afterwards the ball goes elsewhere than computed."""
    N = 100

    def players_at(self, *points):
        return np.tile(np.array(points, float)[None], (self.N, 1, 1))

    def mismatch(self, near=None):
        """Flight seen until 0.5 s; later a ground position 6 m from the computed landing (14.6 / 3.7), from 2.0 s."""
        land = self.truth(1.83)[:2]
        return self.build(range(0, 13), roll_to={f: (land + [-6.0, 0.0] if near is None else near) for f in range(50, 60)})

    def test_flight_is_drawn_to_the_player_who_heads_it_then_goes_straight_to_the_next_seen_place(self):
        xy, z = self.mismatch()
        head = self.truth(1.56)                                        # on the way down at 2.3 m height
        out, oz = bm.bridge(xy, z, self.FPS, self.players_at(head[:2], [40.0, 40.0]))
        contact = int(round(1.56 * self.FPS))
        self.assertFalse(np.isnan(out[13:50, 0]).any())
        for f in (20, 30, contact - 2):
            np.testing.assert_allclose(out[f], self.truth(f / self.FPS)[:2], atol=0.05)
        self.assertLess(np.linalg.norm(out[contact + 1] - head[:2]), 1.5)    # afterwards no longer on the parabola: straight to the next position
        self.assertGreater(np.linalg.norm(out[48] - self.truth(48 / self.FPS)[:2]), 3.0)

    def test_unknown_after_the_contact_when_the_next_place_is_too_far(self):
        xy, z = self.mismatch(near=np.array([-30.0, 20.0]))
        out, _ = bm.bridge(xy, z, self.FPS, self.players_at(self.truth(1.56)[:2]))
        contact = int(round(1.56 * self.FPS))
        self.assertFalse(np.isnan(out[13:contact, 0]).any())
        self.assertTrue(np.isnan(out[contact + 2:49, 0]).all())

    def test_ball_flying_over_the_player_is_no_contact(self):
        xy, z = self.mismatch()
        out, _ = bm.bridge(xy, z, self.FPS, self.players_at(self.truth(1.2)[:2]))     # there at 3.8 m height
        self.assertTrue(np.isnan(out[14:49, 0]).all())

    def test_the_kicker_at_the_start_is_not_a_contact(self):
        xy, z = self.mismatch()
        out, _ = bm.bridge(xy, z, self.FPS, self.players_at([0.0, 0.0]))
        self.assertTrue(np.isnan(out[14:49, 0]).all())

    def test_without_players_nothing_changes(self):
        xy, z = self.mismatch()
        out, _ = bm.bridge(xy, z, self.FPS)
        self.assertTrue(np.isnan(out[14:49, 0]).all())

    def test_flight_seen_before_and_after_with_a_header_in_between(self):
        # flight 1 seen until 0.5 s, header at 1.56 s, then flight in a different direction seen from 2.0 s (rises again until 2.6 s)
        xy, z = self.build(range(0, 13))
        head = self.truth(1.56)
        for f in range(50, 60):
            t = (f - 39) / self.FPS
            p = np.array([head[0] - 3.0 * t, head[1] + 1.0 * t, head[2] + 5.0 * t - 0.5 * bm.ball_physics.G * t * t])
            xy[f], z[f] = p[:2], p[2] - bm.ball_physics.RADIUS
        out, oz = bm.bridge(xy, z, self.FPS, self.players_at(head[:2]))
        self.assertFalse(np.isnan(out[13:50, 0]).any())
        np.testing.assert_allclose(out[30], self.truth(30 / self.FPS)[:2], atol=0.05)
        self.assertLess(np.linalg.norm(out[45] - (head[:2] + [-3.0, 1.0] * np.array([6 / self.FPS] * 2))), 1.0)


class RawRescueTest(_AirTruth):
    """After a computed flight the ball lies on the ground again and is visible, but the raw track did not know the landing place: the detections connect."""
    N = 100

    def scene(self, raw_frames, far=False):
        land = self.truth(1.83)[:2]
        xy, z = self.build(range(0, 13), roll_to={f: land + [6.0, 0.0] for f in range(90, 100)})     # start seen, ball on the ground again from 3.6 s
        raw = np.full((self.N, 2), np.nan)
        for f in raw_frames:
            raw[f] = land + [2.0 * (f / self.FPS - 1.83), 0.0] + ([30.0, 20.0] if far else 0)      # rolls slowly away from the landing
        return xy, z, raw

    def test_detections_after_the_landing_fill_the_hidden_roll(self):
        xy, z, raw = self.scene(range(56, 67))
        out, oz = bm.bridge(xy, z, self.FPS, None, raw)
        np.testing.assert_allclose(out[56:67], raw[56:67], atol=1e-6)
        self.assertFalse(np.isnan(out[47:67, 0]).any())            # landing to the first detection connected in a straight line
        self.assertEqual(float(oz[60]), 0.0)
        self.assertTrue(np.isnan(out[75:88, 0]).all())             # afterwards 1 s and more until the next position: stays unknown

    def test_without_detections_the_roll_stays_hidden(self):
        xy, z, raw = self.scene([])
        out, _ = bm.bridge(xy, z, self.FPS, None, raw)
        self.assertTrue(np.isnan(out[50:88, 0]).all())

    def test_two_detections_are_not_enough(self):
        xy, z, raw = self.scene([56, 58])
        out, _ = bm.bridge(xy, z, self.FPS, None, raw)
        self.assertTrue(np.isnan(out[50:88, 0]).all())

    def test_detections_far_from_the_landing_are_not_taken(self):
        xy, z, raw = self.scene(range(56, 67), far=True)
        out, _ = bm.bridge(xy, z, self.FPS, None, raw)
        self.assertTrue(np.isnan(out[50:88, 0]).all())

    def scene_short(self, raw_frames):
        """Like scene, but the next seen position already at 3.2 s (after the last detection at 2.64 s, 0.56 s remain)."""
        land = self.truth(1.83)[:2]
        xy, z = self.build(range(0, 13), roll_to={f: land + [6.0, 0.0] for f in range(80, 90)})
        raw = np.full((self.N, 2), np.nan)
        for f in raw_frames:
            raw[f] = land + [2.0 * (f / self.FPS - 1.83), 0.0]
        return xy, z, raw, land

    def test_after_the_last_detection_a_short_gap_is_joined_straight(self):
        xy, z, raw, _ = self.scene_short(range(56, 67))
        out, _ = bm.bridge(xy, z, self.FPS, np.full((self.N, 1, 2), 50.0), raw)       # no player nearby
        self.assertFalse(np.isnan(out[56:80, 0]).any())

    def test_a_player_at_the_last_detection_keeps_the_rest_unknown(self):
        xy, z, raw, _ = self.scene_short(range(56, 67))
        players = np.full((self.N, 1, 2), 50.0)
        players[60:80, 0] = raw[66] + [0.3, 0.0]                                       # stands at the ball when it was last seen
        out, _ = bm.bridge(xy, z, self.FPS, players, raw)
        self.assertFalse(np.isnan(out[56:67, 0]).any())
        self.assertTrue(np.isnan(out[68:79, 0]).all())

    def test_a_gap_in_the_players_track_uses_his_nearest_known_place(self):
        xy, z, raw, _ = self.scene_short(range(56, 67))
        players = np.full((self.N, 1, 2), 50.0)
        players[55:60, 0] = raw[66] + [0.3, 0.0]                                       # known only until 2.4 s, missing at the last ball (2.64 s)
        players[60:80, 0] = np.nan
        out, _ = bm.bridge(xy, z, self.FPS, players, raw)
        self.assertTrue(np.isnan(out[68:79, 0]).all())


if __name__ == "__main__":
    unittest.main()
