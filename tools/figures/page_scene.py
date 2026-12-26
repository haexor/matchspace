#!/usr/bin/env python3
"""The description and the surroundings of a scene for the page `photoreal`.

    .venv/bin/python tools/figures/page_scene.py SCENE.json --players ID,...

Writes web/scene.json, the camera of the recording and the pictures of ground and surroundings, all measured from the video
(specs/034-photoreal-pipeline/contracts/page-files.md), and links the folder as web/data/NAME so that the page finds it. --players: everybody on the
pitch. Players without a figure are listed as missing, and the page says that the scene is incomplete. Tests: tests/test_figures_page.py.
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
import atomic_write  # noqa: E402
import camera_path  # noqa: E402
import veo_camera  # noqa: E402
from figures import ball_look, ground_picture, scene_file, surroundings  # noqa: E402
from figures.colours import PAGE_LIGHT  # noqa: E402

FORMAT = 1
PAGES = Path("web/data")
FIGURE_LIGHT = 1.13 / PAGE_LIGHT        # the network paints folds and shade into the figures: without 1.13 their shirts are darker than in the video
GROUND_FRAMES = 12
QUALITY = {".jpg": [cv2.IMWRITE_JPEG_QUALITY, 92], ".webp": [cv2.IMWRITE_WEBP_QUALITY, 90]}
FILES = {"ground": "ground.jpg", "near": "near.jpg"}


def write_picture(path: Path, picture: np.ndarray) -> None:
    good, data = cv2.imencode(path.suffix, picture.clip(0, 255).astype(np.uint8), QUALITY[path.suffix])
    if not good:
        raise RuntimeError(f"{path} cannot be encoded")
    atomic_write.write_bytes(path, data.tobytes())


def frames_of(video: Path, numbers):
    """Pairs of number and picture, in rising order. Frames that cannot be read are left out."""
    wanted, capture = set(int(n) for n in numbers), cv2.VideoCapture(str(video))
    for number in range(max(wanted, default=-1) + 1):
        if not capture.grab():
            break
        if number in wanted:
            good, picture = capture.retrieve()
            if good:
                yield number, picture
    capture.release()


def to_viewer(points: np.ndarray) -> list:
    """Pitch metres (n, 3) -> x, y up, z of the viewer; None for a frame without a position."""
    return [None if np.isnan(p).any() else [round(float(p[0]), 4), round(float(p[2]), 4), round(float(-p[1]), 4)] for p in points]


def corner(point) -> list[float]:
    return [round(float(point[0]), 3), round(float(-point[1]), 3)]


def as_wall(file: str, start, end, height: float) -> dict:
    return {"file": file, "from": corner(start), "to": corner(end), "height": round(float(height), 2)}


def ground(config: scene_file.SceneFile, pitch: dict, camera, web: Path, frames: int) -> dict:
    picture = cv2.imread(str(config.scene / pitch["texture"]["file"])).astype(np.float32)
    picture = ground_picture.clean_verge(ground_picture.without_seams(picture), pitch["texture"]["margin"], pitch["length"])
    some = frames_of(config.out / "real.mp4", np.linspace(0, frames - 1, GROUND_FRAMES))
    light = ground_picture.light_of_the_clip(picture, pitch, some, camera)
    print(f"grass {light:.2f} times as bright as in the picture of the ground")
    write_picture(web / FILES["ground"], ground_picture.in_light(picture, light))
    return {"file": FILES["ground"], "margin": {side: pitch["texture"]["margin"][side] for side in ("left", "right", "far", "near")}}


def same_camera(config: scene_file.SceneFile, panorama: dict, edge: float):
    """The ground behind the railing in the other scenes of this camera."""
    for path in sorted(config.path.parent.glob("*.json")):
        try:
            other = scene_file.load(path)
        except scene_file.SceneFileError:
            continue
        if other.camera == config.camera and other.video != config.video:
            print("paving also looked for in", path.stem)
            yield surroundings.look_down(panorama, veo_camera.background(other.video), edge)


def around(config: scene_file.SceneFile, pitch: dict, web: Path) -> dict:
    """Walls and the ground on the side of the camera."""
    panorama, background = veo_camera.load(config.camera), veo_camera.background(config.video)
    margin, half_length, half_width = pitch["texture"]["margin"], pitch["length"] / 2, pitch["width"] / 2
    left, right, edge = -half_length - margin["left"], half_length + margin["right"], -half_width - margin["near"]
    back, walls = edge - surroundings.DEPTH, []
    for wall in pitch["backdrop"]["walls"]:
        picture = cv2.imread(str(config.scene / wall["file"]), cv2.IMREAD_UNCHANGED)
        side = 0 if wall["from"][0] != wall["to"][0] else int(np.sign(wall["from"][0]))
        if side:
            picture = surroundings.hide_goal(picture, surroundings.goal_mask(panorama, wall, picture.shape[:2], side))
        else:
            write_picture(web / "near_back.webp", picture)
            walls.append(as_wall("near_back.webp", (right, back), (left, back), wall["height"]))
        write_picture(web / wall["file"], picture)
        walls.append(as_wall(wall["file"], wall["from"], wall["to"], wall["height"]))
    sky = surroundings.sky_colour(panorama, background)
    for file, start, end, seen_at_end in (("near_left.webp", (left, back), (left, edge), True), ("near_right.webp", (right, edge), (right, back), False)):
        picture, height = surroundings.side_wall(panorama, background, start, end, sky, seen_at_end)
        write_picture(web / file, picture)
        walls.append(as_wall(file, start, end, height))
    seen = surroundings.look_down(panorama, background, edge)
    write_picture(web / FILES["near"], surroundings.near_ground(seen, right - left, same_camera(config, panorama, edge)))
    return {"walls": walls, "sky": pitch["backdrop"]["sky"],
            "near": {"file": FILES["near"], "from": corner((left, edge)), "to": corner((right, back))}}


def recording_camera(camera, height: int, fps: float, web: Path) -> dict:
    """The camera of real.mp4, in the format of the viewer's camera path."""
    views = [camera_path.view({"R": turn, "K": lens}, place, height) for turn, lens, place in zip(camera["W"], camera["K"], camera["C"])]
    atomic_write.write_bytes(web / camera_path.FILE, np.array(views, "<f4").tobytes())
    return {"file": camera_path.FILE, "frames": len(views), "fps": fps, "format": camera_path.FORMAT}


