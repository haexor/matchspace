"""Veo tracks for the mode with Veo (tools/veo_tracks.py)."""
import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import veo_tracks


def export(numbers):
    """One own outfield track (id 7) with one record per second carrying the given shirt numbers."""
    tracking = {str(float(t)): [[7, 1, 0.4, 0.5, n]] for t, n in enumerate(numbers)}
    return {"periods": [{"timeframe": [0.0, 100.0], "own_side": "left"}], "match": {}, "tracking": tracking}


class JerseyTest(unittest.TestCase):
    def test_a_track_that_starts_without_a_number_gets_the_one_it_carries_most(self):
        tracks = veo_tracks.build_tracks(export([-1, 5, 5, 5, 8]), np.eye(3))
        self.assertEqual((tracks[7]["jersey"], tracks[7]["team"]), (5, "own"))

    def test_a_track_that_never_has_a_number_has_none(self):
        self.assertEqual(veo_tracks.build_tracks(export([-1, -1]), np.eye(3))[7]["jersey"], -1)


if __name__ == "__main__":
    unittest.main()
