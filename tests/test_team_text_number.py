"""Number print per team from rectified backs (tools/number_print.py, tools/team_text.py --number; 019 T034)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import number_print as npr  # noqa: E402
import team_text  # noqa: E402

FABRIC, PRINT = (60, 150, 40), (240, 240, 240)       # BGR: green shirt, white print
H, W = 240, 320


def row_of(t):
    return int(round((t - npr.T_RANGE[0]) / (npr.T_RANGE[1] - npr.T_RANGE[0]) * H))


def col_of(s):
    return int(round((s - npr.S_RANGE[0]) / (npr.S_RANGE[1] - npr.S_RANGE[0]) * W))


def backs(n=12, top=0.25, bottom=0.65, seed=0, printed=True):
    """Aligned backs: the print spans rows top..bottom (torso lengths) and |s| < 0.3, each back with other strokes (other digits)."""
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        b = np.empty((H, W, 3), np.uint8)
        b[:] = FABRIC
        b = np.clip(b + rng.normal(0, 3, b.shape), 0, 255).astype(np.uint8)
        if printed:
            r0, r1, c0, c1 = row_of(top), row_of(bottom), col_of(-0.3), col_of(0.3)
            b[r0:r1, c0:c0 + 8] = PRINT                       # strokes of a digit: left and right bar, a middle bar at a random height
            b[r0:r1, c1 - 8:c1] = PRINT
            m = int(rng.integers(r0, r1 - 6))
            b[m:m + 6, c0:c1] = PRINT
            b[r0:r0 + 6, c0:c1] = PRINT
        out.append(b)
    return out


class Measure(unittest.TestCase):
    def test_centre_height_and_colour(self):
        got = npr.measure(backs())
        self.assertAlmostEqual(got["centre"], npr.to_box(0.45), delta=0.02)
        self.assertAlmostEqual(got["height"], 0.94 * 0.4 / (npr.BACK_T[1] - npr.BACK_T[0]), delta=0.03)
        self.assertEqual(got["colour"], "#f0f0f0")
        self.assertEqual((got["frames"], got["source"]), (12, "video"))

    def test_lettering_above_is_not_the_number(self):
        bs = backs()
        for b in bs:
            b[row_of(0.07):row_of(0.12), col_of(-0.4):col_of(0.4):3] = PRINT    # thin lettering below the collar
        got = npr.measure(bs)
        self.assertAlmostEqual(got["centre"], npr.to_box(0.45), delta=0.02)

    def test_plain_backs_give_nothing(self):
        self.assertIsNone(npr.measure(backs(printed=False)))

    def test_too_few_backs(self):
        self.assertIsNone(npr.measure(backs(n=npr.MIN_BACKS - 1)))

    def test_box_units(self):
        self.assertAlmostEqual(npr.to_box(npr.BACK_T[0]), 0.02)
        self.assertAlmostEqual(npr.to_box(npr.BACK_T[1]), 0.96)


class WriteNumber(unittest.TestCase):
    def test_writes_team_value_and_origins_of_outfield_players(self):
        meta = {"entities": [{"id": "own-6", "kind": "player", "team": "own"},
                             {"id": "opponent-1002", "kind": "player", "team": "own", "role": "goalkeeper", "kit": {"shirt": "#000000"}},
                             {"id": "opponent-7", "kind": "player", "team": "opponent"}],
                "looks": {"kit": {"teams": {"own": {"sheet": "kit/own.png"}}}}}
        value = {"colour": "#f0f0f0", "centre": 0.45, "height": 0.33, "frames": 12, "source": "video"}
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "meta.json").write_text(json.dumps(meta))
            self.assertEqual(team_text.write_number(d, "own", value), 1)
            m = json.loads((Path(d) / "meta.json").read_text())
        self.assertEqual(m["looks"]["kit"]["teams"]["own"], {"sheet": "kit/own.png", "number": value})
        players = m["looks"]["origin"]["players"]
        self.assertEqual(players["own-6"]["numberPrint"]["origin"], "measured")
        self.assertNotIn("opponent-1002", players)
        self.assertNotIn("opponent-7", players)


if __name__ == "__main__":
    unittest.main()
