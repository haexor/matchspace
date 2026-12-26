import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from tests import figures_scene as fs
import veo_camera
from figures import ball_flight as bf, ball_ground as bg, ball_path, ball_rays as br

FPS, FRAMES = 25.0, 100
TIMES = np.arange(FRAMES) / FPS
HALF_PITCH = (50, 30)
CLOCK = bg.Clock(FPS, FRAMES, FPS, FRAMES)


def finds(points: np.ndarray, frames: np.ndarray, score: float = 0.6) -> br.Finds:
    """What the detector finds of a ball at `points` (n, 3) in the video frames `frames`, in the lens that shows it."""
    camera, rows = fs.camera(), []
    for frame, point in zip(frames, points):
        for lens, name in enumerate(veo_camera.LENSES):
            pixel = np.asarray(veo_camera.project(camera, name, point[None])[0], float).ravel()
            if 0 <= pixel[0] < 2048 and 0 <= pixel[1] < 1024:
                rows.append((frame, lens, *pixel[:2], score))
                break
    return br.finds_of(camera, np.array(rows), FPS)


def sightings(moving: br.Finds, still: br.Finds | None = None, chosen: br.Finds | None = None) -> br.Sightings:
    nothing = moving.take(np.zeros(0, int))
    return br.Sightings(FPS, FRAMES, moving, nothing if still is None else still, nothing if chosen is None else chosen)


def ground_path(start, end) -> np.ndarray:
    return np.column_stack([fs.line(start, end), np.full(FRAMES, br.RADIUS)])