def link(web: Path, name: str) -> None:
    """web/data/NAME leads to the folder of the page's files. A folder that is already there under this name is left alone."""
    place = PAGES / name
    if place.is_symlink() and place.resolve() == web.resolve():
        return
    if place.exists() or place.is_symlink():
        raise FileExistsError(f"{place} already belongs to something else: rename the scene file or move the folder away")
    place.parent.mkdir(parents=True, exist_ok=True)
    place.symlink_to(web.resolve(), target_is_directory=True)


def names(meta: dict) -> dict[str, str]:
    """What the page calls a player: team and shirt number, ? for a number nobody read."""
    entities = [entity for entity in meta["entities"] if entity["kind"] == "player"]
    return {e["id"]: f"{meta['teams'][e['team']]['name']} " + (f"? ({e['id']})" if e.get("number") is None else str(e["number"])) for e in entities}


def describe(config: scene_file.SceneFile, players: list[str]) -> dict:
    web, scene = config.out / "web", scene_file.read_scene(config.scene)
    web.mkdir(exist_ok=True)
    pitch, fps = scene.meta["pitch"], scene.meta["fps"]
    if not pitch.get("texture") or not pitch.get("backdrop"):
        raise ValueError(f"{config.scene}: ground and surroundings are missing (tools/veo_ground.py, tools/veo_backdrop.py)")
    with np.load(config.out / "tvcam.npz") as content:
        camera = dict(content)
    ball = np.load(config.out / "ball.npy")
    called = names(scene.meta)
    figures = [player for player in players if (web / f"{player}.json").exists()]
    paths = np.array([scene.path(player) for player in scene.players])
    capture = cv2.VideoCapture(str(config.out / "real.mp4"))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    capture.release()
    look = ball_look.read(frames_of(config.out / "real.mp4", range(scene.frames)), ball, camera, paths)
    print("colours of the ball:", look or "not readable")
    rail = config.rail and {**config.rail, "y": -config.rail["y"]}
    return {"format": FORMAT, "players": [{"id": player, "name": called[player]} for player in figures],
            "missing": [{"id": player, "name": called[player]} for player in players if player not in figures], "frames": scene.frames, "fps": fps,
            "camera": recording_camera(camera, height, fps, web), "ball": to_viewer(ball), "ballLook": look, "figureLight": round(FIGURE_LIGHT, 3),
            "pitch": {"length": pitch["length"], "width": pitch["width"], "ground": ground(config, pitch, camera, web, scene.frames)},
            "surroundings": {**around(config, pitch, web), "rail": rail}}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scene")
    parser.add_argument("--players", required=True, type=lambda text: text.split(","))
    args = parser.parse_args(argv)
    config = scene_file.load(args.scene)
    description = describe(config, args.players)
    atomic_write.write_json(config.out / "web/scene.json", description)
    link(config.out / "web", config.name)
    if description["missing"]:
        print("INCOMPLETE, no figure for", ", ".join(player["id"] for player in description["missing"]))
    print(f"/photoreal?match={config.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
