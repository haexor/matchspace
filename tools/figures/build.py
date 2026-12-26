#!/usr/bin/env python3
"""Builds the photoreal figures of a panorama scene, step by step (specs/034-photoreal-pipeline).

    .venv/bin/python tools/figures/build.py SCENE.json [--only STEP,...] [--players ID,...]

Steps in order:
    scene         copy with one track per person, goalkeepers
    views         a camera of their own per player
    bodies        body readings in these views
    observations  what the readings say at the scene frames
    who           pictures of players known from other scenes, crops for the others
    cut           the player cut out of their two pictures
    photo-pose    how the player stands in them
    colours       shirt, hair and light as the video shows them
    shape         first figure and body shape from the pictures
    learned       learned human movement for what one camera cannot see
    motion        the whole movement of each player
    fill          stretches nobody saw, with movement seen elsewhere in the scene
    spacing       nobody stands inside somebody else
    ball          high, resting and rolling balls the search of the scene lost
    check         one line per player with what a viewer would notice
    figure        the figure fitted to the pictures
    export        figures and movement for the browser
    page          ground, surroundings and ball for the page, and who has no figure yet

A step whose files exist is skipped. To repeat it, move its files away. A failure is noted in failed.json with the end of its log, and the build stops there. When only
single players fail, it goes on with the others. Exit code 1 when anything failed. Tests: tests/test_figures_build.py.
"""
import argparse
import fcntl
import json
import os
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from contextlib import nullcontext
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import atomic_write  # noqa: E402
import veo_camera  # noqa: E402
from figures import cut_out, scene_file, who  # noqa: E402

HERE = Path(__file__).resolve().parent
SAM_PYTHON = "FIGURES_SAM_PYTHON", "models/sam-3d-body/.venv-sam/bin/python"
GVHMR_HOME = "FIGURES_GVHMR_HOME", "models/gvhmr"       # folder with src/ and venv/
LHM_HOME = "FIGURES_LHM_HOME", "models/lhmpp"           # the same
LOG_END = 600     # characters of a log that failed.json keeps


class Runner:
    """Runs the steps of one scene as processes: skips finished ones, writes a log each and keeps failed.json."""

    def __init__(self, out: Path) -> None:
        self.out = out
        (out / "logs").mkdir(parents=True, exist_ok=True)
        self.failures: dict[str, str] = json.loads((out / "failed.json").read_text()) if (out / "failed.json").exists() else {}
        self.failed_now = False

    def note(self, name: str, problem: str | None) -> None:
        self.failures.pop(name, None)
        if problem is not None:
            self.failures[name] = problem
            self.failed_now = True
        atomic_write.write_json(self.out / "failed.json", self.failures, trailing_newline=True, indent=1, ensure_ascii=False)

    def run(self, name: str, command: Sequence[object], outputs: Sequence[Path], gpu: bool = False, again: bool = False) -> bool:
        """True when all `outputs` exist afterwards. A step that writes no file of its own (no outputs) leaves a marker beside its log.
        gpu: waits until no other step of any scene uses the GPU. again: runs also when everything exists."""
        marker = self.out / "logs" / f"{name}.done"
        if not again and all(path.exists() for path in outputs or [marker]):
            return True
        log, start = self.out / "logs" / f"{name}.log", time.time()
        with open(log, "w") as target, (open(self.out.parent / "gpu.lock", "w") if gpu else nullcontext()) as lock:
            if lock is not None:
                fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                code = subprocess.run([str(part) for part in command], stdout=target, stderr=subprocess.STDOUT).returncode
            except OSError as error:
                target.write(f"cannot be started: {error}\n")
                code = -1
        absent = [str(path) for path in outputs if not path.exists()]
        good = code == 0 and not absent
        problem = None if good else log.read_text(errors="replace")[-LOG_END:] + (f"\nnot written: {', '.join(absent)}" if absent else "")
        self.note(name, problem)
        if good and not outputs:
            marker.touch()
        print(f"{time.strftime('%H:%M:%S')} {name} {'ok' if good else 'FAILED'} {time.time() - start:.0f} s", flush=True)
        return good


def model_python(variable: str, default: str) -> str:
    """Python of a model's environment. FileNotFoundError names the variable to set (docs/photoreal-models.md)."""
    path = os.environ.get(variable, default)
    if not Path(path).exists():
        raise FileNotFoundError(f"{path} not found: set up the model as in docs/photoreal-models.md or point {variable} to its Python")
    return path


def model_home(variable: str, default: str) -> Path:
    """Folder of a model with src/ and venv/. FileNotFoundError names the variable to set."""
    home = Path(os.environ.get(variable, default))
    if not (home / "venv/bin/python").exists():
        raise FileNotFoundError(f"{home}/venv/bin/python not found: set up the model as in docs/photoreal-models.md or point {variable} to its folder")
    return home


