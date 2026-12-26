#!/usr/bin/env python3
"""The ball of a scene with the stretches its search lost: high balls, balls that rest and balls that roll.

    .venv/bin/python tools/figures/ball_path.py SCENE.json

The search of the scene follows the ball along the grass. A high ball leaves it, and the gap was closed with a straight way. Where the path does not agree with what was
seen, throws are searched in all raw finds of the detector (ball_flight.py), then resting and rolling balls (ball_ground.py). What stays unexplained keeps the path of the
scene. ball.npy: (frames, 3) pitch metres, z above the grass. Needs the solved players (solve_motion.py, spacing.py), at whom throws begin and end.
Tests: tests/test_figures_ball.py.
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
import atomic_write  # noqa: E402
import veo_camera  # noqa: E402
from figures import ball_flight as bf, ball_ground as bg, ball_rays as br, scene_file  # noqa: E402
from figures.motion_rules import fill_gaps  # noqa: E402
from scene_util import runs  # noqa: E402

SHORTEST = 10            # frames of the video: shorter stretches are left alone
FLAT = 0.6               # m: a throw that stays below was a ball on the grass
EASE, SMALL_STEP = 8, 4.0    # frames, m: a step this small between a throw and the path of the scene is spread over so many frames


def player_places(config: scene_file.SceneFile, scene: scene_file.Scene) -> np.ndarray:
    """Places (frames, people, 2) of everybody, from the solved movement where there is one."""
    spacing = config.out / "spacing.npz"
    shifts = dict(np.load(spacing)) if spacing.exists() else {}
    places = []
    for name in scene.present():
        motion = config.player_dir(name) / "motion.npz"
        if motion.exists():
            with np.load(motion) as content:
                places.append(content["hip"][:, :2] + shifts.get(name, 0))
        else:
            places.append(scene.path(name))
    return np.stack(places, axis=1) if places else np.full((scene.frames, 1, 2), np.nan)


def throws_into(path: np.ndarray, ball: np.ndarray, sightings: br.Sightings, agrees: np.ndarray, places: np.ndarray, clock: bg.Clock) -> list[tuple[int, int]]:
    """Writes the high balls into `path`. ball: the path of the scene, places (frames, people, 2). Returns the stretches [(from, to)] in frames of the scene."""
    lost = [(first, last) for first, last in runs(~agrees) if last - first + 1 >= SHORTEST]
    throws = bf.search_all(sightings.moving, lost, sightings.frames, SHORTEST)
    known = bf.Known(sightings.fps, agrees, lambda time: br.at_times(ball, clock.times, [time])[0],
                     lambda time: places[int(np.clip(round(time * clock.scene_fps), 0, clock.frames - 1))])
    out = []
    for throws_in_a_row in bf.chains(throws, sightings.fps):
        chain = bf.Chain(throws_in_a_row, sightings.moving, known)
        x, seen = chain.solve()
        for k, finds in enumerate(seen):
            begin, finish = chain.moments(x)[k:k + 2] * clock.scene_fps
            first, last = max(0, int(np.ceil(begin))), min(clock.frames - 1, int(np.floor(finish)))
            if last < first:
                continue
            points = chain.at(x, k, np.arange(first, last + 1) / clock.scene_fps)
            if points[:, 2].max() < FLAT:
                continue
            path[first:last + 1] = points
            out.append((first, last))
            print(f"high ball {first}-{last}: seen in {finds.frames_seen()} frames, top {points[:, 2].max():.1f} m, from {points[0].round(1)} to {points[-1].round(1)}")
    return out


def rolls_into(path: np.ndarray, ball: np.ndarray, sightings: br.Sightings, agrees: np.ndarray, thrown: list[tuple[int, int]], clock: bg.Clock,
               half_pitch: tuple[float, float]) -> None:
    """Writes the rolling balls into `path`, between two moments at which the path of the scene is right."""
    lost = ~agrees
    for first, last in thrown:
        lost[int(np.floor(first / clock.scene_fps * clock.video_fps)):int(np.ceil(last / clock.scene_fps * clock.video_fps)) + 1] = False
    for first, last in runs(lost):
        before, after = first - 1, last + 1
        in_throw = any(a - 2 <= clock.scene(frame) <= b + 2 for a, b in thrown for frame in (before, after))
        if last - first + 1 < SHORTEST or before < 0 or after >= clock.video_frames or in_throw:
            continue
        found = bg.rolling(sightings, ball, before, after, clock, half_pitch)
        if found:
            frames, places = found
            path[frames, :2], path[frames, 2] = places, br.RADIUS
            print(f"rolling ball {frames[0]}-{frames[-1]}")


def close(path: np.ndarray, thrown: list[tuple[int, int]], agrees: np.ndarray) -> None:
    """Leads the ball straight from a throw to the next one or to where its path is right again, and takes small steps out there. agrees: per frame of the scene."""
    frames, high = len(path), np.zeros(len(path), bool)
    for first, last in thrown:
        high[first:last + 1] = True
    for first, last in runs(~high & ~agrees):
        before, after = first - 1, last + 1
        if not ((before >= 0 and high[before]) or (after < frames and high[after])):
            continue
        between = np.arange(first, last + 1)
        if before < 0 or after >= frames:
            path[between] = path[after if before < 0 else before]
            path[between, 2] = br.RADIUS
        else:
            path[between] = path[before] + (path[after] - path[before]) * ((between - before) / (after - before))[:, None]
    for first, last in thrown:
        for edge, step in ((first - 1, -1), (last + 1, 1)):
            if not 0 <= edge < frames or high[edge]:
                continue
            jump = path[edge - step] - path[edge]
            if np.linalg.norm(jump) >= SMALL_STEP:
                print(f"step of {np.linalg.norm(jump):.1f} m at {edge}")
                continue
            for k in range(EASE):
                frame = edge + step * k
                if 0 <= frame < frames and not high[frame]:
                    path[frame] += jump * (1 - (k + 1) / (EASE + 1))


def follow(ball: np.ndarray, sightings: br.Sightings, places: np.ndarray, scene_fps: float, half_pitch: tuple[float, float]) -> np.ndarray:
    """The better path (frames, 3), z of the middle of the ball. ball: the path of the scene, places (frames, people, 2)."""
    ball = ball.copy()
    clock = bg.Clock(scene_fps, len(ball), sightings.fps, sightings.frames)
    agrees = br.agreement(sightings, ball, clock.times)
    for first, last in bg.resting(sightings, ball, agrees, clock, half_pitch):
        print(f"resting ball {first}-{last} at {ball[first, :2].round(1)}")
    path = ball.copy()
    thrown = throws_into(path, ball, sightings, agrees, places, clock)
    rolls_into(path, ball, sightings, agrees, thrown, clock, half_pitch)
    if thrown:
        close(path, thrown, np.interp(clock.times, sightings.times, agrees.astype(float)) > 0.5)
    return path


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scene")
    args = parser.parse_args(argv)
    config = scene_file.load(args.scene)
    scene = scene_file.read_scene(config.scene)
    ball = scene.tracks[:, scene.column["ball"]].astype(float)
    ball = fill_gaps(ball, ~np.isnan(ball[:, 0])) + [0, 0, br.RADIUS]
    sightings = br.load(config.detections, veo_camera.load(config.camera))
    pitch, fps = scene.meta["pitch"], scene.meta["fps"]
    path = follow(ball, sightings, player_places(config, scene), fps, (pitch["length"] / 2, pitch["width"] / 2))
    speed = np.linalg.norm(np.diff(path, axis=0), axis=1) * fps * 3.6
    print(f"finds explained: {br.explained(sightings, path, scene.times):.0%}, before {br.explained(sightings, ball, scene.times):.0%}, fastest {speed.max():.0f} km/h")
    result = path - [0, 0, br.RADIUS]
    result[:, 2] = np.maximum(result[:, 2], 0)
    atomic_write.atomic_write(config.out / "ball.npy", lambda file: np.save(file, result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
