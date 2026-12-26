"""The scene file of the figure pipeline: which finished scene, camera, video and detections belong together, and where the results go.

A scene file is JSON (specs/034-photoreal-pipeline/contracts/build.md). Its paths are relative to the folder the command runs in, the results lie in
data/work/figures/NAME/. The source scene is only read. The steps work on the copy in the output folder. Tests: tests/test_figures_scene_file.py.
"""
import json
import math
import re
import sys
import traceback
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
import self_collision  # noqa: E402
import track_file  # noqa: E402

OUTPUT = Path("data/work/figures")
INPUTS = ("source", "camera", "video", "detections", "teams")     # paths that must exist
REQUIRED = (*INPUTS, "match")
RAIL = ("y", "height", "post", "first")                           # m: place and height of a railing, distance of its posts, x of one of them


class SceneFileError(ValueError):
    """The scene file cannot be used. The message names the key or path."""


@dataclass(frozen=True)
class SceneFile:
    """The inputs of one scene and its output folder."""

    path: Path
    source: Path
    camera: Path
    video: Path
    detections: Path
    teams: Path          # kit descriptions for the image AI (tools/team_detect.py)
    match: str           # scenes with the same name show the same players
    rail: dict | None = None     # railing in front of the camera side, for the page

    @property
    def name(self) -> str:
        return self.path.stem

    @property
    def out(self) -> Path:
        return OUTPUT / self.name

    @property
    def scene(self) -> Path:
        """The scene copy the steps work on (join_tracks.py)."""
        return self.out / "scene"

    @property
    def photos(self) -> Path:
        """Per player a folder or link with front.png and back.png (who.py)."""
        return self.out / "photos"

    def player_dir(self, player: str) -> Path:
        return self.out / player


def load(path) -> SceneFile:
    """The scene file at `path`. SceneFileError for missing or unknown keys and for inputs that do not exist."""
    path = Path(path)
    try:
        content = json.loads(path.read_text())
    except json.JSONDecodeError as error:
        raise SceneFileError(f"{path} is not valid JSON: {error}") from error
    if not isinstance(content, dict):
        raise SceneFileError(f"{path} must hold a JSON object")
    missing, unknown = sorted(set(REQUIRED) - set(content)), sorted(set(content) - {*REQUIRED, "rail"})
    if missing or unknown:
        raise SceneFileError(f"{path}: " + "; ".join(f"{what} keys: {', '.join(keys)}" for what, keys in (("missing", missing), ("unknown", unknown)) if keys))
    if not isinstance(content["match"], str) or not re.fullmatch(r"[\w.-]+", content["match"]):
        raise SceneFileError(f"{path}: match must be a name of letters, digits, dots, dashes and underscores")
    rail = content.get("rail")
    if rail is not None and not (isinstance(rail, dict) and set(rail) == set(RAIL) and all(isinstance(v, (int, float)) and math.isfinite(v) for v in rail.values()) and rail["post"] > 0):
        raise SceneFileError(f"{path}: rail needs the numbers {', '.join(RAIL)}, and post must be above 0")
    inputs = {key: Path(content[key]) for key in INPUTS}
    absent = [f"{key} ({value})" for key, value in inputs.items() if not value.exists()]
    if absent:
        raise SceneFileError(f"{path}: not found: {', '.join(absent)}")
    config = SceneFile(path, **inputs, match=content["match"], rail=rail)
    if config.source.resolve() == config.scene.resolve():
        raise SceneFileError(f"{path}: source is the output folder {config.scene}, which the steps change")
    return config


@dataclass
class Scene:
    """A finished scene in memory: meta.json, the paths (frames, entities, 3) in metres and the poses of the players."""

    meta: dict
    tracks: np.ndarray
    joints: np.ndarray                    # (frames, players, 20, 3), NaN where a player has no pose
    players: list[str] = field(init=False)     # every player of the scene, in the order of the poses
    column: dict[str, int] = field(init=False)     # entity -> column of tracks

    def __post_init__(self) -> None:
        self.players = [e["id"] for e in self.meta["entities"] if e["kind"] == "player"]
        self.column = {e["id"]: i for i, e in enumerate(self.meta["entities"])}

    @property
    def frames(self) -> int:
        return self.meta["frames"]

    @property
    def times(self) -> np.ndarray:
        return np.arange(self.frames) / self.meta["fps"]

    def path(self, entity: str) -> np.ndarray:
        """Ground path (frames, 2), NaN where the entity is not in the scene."""
        return self.tracks[:, self.column[entity], :2]

    def present(self) -> list[str]:
        """Players with a position in at least one frame."""
        return [p for p in self.players if (~np.isnan(self.path(p)[:, 0])).any()]


def read_scene(folder) -> Scene:
    meta, _, joints, present = self_collision.load_poses(folder)
    joints[~present] = np.nan
    return Scene(meta, track_file.read_tracks(folder, meta), joints)


def on_pitch(scene: Scene, camera_place) -> list[str]:
    """Players who stand on the pitch most of the time, the nearest to the camera first."""
    length, width = scene.meta["pitch"]["length"], scene.meta["pitch"]["width"]
    place = {p: np.nanmedian(scene.path(p), axis=0) for p in scene.present()}
    inside = [p for p, (x, y) in place.items() if abs(x) < length / 2 and abs(y) < width / 2]
    return sorted(inside, key=lambda p: float(np.hypot(*(place[p] - np.asarray(camera_place)[:2]))))


def for_each(players: Iterable[str], work: Callable[[str], None]) -> int:
    """Does `work` for one player after the other. One who fails is reported and the others go on. Returns the exit code of the step."""
    failed = []
    for player in players:
        try:
            work(player)
        except Exception:      # whatever goes wrong with one player must not stop the others
            traceback.print_exc()
            failed.append(player)
    if failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
    return int(bool(failed))
