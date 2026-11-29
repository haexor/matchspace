import json
import tempfile
import unittest
from pathlib import Path

from tests import helpers  # noqa: F401  (makes tools/ importable)
import convert_metrica

README = Path(__file__).resolve().parent.parent / "README.md"


def team_csv(path, ball):
    """Two frames, one player (number 7), optionally with the ball column."""
    names = ["Period", "Frame", "Time [s]", "Player7", "", *(["Ball", ""] if ball else [])]
    rows = [["Home"] + [""] * (len(names) - 1), ["", "", "", "7", "", *(["", ""] if ball else [])], names]
    for frame, time in ((1, 0.04), (2, 0.08)):
        rows.append([1, frame, time, 0.5, 0.5, *([0.5, 0.5] if ball else [])])
    Path(path).write_text("\n".join(",".join(map(str, r)) for r in rows) + "\n")


class ConvertMetricaTest(unittest.TestCase):
    def test_meta_declares_the_documented_format_version(self):
        with tempfile.TemporaryDirectory() as d:
            team_csv(Path(d) / "home.csv", ball=True)
            team_csv(Path(d) / "away.csv", ball=True)
            convert_metrica.main(Path(d) / "home.csv", Path(d) / "away.csv", Path(d) / "out")
            meta = json.loads((Path(d) / "out" / "meta.json").read_text())
        self.assertEqual(meta["format"], "matchspace-track")
        self.assertEqual(meta["version"], 1)
        self.assertIn("## Data format `matchspace-track` (version 1)", README.read_text())


if __name__ == "__main__":
    unittest.main()