def has_goalkeepers(config: scene_file.SceneFile) -> bool:
    entities = json.loads((config.scene / "meta.json").read_text())["entities"]
    return any(e.get("role") == "goalkeeper" and e.get("kit") for e in entities)


class Build:
    """The steps of one scene. Every step may rely on the files of the steps before it."""

    def __init__(self, config: scene_file.SceneFile, scene_path: str, wanted: list[str] | None) -> None:
        self.config, self.scene_path, self.wanted = config, scene_path, wanted
        self.runner = Runner(config.out)

    def _script(self, name: str) -> list[object]:
        return [sys.executable, HERE / name, self.scene_path]

    def everybody(self) -> list[str]:
        """The players on the pitch, nearest first."""
        return scene_file.on_pitch(scene_file.read_scene(self.config.scene), veo_camera.load(self.config.camera)["position"])

    def players(self) -> list[str]:
        """The players on the pitch, limited to the ones asked for."""
        everybody = self.everybody()
        unknown = sorted(set(self.wanted or []) - set(everybody))
        if unknown:
            raise SystemExit(f"not on the pitch in this scene: {', '.join(unknown)}")
        return [p for p in everybody if not self.wanted or p in self.wanted]

    def _have(self, name: str) -> list[str]:
        """The players whose file `name` exists."""
        return [player for player in self.players() if (self.config.player_dir(player) / name).exists()]

    def _each(self, step: str, command: Callable[[], Sequence[object]], needs: str, output: str, gpu: bool = False) -> bool:
        """A step that turns the file `needs` of each player into `output`. A player who fails is noted, and the next steps go on without them.
        command is only asked for when somebody is unfinished, so finished work does not need the model."""
        finished = self._have(output)
        open_ = [player for player in self._have(needs) if player not in finished]
        if open_:
            self.runner.run(step, [*command(), "--players", ",".join(open_)], [self.config.player_dir(player) / output for player in open_], gpu=gpu)
        return bool(self._have(output))

    def scene(self) -> bool:
        config = self.config
        if not (config.scene / "meta.json").exists():      # a new copy knows no goalkeepers yet, whatever the marker of an older one says
            (config.out / "logs/goalkeepers.done").unlink(missing_ok=True)
        if not self.runner.run("scene", self._script("join_tracks.py"), [config.scene / "meta.json"]):
            return False
        if has_goalkeepers(config):
            return True
        command = [sys.executable, HERE.parent / "keeper_role.py", config.scene, config.camera, config.video, config.detections,
                   "--every", 10]       # it runs on the CPU, and colours need no more pictures
        return self.runner.run("goalkeepers", command, [])

    def views(self) -> bool:
        """One pass through the video for all players. A player who fails is noted, and the next steps go on without them."""
        players, finished = self.players(), self._have("view.npz")
        players = [player for player in players if player not in finished] or players
        of_the_ball = [self.config.out / "real.mp4", self.config.out / "tvcam.npz"]
        outputs = [*of_the_ball, *(self.config.player_dir(player) / "view.npz" for player in players)]
        self.runner.run("views", [*self._script("player_views.py"), "--players", ",".join(players)], outputs)
        return all(path.exists() for path in of_the_ball) and bool(self._have("view.npz"))

    def bodies(self) -> bool:
        return self._each("bodies", lambda: [model_python(*SAM_PYTHON), HERE / "read_bodies.py", self.scene_path], "view.npz", "body.npz", gpu=True)

    def observations(self) -> bool:
        return self._each("observations", lambda: self._script("observations.py"), "body.npz", "obs.npz")

    def who(self) -> bool:
        """Looks are compared within a whole team, so --players does not limit this step. who.json is made again every time: new pictures or scenes may
        have come."""
        traits = self.config.out / "traits.json"
        observed = [player for player in self.everybody() if (self.config.player_dir(player) / "obs.npz").exists()]
        changed = traits.exists() and set(observed) != set(json.loads(traits.read_text()))
        if not self.runner.run("traits", [*self._script("traits.py"), "--players", ",".join(observed)], [traits], again=changed):
            return False
        return self.runner.run("who", self._script("who.py"), [self.config.out / "who.json"], again=True)

    def pictured(self) -> list[str]:
        """The players with a front and a back picture. Only they get a figure."""
        return [player for player in self.players() if who.has_pictures(self.config.photos / player)]

    # The movement needs no pictures: when cut, photo_pose or colours fail, that is noted and the next steps go on.

    def cut(self) -> bool:
        """The script itself knows which pictures are new or were replaced, so it is asked every time."""
        players = self.pictured()
        bare = [player for player in self.players() if player not in players]
        if bare:
            print("without pictures, no figure:", ", ".join(bare))
        if not players:
            return True
        outputs = [self.config.player_dir(player) / f"cut_{view}.png" for player in players for view in cut_out.VIEWS]
        command = [model_home(*LHM_HOME) / "venv/bin/python", HERE / "cut_out.py", self.scene_path, "--players", ",".join(players)]
        self.runner.run("cut", command, outputs, again=True)
        return True

    def photo_pose(self) -> bool:
        self._each("photo-pose", lambda: [model_python(*SAM_PYTHON), HERE / "photo_pose.py", self.scene_path], "pictures.json", "photo_pose.npz", gpu=True)
        return True

    def colours(self) -> bool:
        """A shirt colour is taken from a whole team, so --players does not limit this step."""
        players = [player for player in self.everybody() if (self.config.player_dir(player) / "photo_pose.npz").exists()]
        if players:
            self.runner.run("colours", [*self._script("colours.py"), "--players", ",".join(players)], [self.config.out / "colours.json"], again=True)
        return True

    def _solved(self, step: str, script: str, needs: str, output: str, *options: str, model: tuple[str, str] = GVHMR_HOME,
                gpu: bool = True) -> bool:
        def command() -> list[object]:
            home = model_home(*model)
            return [home / "venv/bin/python", HERE / script, self.scene_path, "--home", home, *options]
        return self._each(step, command, needs, output, gpu=gpu)

    def shape(self) -> bool:
        self._solved("shape", "fit_figure.py", "photo_pose.npz", "shape.npy", "--shape", model=LHM_HOME)
        return True

    def learned(self) -> bool:
        return self._solved("learned", "learned_motion.py", "obs.npz", "learned.npz")

    def motion(self) -> bool:
        return self._solved("motion", "solve_motion.py", "learned.npz", "motion_seen.npz", gpu=False)

    def fill(self) -> bool:
        return (self._each("fill", lambda: self._script("fill_motion.py"), "motion_seen.npz", "fill.npz")
                and self._solved("motion-filled", "solve_motion.py", "fill.npz", "motion.npz", "--filled", gpu=False))

    def spacing(self) -> bool:
        return self.runner.run("spacing", self._script("spacing.py"), [self.config.out / "spacing.npz"], again=True)

    def ball(self) -> bool:
        return self.runner.run("ball", self._script("ball_path.py"), [self.config.out / "ball.npy"])

    def check(self) -> bool:
        good = self.runner.run("check", self._script("check.py"), [self.config.out / "check.json"], again=True)
        print((self.config.out / "logs/check.log").read_text(), end="")
        return good

    # The page also shows a scene without figures and names who is missing: when figure or export fail, that is noted and the page is still written.

    def figure(self) -> bool:
        self._solved("figure", "fit_figure.py", "shape.npy", "figure.npz", model=LHM_HOME)
        return True

    def export(self) -> bool:
        """The script itself knows whose files are out of date, so it is asked every time."""
        players = [player for player in self._have("figure.npz") if player in self._have("motion.npz")]
        if not players:
            self.runner.note("export", "no player has both a figure and a movement")
            print("export FAILED: no player has both a figure and a movement")
            return True
        self.runner.run("export", [*self._script("export_figure.py"), "--players", ",".join(players)],
                        [self.config.out / "web" / f"{player}.json" for player in players], again=True)
        return True

    def page(self) -> bool:
        """Written anew every time: figures and the ball may have changed. --players does not limit it, the page tells who is missing."""
        web = self.config.out / "web"
        good = self.runner.run("page", [*self._script("page_scene.py"), "--players", ",".join(self.everybody())], [web / "scene.json"], again=True)
        if good:
            print("\n".join((self.config.out / "logs/page.log").read_text().splitlines()[-2:]))
        return good


