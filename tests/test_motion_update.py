import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import helpers  # noqa: F401  (makes tools/ importable)
import motion_update as mu


def write_scene(folder: Path, ids=("own-1", "own-2", "ball"), frames=10, tag="old"):
    folder.mkdir(parents=True, exist_ok=True)
    meta = {"frames": frames, "entities": [{"id": i} for i in ids], "poses": {"tag": tag}, "looks": {"own-1": "kept"}, "events": [1]}
    (folder / "meta.json").write_text(json.dumps(meta))
    (folder / "tracks.bin").write_bytes(tag.encode())
    (folder / "poses").mkdir(exist_ok=True)
    (folder / "poses" / "000.bin").write_bytes(tag.encode())
    (folder / "looks.png").write_bytes(b"png")


def builder(**kw):
    def build(out):
        write_scene(Path(out), **kw)
        (Path(out) / "motion").mkdir()
        (Path(out) / "motion" / "raw.npz").write_bytes(kw.get("tag", "new").encode())
    return build


class UpdateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.scene = Path(self.tmp.name) / "scene"
        write_scene(self.scene)

    def tearDown(self):
        self.tmp.cleanup()

    def test_new_motion_replaces_the_old_and_the_old_is_kept(self):
        mu.update(self.scene, builder(tag="new"), version="abc")
        self.assertEqual((self.scene / "tracks.bin").read_bytes(), b"new")
        self.assertEqual((self.scene / "poses" / "000.bin").read_bytes(), b"new")
        self.assertEqual((self.scene / "motion" / "raw.npz").read_bytes(), b"new")
        self.assertEqual((self.scene / "motion.previous" / "tracks.bin").read_bytes(), b"old")
        self.assertEqual((self.scene / "motion.previous" / "poses" / "000.bin").read_bytes(), b"old")
        self.assertEqual(json.loads((self.scene / "motion.previous" / "meta.json").read_text())["poses"], {"tag": "old"})
        note = json.loads((self.scene / "motion.previous" / "note.json").read_text())
        self.assertEqual(set(note), {"date", "version", "reason"})
        meta = json.loads((self.scene / "meta.json").read_text())
        self.assertEqual(meta["poses"], {"tag": "new"})
        self.assertEqual(meta["motion"], {"version": "abc", "previous": "motion.previous/"})

    def test_everything_else_stays(self):
        mu.update(self.scene, builder(tag="new"), version="abc")
        meta = json.loads((self.scene / "meta.json").read_text())
        self.assertEqual(meta["looks"], {"own-1": "kept"})
        self.assertEqual(meta["events"], [1])
        self.assertEqual((self.scene / "looks.png").read_bytes(), b"png")

    def test_the_first_previous_motion_is_kept_across_updates(self):
        mu.update(self.scene, builder(tag="new"), version="abc")
        mu.update(self.scene, builder(tag="newer"), version="def")
        self.assertEqual((self.scene / "tracks.bin").read_bytes(), b"newer")
        self.assertEqual((self.scene / "motion.previous" / "tracks.bin").read_bytes(), b"old")

    def test_other_entities_are_refused_and_nothing_changes(self):
        with self.assertRaises(mu.Mismatch) as err:
            mu.update(self.scene, builder(ids=("own-1", "own-3", "ball")), version="abc")
        self.assertIn("own-2", str(err.exception))
        self.assertEqual((self.scene / "tracks.bin").read_bytes(), b"old")
        self.assertFalse((self.scene / "motion.previous").exists())

    def test_other_length_or_order_is_refused(self):
        with self.assertRaises(mu.Mismatch):
            mu.update(self.scene, builder(frames=11), version="abc")
        with self.assertRaises(mu.Mismatch):
            mu.update(self.scene, builder(ids=("own-2", "own-1", "ball")), version="abc")

    def test_drop_previous_removes_folder_and_reference(self):
        mu.update(self.scene, builder(tag="new"), version="abc")
        self.assertTrue(mu.drop_previous(self.scene))
        self.assertFalse((self.scene / "motion.previous").exists())
        self.assertEqual(json.loads((self.scene / "meta.json").read_text())["motion"], {"version": "abc"})
        self.assertFalse(mu.drop_previous(self.scene))

    def test_no_temporary_folder_is_left(self):
        mu.update(self.scene, builder(tag="new"), version="abc")
        self.assertEqual(sorted(p.name for p in self.scene.parent.iterdir()), ["scene"])

    def test_an_interrupted_staging_is_recovered_before_the_next_update(self):
        staging = self.scene / ".motion.previous.tmp"
        staging.mkdir()
        (staging / "tracks.bin").write_bytes(b"old")          # moved before the interruption
        (self.scene / "tracks.bin").unlink()
        mu.update(self.scene, builder(tag="new"), version="abc")
        self.assertEqual((self.scene / "motion.previous" / "tracks.bin").read_bytes(), b"old")
        self.assertEqual((self.scene / "tracks.bin").read_bytes(), b"new")
        self.assertFalse(staging.exists())

    def test_a_failure_while_staging_restores_the_moved_originals(self):
        write_json = mu.atomic_write.write_json

        def failing(path, *args, **kwargs):
            if Path(path).name == "note.json":
                raise OSError("no space left")
            return write_json(path, *args, **kwargs)

        with mock.patch.object(mu.atomic_write, "write_json", failing):
            with self.assertRaises(OSError):
                mu.update(self.scene, builder(tag="new"), version="abc")
        self.assertEqual((self.scene / "tracks.bin").read_bytes(), b"old")
        self.assertEqual((self.scene / "poses" / "000.bin").read_bytes(), b"old")
        self.assertFalse((self.scene / "motion.previous").exists())
        self.assertFalse((self.scene / ".motion.previous.tmp").exists())

    def test_a_collision_between_staged_and_scene_entries_keeps_both_copies(self):
        staging = self.scene / ".motion.previous.tmp"
        staging.mkdir()
        (staging / "tracks.bin").write_bytes(b"staged")
        with self.assertRaises(mu.Staging):
            mu.update(self.scene, builder(tag="new"), version="abc")
        self.assertEqual((staging / "tracks.bin").read_bytes(), b"staged")
        self.assertEqual((self.scene / "tracks.bin").read_bytes(), b"old")
        self.assertFalse((self.scene / "motion.previous").exists())


class BodyCollisionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.scene = Path(self.tmp.name) / "scene"
        write_scene(self.scene)

    def tearDown(self):
        self.tmp.cleanup()

    def build_with_report(self, out):
        builder(tag="new")(out)
        meta = json.loads((Path(out) / "meta.json").read_text())
        meta["bodyCollision"] = {"after": {"overlapping": 0}}
        meta["spacing"] = {"insideBefore": 7}
        (Path(out) / "meta.json").write_text(json.dumps(meta))

    def test_the_build_report_is_taken_and_players_with_a_figure_are_corrected_with_it(self):
        meta = json.loads((self.scene / "meta.json").read_text())
        meta["entities"] = [{"id": "own-1", "kind": "player", "figure": "youth-14-male-slim"}, {"id": "own-2", "kind": "player"},
                            {"id": "ball", "kind": "ball"}]
        (self.scene / "meta.json").write_text(json.dumps(meta))
        with mock.patch.object(mu.body_collision, "correct_step") as step:
            mu.update(self.scene, self.build_with_report, version="abc")
        step.assert_called_once_with(self.scene, {"own-1"})
        self.assertEqual(json.loads((self.scene / "meta.json").read_text())["bodyCollision"], {"after": {"overlapping": 0}})

    def test_the_spacing_report_belongs_to_the_paths(self):
        mu.update(self.scene, self.build_with_report, version="abc")
        self.assertEqual(json.loads((self.scene / "meta.json").read_text())["spacing"], {"insideBefore": 7})
        mu.update(self.scene, builder(tag="new"), version="abd")
        self.assertNotIn("spacing", json.loads((self.scene / "meta.json").read_text()))

    def test_without_figures_the_build_correction_is_enough(self):
        with mock.patch.object(mu.body_collision, "correct_step") as step:
            mu.update(self.scene, self.build_with_report, version="abc")
        step.assert_not_called()


class ArgsTest(unittest.TestCase):
    ARGS = ["-", "cam.json", "-", "v.mp4", "1480", "d.json", "web/data/base", "web/data/out"]

    def test_output_folder_is_replaced(self):
        self.assertEqual(mu.pipeline_args(self.ARGS, "/tmp/x")[-1], "/tmp/x")

    def test_squad_is_passed_through(self):
        out = mu.pipeline_args(self.ARGS + ["--squad", "s.json"], "/tmp/x")
        self.assertEqual(out[-3:], ["/tmp/x", "--squad", "s.json"])

    def test_wrong_number_of_arguments(self):
        with self.assertRaises(ValueError):
            mu.pipeline_args(self.ARGS[:-1], "/tmp/x")

    def test_main_without_separator_shows_usage(self):
        self.assertEqual(mu.main(["scene"]), 2)


if __name__ == "__main__":
    unittest.main()
