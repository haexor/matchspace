import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
from figures import surroundings
from figures.surroundings import SCALE, Ground, metres

PAVING, GRASS, PERSON = (150, 150, 150), (30, 70, 35), (40, 30, 60)


def ground(people=()):
    """6 m of paving, then grass; people: stretches (from, to) in metres covered by streaks."""
    colour = np.zeros((metres(14), metres(48), 3), np.float32) + PAVING
    colour[metres(6):] = GRASS
    for start, end in people:
        colour[metres(1):metres(5), metres(start):metres(end)] = PERSON
    return Ground(colour, np.ones(colour.shape[:2], bool), -24)


class NearGroundTest(unittest.TestCase):
    def test_paving_and_grass_go_on_without_the_people(self):
        out = surroundings.near_ground(ground([(20, 22)]), 60, iter(()))
        self.assertEqual(out.shape, (metres(surroundings.DEPTH), metres(60), 3))
        np.testing.assert_allclose(out[metres(2), ::50], np.tile(PAVING, (len(out[0, ::50]), 1)), atol=2)
        np.testing.assert_allclose(out[metres(15), 500], GRASS, atol=2)

    def test_another_scene_shows_the_paving_when_people_stand_everywhere(self):
        crowded = ground([(x, x + 1) for x in range(0, 48, 2)])
        out = surroundings.near_ground(crowded, 20, iter([ground()]))
        self.assertLess(np.ptp(out[metres(3)].mean(1)), 5)

    def test_a_row_that_is_hardly_seen_does_not_spoil_the_choice(self):
        crowded = ground([(0, 10)])
        crowded.seen[metres(5.5)] = False
        part = surroundings.cleanest(crowded, 0, metres(6))
        np.testing.assert_allclose(part[metres(3)], np.tile(PAVING, (len(part[0]), 1)), atol=2)

    def test_other_scenes_are_not_asked_without_need(self):
        def fail():
            raise AssertionError("asked")
            yield
        surroundings.near_ground(ground(), 20, fail())


class GoalTest(unittest.TestCase):
    def test_the_wall_goes_on_where_the_goal_stood(self):
        wall = np.zeros((100, 600, 4), np.uint8) + np.uint8([40, 90, 60, 255])
        mask = np.zeros((100, 600), bool)
        mask[60:, 250:330] = True
        wall[mask] = (230, 230, 230, 255)
        out = surroundings.hide_goal(wall, mask)
        self.assertLess(out[70:, 255:325, 0].max(), 60)
        np.testing.assert_array_equal(surroundings.hide_goal(wall, mask & False), wall)


class ScaleTest(unittest.TestCase):
    def test_the_seams_of_repeated_paving_are_soft(self):
        ramp = np.tile(np.linspace(100, 120, 5 * SCALE)[None, :, None], (3, 1, 3)).astype(np.float32)
        out = surroundings.repeated(ramp, 700)
        self.assertEqual(out.shape, (3, 700, 3))
        self.assertLess(np.abs(np.diff(out[1, :, 0])).max(), 2)


if __name__ == "__main__":
    unittest.main()