class RayTest(unittest.TestCase):
    def test_a_find_points_at_the_ball(self):
        points = np.array([[10.0, 0, 2], [-10, 5, br.RADIUS]])
        found = finds(points, np.array([0, 1]))
        self.assertLess(br.angle(points, found.origin, found.ray).max(), 1e-6)
        np.testing.assert_allclose(br.on_grass(found.origin, found.ray)[1], points[1], atol=1e-6)

    def test_marks_on_the_pitch_are_told_from_a_moving_ball(self):
        mark = finds(np.tile([5.0, 0, 0.1], (40, 1)), np.arange(40))
        ball = finds(ground_path((-20, 0), (20, 0))[:40], np.arange(40))
        both = br.Finds(*(np.concatenate([getattr(mark, name), getattr(ball, name)]) for name in mark.__dataclass_fields__))
        self.assertEqual(br.standing_still(both, FRAMES).tolist(), [True] * 40 + [False] * 40)

    def test_agreement_bridges_single_misses_and_ignores_single_hits(self):
        ball, elsewhere = ground_path((-10, 0), (10, 0)), ground_path((-10, 15), (10, 15))
        frames = np.r_[np.arange(0, 20), np.arange(23, 40), np.arange(60, 62)]
        chosen = finds(ball[frames], frames)
        agrees = br.agreement(sightings(chosen, chosen=chosen), ball, TIMES)
        self.assertEqual(np.flatnonzero(agrees).tolist(), list(range(40)))
        self.assertFalse(br.agreement(sightings(chosen, chosen=chosen), elsewhere, TIMES).any())
        self.assertEqual(br.explained(sightings(chosen, chosen=chosen), ball, TIMES), 1)

    def test_files_of_the_ball_search(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "clip.det.json"
            path.write_text(json.dumps({"fps": 25}))
            Path(f"{path}.ballcands.json").write_text(json.dumps([[[0, 100, 200, 0.5]], [], [[1, 300, 400, 0.7], [0, 5, 6, 0.1]]]))
            np.savez(f"{path}.ball.npz", pixel=np.array([[0, 100, 200], [np.nan] * 3, [1, 300, 400.0]]))
            found = br.load(path, fs.camera())
        self.assertEqual((found.frames, found.moving.frame.tolist(), found.chosen.frame.tolist()), (3, [0, 2, 2], [0, 2]))


class FlightTest(unittest.TestCase):
    PLACE, SPEED = np.array([-5.0, -5, 1.5]), np.array([12.0, 6, 9])

    def test_the_throw_slows_down_and_can_be_followed_backwards(self):
        times = np.linspace(0, 1.5, 20)
        path = bf.fly(self.PLACE, self.SPEED, times)
        without_air = self.PLACE + self.SPEED * times[:, None] - [0, 0, 0.5 * bf.GRAVITY] * (times ** 2)[:, None]
        self.assertLess(path[-1, 0], without_air[-1, 0])
        end_speed = (bf.fly(self.PLACE, self.SPEED, np.array([1.5001]))[0] - bf.fly(self.PLACE, self.SPEED, np.array([1.4999]))[0]) / 0.0002
        np.testing.assert_allclose(bf.fly(path[-1], end_speed, np.array([-1.5]))[0], self.PLACE, atol=0.05)

    def test_a_high_ball_is_found_again(self):
        """The scene leads the ball straight over the grass while it was thrown from one player to another."""
        first, place = 30, np.array([-5.0, -5, br.RADIUS])
        flight = bf.fly(place, self.SPEED, TIMES[first:] - TIMES[first])
        last = first + int(np.flatnonzero(flight[:, 2] > br.RADIUS)[-1])
        flight = flight[:last + 1 - first]
        truth = np.vstack([np.linspace([-9, -6, br.RADIUS], [-5.2, -5, br.RADIUS], first), flight,
                           np.linspace([flight[-1, 0], flight[-1, 1], br.RADIUS], [flight[-1, 0] + 6, flight[-1, 1] + 3, br.RADIUS], FRAMES - last - 1)])
        ball = truth.copy()
        ball[first:last + 1] = np.linspace(truth[first - 1], truth[last + 1], last - first + 1)
        seen = finds(truth, np.arange(FRAMES))
        ground = seen.take(np.flatnonzero((seen.frame < first) | (seen.frame > last)))
        places = np.stack([np.tile(flight[0, :2], (FRAMES, 1)), np.tile(flight[-1, :2], (FRAMES, 1))], axis=1)
        with mock.patch.multiple(bf, TRIES=400, STARTS=3), contextlib.redirect_stdout(io.StringIO()) as output:
            path = ball_path.follow(ball, sightings(seen, chosen=ground), places, FPS, HALF_PITCH)
        self.assertIn("high ball", output.getvalue())
        self.assertGreater(np.linalg.norm(ball - truth, axis=1).max(), 3)
        self.assertLess(np.linalg.norm(path - truth, axis=1)[first + 2:last - 1].max(), 0.5)
        np.testing.assert_allclose(path[:first - 10], truth[:first - 10])

    def test_a_ball_too_fast_or_too_high_is_no_throw(self):
        self.assertTrue(bf.possible(np.r_[self.PLACE, self.SPEED]))
        self.assertFalse(bf.possible(np.r_[self.PLACE, 5 * self.SPEED]))
        self.assertFalse(bf.possible(np.r_[0, 0, 40, self.SPEED]))

    def test_without_a_known_player_a_throw_changes_only_on_the_grass(self):
        known = bf.Known(FPS, np.zeros(FRAMES, bool), lambda time: np.zeros(3), lambda time: np.full((2, 2), np.nan))
        chain = bf.Chain([bf.Throw(np.zeros(6), 1.0, 20, 40)], finds(np.zeros((0, 3)), np.zeros(0, int)), known)
        self.assertGreater(chain._touch(np.array([0, 0, 1.5]), 1.0)[0], 100)
        self.assertEqual(chain._touch(np.array([0, 0, br.RADIUS]), 1.0), [0, 0, 0])

    def test_throws_that_share_the_finds_around_the_contact_can_be_solved(self):
        known = bf.Known(FPS, np.zeros(FRAMES, bool), lambda time: np.zeros(3), lambda time: np.full((1, 2), np.nan))
        parameters = np.r_[self.PLACE, self.SPEED]
        for overlap in range(5):
            throws = [bf.Throw(parameters, 1.0, 20, 40), bf.Throw(parameters, 2.0, 40 - overlap, 70)]
            chain = bf.Chain(throws, finds(np.zeros((0, 3)), np.zeros(0, int)), known)
            self.assertTrue(all(low < high for low, high in chain.windows))
        with mock.patch.object(bf, "STARTS", 1):
            chain.solve()

    def test_throws_close_in_time_belong_together(self):
        one, two, three = (bf.Throw(np.zeros(6), 0.0, a, b) for a, b in ((0, 20), (30, 50), (90, 99)))
        self.assertEqual([len(chain) for chain in bf.chains([one, two, three], FPS)], [2, 1])


class GroundTest(unittest.TestCase):
    def test_a_resting_ball_is_no_mark_on_the_pitch(self):
        place = np.array([5.0, -10, br.RADIUS])
        ball = np.vstack([np.linspace([1, -12, br.RADIUS], [8, -12, br.RADIUS], 50), np.linspace(place, [20, -10, br.RADIUS], 50)])
        still = finds(np.tile(place, (50, 1)), np.arange(50))
        agrees = np.arange(FRAMES) >= 52
        rests = bg.resting(sightings(still, still=still), ball, agrees, CLOCK, HALF_PITCH)
        self.assertEqual(rests, [(0, 49)])
        np.testing.assert_allclose(ball[:50], np.tile(place, (50, 1)), atol=1e-6)
        self.assertTrue(agrees[:50].all())

    def test_a_ball_that_comes_back_to_its_place_rests_twice(self):
        place, away = np.array([5.0, -10, br.RADIUS]), np.array([8.0, -10, br.RADIUS])
        frames = np.r_[10:35, 65:90]
        still = finds(np.tile(place, (50, 1)), frames)
        ball = np.tile(away, (FRAMES, 1))
        agrees = np.zeros(FRAMES, bool)
        self.assertEqual(sorted(bg.resting(sightings(still, still=still), ball, agrees, CLOCK, HALF_PITCH)), [(10, 34), (65, 89)])
        np.testing.assert_allclose(ball[40:60], np.tile(away, (20, 1)))
        self.assertEqual(np.flatnonzero(agrees).tolist(), frames.tolist())

    def test_a_mark_that_is_always_there_stays_a_mark(self):
        place = np.array([5.0, -10, br.RADIUS])
        still = finds(np.tile(place, (FRAMES, 1)), np.arange(FRAMES))
        self.assertEqual(bg.resting(sightings(still, still=still), np.tile(place, (FRAMES, 1)), np.zeros(FRAMES, bool), CLOCK, HALF_PITCH), [])

    def test_a_rolling_ball_is_linked_past_wrong_finds(self):
        truth = ground_path((-15, -5), (15, 0))
        frames = np.setdiff1d(np.arange(20, 60), [30, 31, 45])
        wrong = finds(np.tile([0.0, 20, br.RADIUS], (5, 1)) + np.arange(5)[:, None], np.arange(30, 35), score=0.9)
        right = finds(truth[frames], frames)
        both = br.Finds(*(np.concatenate([getattr(right, name), getattr(wrong, name)]) for name in right.__dataclass_fields__))
        scene, places = bg.rolling(sightings(both), truth, 20, 60, CLOCK, HALF_PITCH)
        self.assertEqual((scene[0], scene[-1]), (20, 60))
        self.assertLess(np.linalg.norm(places - truth[20:61, :2], axis=1).max(), 0.4)
        np.testing.assert_allclose(places[[0, -1]], truth[[20, 60], :2], atol=1e-6)

    def test_too_few_finds_give_no_rolling_ball(self):
        truth = ground_path((-15, -5), (15, 0))
        self.assertIsNone(bg.rolling(sightings(finds(truth[[30, 40]], np.array([30, 40]))), truth, 20, 60, CLOCK, HALF_PITCH))


class CloseTest(unittest.TestCase):
    def test_the_gap_after_a_throw_is_closed_and_a_small_step_spread(self):
        path = ground_path((0, 0), (9.9, 0))
        path[40:51, 2] = 2.0
        path[60:, 1] = 0.5
        agrees = np.ones(FRAMES, bool)
        agrees[51:60] = False
        ball_path.close(path, [(40, 50)], agrees)
        self.assertLess(np.abs(np.diff(path[50:62], axis=0)).max(), 0.5)
        np.testing.assert_allclose(path[70:, 1], 0.5)


if __name__ == "__main__":
    unittest.main()
