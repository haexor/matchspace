import ast
import json
import os
import stat
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import atomic_write as aw


TOOLS = Path(__file__).parent.parent / "tools"
# Tools whose results are read back by later runs (cache, meta, detections, tracks, indexes); their writes must go through atomic_write.
ATOMIC = ("appearance avatar_bake convert_veo detector_bench game_analysis jersey_eval jersey_reader kit_player kit_sheet line_check looks_clean looks_eval "
          "looks_from_photo own_match photo_ai photo_candidates player_rating pose_selfcontact scene_finder scene_keypoints scene_quality scene_reference "
          "synth_poses team_text track_limits veo_align veo_backdrop veo_colors veo_detect veo_feet veo_ground veo_keypoints veo_looks").split()
DIRECT_WRITES = {"write_text", "write_bytes", "savez", "savez_compressed", "save", "tofile", "dump"}


def direct_writes(tools_dir, names=ATOMIC):
    """(file, line, call) of every call in the named tools that writes straight onto a path (inside an atomic_write call it is fine)."""
    found = []
    for name in names:
        tree = ast.parse((Path(tools_dir) / f"{name}.py").read_text())
        inside = {id(n) for call in ast.walk(tree) if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
                  and isinstance(call.func.value, ast.Name) and call.func.value.id == "atomic_write" for n in ast.walk(call)}
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or id(node) in inside:
                continue
            if isinstance(node.func, ast.Attribute) and node.func.attr in DIRECT_WRITES:
                found.append((name, node.lineno, node.func.attr))
            if isinstance(node.func, ast.Name) and node.func.id == "open" and any(
                    isinstance(a, ast.Constant) and isinstance(a.value, str) and "w" in a.value for a in node.args[1:2]):
                found.append((name, node.lineno, "open(..., 'w')"))
    return found


class Boom(Exception):
    pass


def failing_writer(f):
    f.write(b"half" if "b" in f.mode else "half")
    raise Boom


class AtomicWriteTest(unittest.TestCase):
    def setUp(self):
        self.dir = TemporaryDirectory()
        self.root = Path(self.dir.name)

    def tearDown(self):
        self.dir.cleanup()

    def test_old_file_stays_intact_when_the_writer_raises_midway(self):
        target = self.root / "meta.json"
        target.write_text("old")
        for mode in ("wb", "w"):
            with self.assertRaises(Boom):
                aw.atomic_write(target, failing_writer, mode=mode)
            self.assertEqual(target.read_text(), "old")

    def test_no_temp_file_is_left_behind_after_success_or_failure(self):
        target = self.root / "cache.npz"
        with self.assertRaises(Boom):
            aw.atomic_write(target, failing_writer)
        self.assertEqual(list(self.root.iterdir()), [])
        aw.write_bytes(target, b"data")
        self.assertEqual([p.name for p in self.root.iterdir()], ["cache.npz"])

    def test_a_failed_first_write_creates_no_target(self):
        with self.assertRaises(Boom):
            aw.atomic_write(self.root / "new.json", failing_writer, mode="w")
        self.assertFalse((self.root / "new.json").exists())

    def test_replaces_an_existing_file(self):
        target = self.root / "a.txt"
        target.write_text("old text that is longer")
        aw.write_text(target, "new é")
        self.assertEqual(target.read_text(encoding="utf-8"), "new é")

    def test_json_matches_json_dumps(self):
        target = self.root / "a.json"
        aw.write_json(target, {"a": "ä", "b": [1, 2]}, trailing_newline=True, indent=2, ensure_ascii=False)
        self.assertEqual(target.read_text(encoding="utf-8"), json.dumps({"a": "ä", "b": [1, 2]}, indent=2, ensure_ascii=False) + "\n")

    def test_npz_and_npy_round_trip_and_npz_gets_its_suffix_like_numpy(self):
        aw.save_npz(self.root / "cache.det.keypoints", pos=np.arange(4.0), fps=25.0)
        with np.load(self.root / "cache.det.keypoints.npz") as c:
            self.assertEqual(c["pos"].tolist(), [0.0, 1.0, 2.0, 3.0])
        aw.save_npy(self.root / "x.npy", np.eye(2))
        self.assertEqual(np.load(self.root / "x.npy").tolist(), [[1.0, 0.0], [0.0, 1.0]])
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["cache.det.keypoints.npz", "x.npy"])

    def test_uncompressed_npz(self):
        aw.save_npz(self.root / "u.npz", compressed=False, a=np.zeros(3))
        with np.load(self.root / "u.npz") as c:
            self.assertEqual(c["a"].shape, (3,))


class AtomicWriteSafetyTest(unittest.TestCase):
    def setUp(self):
        self.dir = TemporaryDirectory()
        self.root = Path(self.dir.name)

    def tearDown(self):
        self.dir.cleanup()

    def test_an_existing_file_keeps_its_permissions(self):
        target = self.root / "meta.json"
        target.write_text("old")
        for mode in (0o600, 0o644):
            target.chmod(mode)
            aw.write_text(target, "new")
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), mode)

    def test_a_long_name_does_not_make_the_temp_name_too_long(self):
        target = self.root / (("x" * 240) + ".json")
        aw.write_json(target, {"a": 1})
        self.assertEqual(json.loads(target.read_text()), {"a": 1})

    def test_a_symbolic_link_is_followed_and_stays_a_link(self):
        real = self.root / "real.json"
        real.write_text("old")
        link = self.root / "link.json"
        link.symlink_to(real)
        aw.write_text(link, "new")
        self.assertTrue(link.is_symlink())
        self.assertEqual(real.read_text(), "new")

    def test_a_link_planted_under_the_old_temp_name_is_not_followed(self):
        victim = self.root / "victim.txt"
        victim.write_text("keep")
        (self.root / f".out.bin.{os.getpid()}.tmp").symlink_to(victim)      # the name the first version used
        aw.write_bytes(self.root / "out.bin", b"data")
        self.assertEqual(victim.read_text(), "keep")
        self.assertEqual((self.root / "out.bin").read_bytes(), b"data")


class NoDirectWritesTest(unittest.TestCase):
    def test_tools_whose_output_is_read_back_write_atomically(self):
        self.assertEqual(direct_writes(TOOLS), [])


if __name__ == "__main__":
    unittest.main()