STEPS: dict[str, Callable[[Build], bool]] = {
    "scene": Build.scene, "views": Build.views, "bodies": Build.bodies, "observations": Build.observations, "who": Build.who,
    "cut": Build.cut, "photo-pose": Build.photo_pose, "colours": Build.colours, "shape": Build.shape,
    "learned": Build.learned, "motion": Build.motion, "fill": Build.fill, "spacing": Build.spacing, "ball": Build.ball, "check": Build.check,
    "figure": Build.figure, "export": Build.export, "page": Build.page,
}


def step_names(text: str) -> list[str]:
    names = text.split(",")
    unknown = sorted(set(names) - set(STEPS))
    if unknown:
        raise argparse.ArgumentTypeError(f"unknown steps: {', '.join(unknown)} (known: {', '.join(STEPS)})")
    return names


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scene")
    parser.add_argument("--only", type=step_names, default=list(STEPS))
    parser.add_argument("--players", type=lambda text: text.split(","))
    args = parser.parse_args(argv)
    stopped = None
    try:
        build = Build(scene_file.load(args.scene), args.scene, args.players)
        for name, step in STEPS.items():
            if name in args.only and not step(build):
                stopped = name
                break
    except (scene_file.SceneFileError, FileNotFoundError) as error:
        print(error, file=sys.stderr)
        return 1
    print("failed:", ", ".join(build.runner.failures) or "none")
    if stopped:
        print("stopped at:", stopped)         # also when the step found nobody to work on, which is no entry in failed.json
    return int(build.runner.failed_now or stopped is not None)


if __name__ == "__main__":
    sys.exit(main())
