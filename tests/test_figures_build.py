import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import helpers  # noqa: F401  (makes tools/ importable)
from figures import build


def python(code: str) -> list[str]:
    return [sys.executable, "-c", code]


class RunnerTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = Path(folder.name) / "scene"
        quiet = contextlib.redirect_stdout(io.StringIO())
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)
        self.runner = build.Runner(self.out)
        self.file = self.out / "result"

    def failures(self):
        return json.loads((self.out / "failed.json").read_text())

    def test_a_finished_step_is_skipped(self):
        write = python(f"open({str(self.file)!r}, 'a').write('x')")
        self.assertTrue(self.runner.run("step", write, [self.file]))
        self.assertTrue(self.runner.run("step", write, [self.file]))
        self.assertEqual(self.file.read_text(), "x")

    def test_a_step_without_files_runs_once(self):
        count = python(f"open({str(self.file)!r}, 'a').write('x')")
        self.runner.run("step", count, [], gpu=True)
        self.runner.run("step", count, [], gpu=True)
        self.assertEqual(self.file.read_text(), "x")

    def test_a_failure_is_noted_with_the_end_of_the_log_and_cleared_by_success(self):
        self.assertFalse(self.runner.run("step", python("raise SystemExit('no such lens')"), [self.file]))
        self.assertIn("no such lens", self.failures()["step"])
        self.assertTrue(self.runner.failed_now)
        again = build.Runner(self.out)
        self.assertTrue(again.run("step", python(f"open({str(self.file)!r}, 'w')"), [self.file]))
        self.assertEqual((self.failures(), again.failed_now), ({}, False))

    def test_a_step_that_ends_well_without_its_file_failed(self):
        self.assertFalse(self.runner.run("step", python("pass"), [self.file]))
        self.assertIn("not written", self.failures()["step"])

    def test_a_program_that_cannot_be_started_is_a_failure(self):
        self.assertFalse(self.runner.run("step", ["/no/such/program"], [self.file]))
        self.assertIn("cannot be started", self.failures()["step"])


class EachPlayerTest(unittest.TestCase):
    """A step that works player by player, in a folder with the files of three players."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = Path(folder.name)
        config = mock.Mock(out=self.out, player_dir=lambda player: self.out / player)
        self.build = build.Build(config, "scene.json", None)
        self.build.players = lambda: ["a", "b", "c"]
        for player in "abc":
            (self.out / player).mkdir()
        for player in "ab":
            (self.out / player / "view.npz").touch()

    def step(self, code: str) -> tuple[bool, str]:
        program = f"import sys, pathlib; out = pathlib.Path({str(self.out)!r}); players = sys.argv[2].split(','); " + code
        with contextlib.redirect_stdout(io.StringIO()) as output:
            return self.build._each("bodies", lambda: python(program), "view.npz", "body.npz"), output.getvalue()

    def test_a_player_who_fails_is_noted_and_the_others_go_on(self):
        good, output = self.step("(out / 'a/body.npz').touch(); sys.exit('b: ' + ' '.join(players))")
        self.assertTrue(good)
        self.assertIn("FAILED", output)
        self.assertTrue(self.build.runner.failed_now)
        self.assertIn("b: a b", self.build.runner.failures["bodies"])      # c has no view and was not asked for
        self.assertEqual(self.build._have("body.npz"), ["a"])

    def test_finished_work_needs_no_model(self):
        for player in "ab":
            (self.out / player / "body.npz").touch()
        with mock.patch.dict("os.environ", {"FIGURES_SAM_PYTHON": "/no/python"}):
            self.assertTrue(self.build.bodies())
            (self.out / "b/body.npz").unlink()
            with self.assertRaises(FileNotFoundError):
                self.build.bodies()

    def test_views_go_on_with_the_players_who_have_one(self):
        self.build.runner.run = mock.Mock(return_value=False)
        self.assertFalse(self.build.views())             # the ball's camera is missing
        for name in ("real.mp4", "tvcam.npz"):
            (self.out / name).touch()
        self.assertTrue(self.build.views())
        command, outputs = self.build.runner.run.call_args.args[1:]
        self.assertEqual(command[-1], "c")
        self.assertIn(self.out / "tvcam.npz", outputs)

    def test_only_players_with_both_pictures_are_cut_out(self):
        self.build.config.photos = self.out / "photos"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(self.build.cut() and self.build.photo_pose())             # no pictures at all: the movement is solved nevertheless
        for player, views in (("a", ("front", "back")), ("b", ("front",))):
            (self.out / "photos" / player).mkdir(parents=True)
            for view in views:
                (self.out / "photos" / player / f"{view}.png").touch()
        self.build.runner.run = mock.Mock()
        with contextlib.redirect_stdout(io.StringIO()) as output, mock.patch.object(build, "model_home", return_value=Path("home")):
            self.assertTrue(self.build.cut())             # it failed for the one player with pictures: the movement of the others goes on
        self.assertEqual(self.build.runner.run.call_args.args[1][-1], "a")
        self.assertIn("no figure: b, c", output.getvalue())

    def test_goalkeepers_are_looked_for_again_in_a_new_copy_of_the_scene(self):
        self.build.config.scene = self.out / "scene"
        marker, meta = self.out / "logs/goalkeepers.done", self.out / "scene/meta.json"
        marker.touch()
        meta.parent.mkdir()

        def run(name, command, outputs):
            meta.write_text('{"entities": []}')
            return True
        with mock.patch.object(self.build.runner, "run", side_effect=run):
            self.build.scene()
            self.assertFalse(marker.exists())
            marker.touch()
            self.build.scene()
        self.assertTrue(marker.exists())           # the same copy: once is enough

    def test_the_page_is_written_without_any_figure(self):
        page = mock.Mock(return_value=True)
        with mock.patch.dict(build.STEPS, {"page": page}), mock.patch.object(build, "Build", return_value=self.build), \
                mock.patch.object(build.scene_file, "load"), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(build.main(["scene.json", "--only", "figure,export,page"]), 1)
        page.assert_called_once()
        self.assertIn("no player", self.build.runner.failures["export"])

    def test_the_build_stops_when_nobody_is_left(self):
        self.assertFalse(self.step("sys.exit(1)")[0])
        self.assertFalse(self.build._each("next", lambda: python(""), "body.npz", "obs.npz"))


class CommandTest(unittest.TestCase):
    def test_a_missing_model_names_the_variable(self):
        with mock.patch.dict("os.environ", {"FIGURES_SAM_PYTHON": "/no/python"}), self.assertRaisesRegex(FileNotFoundError, "FIGURES_SAM_PYTHON"):
            build.model_python(*build.SAM_PYTHON)

    def test_unknown_steps_and_broken_scene_files_are_refused(self):
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            with self.assertRaises(SystemExit):
                build.main(["scene.json", "--only", "views,dance"])
            self.assertIn("dance", errors.getvalue())
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "scene.json"
                path.write_text("{}")
                self.assertEqual(build.main([str(path)]), 1)
            self.assertIn("missing keys", errors.getvalue())

    def test_a_step_with_nobody_to_work_on_is_no_success(self):
        fake = mock.Mock(runner=mock.Mock(failures={}, failed_now=False))
        with mock.patch.object(build, "Build", return_value=fake), mock.patch.object(build.scene_file, "load"), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            for good, code in ((True, 0), (False, 1)):
                with mock.patch.dict(build.STEPS, {"export": lambda _, good=good: good}):
                    self.assertEqual(build.main(["scene.json", "--only", "export"]), code)
        self.assertIn("stopped at: export", output.getvalue())


if __name__ == "__main__":
    unittest.main()
