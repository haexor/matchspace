"""A goalkeeper belongs to the team that defends their goal (tools/keeper_role.py defending_teams; 019 US2)."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import keeper_role  # noqa: E402


def path(x, frames=10):
    return np.column_stack([np.full(frames, float(x)), np.zeros(frames)])


class DefendingTeams(unittest.TestCase):
    def test_last_outfield_player_decides(self):
        # the attacking team stands on average nearer the right goal, but its deepest defender is the own team's
        teams = {"own-1": "own", "own-2": "own", "opp-1": "opponent", "opp-2": "opponent"}
        xy = {"own-1": path(-20), "own-2": path(30), "opp-1": path(25), "opp-2": path(-5)}
        self.assertEqual(keeper_role.defending_teams(teams, xy, 105.0), {-1: "own", 1: "own"})
        xy["opp-2"] = path(-25)
        self.assertEqual(keeper_role.defending_teams(teams, xy, 105.0), {-1: "opponent", 1: "own"})

    def test_majority_over_frames_and_gaps(self):
        teams = {"a": "own", "b": "opponent"}
        a = path(-30, 10)
        b = path(-20, 10)
        b[:4, 0] = -40          # b is the deepest in 4 of 10 frames
        a[7:, :] = np.nan       # a unseen in the last 3: b nearest there
        self.assertEqual(keeper_role.defending_teams(teams, {"a": a, "b": b}, 105.0)[-1], "opponent")
        a[7:, :] = -30
        self.assertEqual(keeper_role.defending_teams(teams, {"a": a, "b": b}, 105.0)[-1], "own")

    def test_nobody_seen(self):
        nan = np.full((5, 2), np.nan)
        self.assertEqual(keeper_role.defending_teams({"a": "own"}, {"a": nan}, 105.0), {})
        self.assertEqual(keeper_role.defending_teams({}, {}, 105.0), {})


if __name__ == "__main__":
    unittest.main()
