import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import ball_events
import ball_motion as bm
import ball_physics as bp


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

    def test_two_flights_that_meet_at_a_contact_are_two_pieces(self):
        from unittest import mock
        pts = self.flight(n=60, kick_at=30)
        rays = self.rays(pts)
        contact = ball_events.Contact(30, 1.0, (0.0, 0.0), 5.0, 5.0, 10.0, "touch", 2, 1.0)
        with mock.patch.object(bm, "observations", return_value=rays):
            m = bm.build(None, np.zeros((60, 2)), [contact], self.FPS)
        self.assertTrue((m.kind[25:35] == bm.FLIGHT).all())
        self.assertNotEqual(m.piece[25], m.piece[35])

    def test_a_shot_into_the_net_is_one_piece_whatever_lay_there_before(self):
        from unittest import mock
        rays = self.rays(self.flight(n=60, kick_at=30))
        contact = ball_events.Contact(30, 1.0, (0.0, 0.0), 5.0, 5.0, 10.0, "touch", 2, 1.0)
        with mock.patch.object(bm, "observations", return_value=rays), \
                mock.patch.object(bm.ball_goal, "place", return_value=[(20, 40, 50, 0.1)]):
            m = bm.build({"pitch": {"length": 105.0}}, np.zeros((60, 2)), [contact], self.FPS)
        self.assertEqual(len(set(m.piece[21:51])), 1)
        self.assertNotIn(m.piece[21], (m.piece[15], m.piece[55]))

    def test_reach_stops_at_the_limit(self):
        o, d, r = self.rays(self.flight())
        kind, fit = bp.choose(o[14:], d[14:], np.arange(14, len(r)) / self.FPS, r[14:])
        self.assertEqual(bm.reach(fit, o, d, np.ones(len(r), bool), 14, 8, self.FPS), 9)



if __name__ == "__main__":
    unittest.main()
