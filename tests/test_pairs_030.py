"""The scripts of feature 030 still turn their shot lists into what tools/blind_pairs.py reads (feature 031, task T008)."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import blind_pairs as bp  # noqa: E402


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "specs" / "030-three-r187-upgrade" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Pairs030(unittest.TestCase):
    def test_every_round_is_a_valid_shot_list_with_the_old_controls(self):
        render_pairs = load("render_pairs")
        counts = {}
        for round_no in (1, 2, 3):
            shots = render_pairs.shots_for(round_no)
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "shots.json"
                path.write_text(__import__("json").dumps({"shots": shots}))
                self.assertEqual(len(bp.read_shots(path)), len(shots))
            counts[round_no] = (len(shots), sum(1 for s in shots if s.get("control")))
        self.assertEqual(counts, {1: (15, 2), 2: (8, 2), 3: (6, 2)})        # round 1: 13 images + 2 clips, 2 controls; as in feature 030

    def test_the_frame_time_script_loads(self):
        self.assertTrue(callable(load("frame_time").main))


if __name__ == "__main__":
    unittest.main()
