#!/usr/bin/env python3
"""Movement for stretches in which the camera does not see a player, put together from movement that was really seen in the scene (motion matching).

    .venv/bin/python tools/figures/fill_motion.py SCENE.json [--players ID,...]

The library holds every well-read piece of every player (motion_seen.npz of solve_motion.py), also mirrored. For each gap of a player the piece is searched whose pace,
direction and pose fit the path. PLAYER/fill.npz: root, body and hip as in motion_seen.npz with the gaps filled, use (frames,) where. solve_motion.py --filled then
solves these players again. A player who is always seen gets the file too, with use empty. Tests: tests/test_figures_fill_motion.py.
"""
import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation, Slerp

sys.path.insert(0, str(Path(__file__).parent.parent))
import atomic_write  # noqa: E402
from figures import motion_rules as rules, scene_file  # noqa: E402
from scene_util import segments  # noqa: E402

FPS = rules.FPS
AHEAD = (5, 10, 15)          # frames: the path is compared this far ahead
EVERY = 8                    # frames until a better piece is looked for
BLEND = 6                    # frames from one piece to the next
MEET = 12                    # frames of blending into the first frame that is seen again
ARRIVE = 40                  # frames in which the place is led to where the player is seen again
MIN_PIECE, MIN_GAP = 20, 10  # frames
POSE = 5.0                   # weight of the pose against the path
PULL = 0.04                  # share of the distance to the path, and of the turn that is missing, that is taken off per frame
JUMP, NEAR = 0.45, 10        # m per frame, frames: a reading that jumps this close to a gap belongs to the gap
MAX_TURN = 1.2               # rad within half a second
RUNNING, MOVING = 2.0, 0.5   # m/s: from here on a player looks where they run; below they look at the ball
FULL_HEIGHT, UPRIGHT = 0.86, 0.88     # share of the usual height, cosine of the lean: only people on their feet serve as example

L_ANKLE, R_ANKLE, L_WRIST, R_WRIST, NECK, HEAD = 7, 8, 20, 21, 12, 15
SWAP = [1, 0, 2, 4, 3, 5, 7, 6, 8, 10, 9, 11, 13, 12, 14, 16, 15, 18, 17, 20, 19]       # left <-> right in body_pose
SWAP_JOINTS = [0] + [i + 1 for i in SWAP]
MIRROR = np.array([1, -1, 1])           # the pitch mirrored across its long axis


def heading(root: np.ndarray) -> np.ndarray:
    """Direction (rad) in which the body faces, for rotation vectors (n, 3)."""
    ahead = Rotation.from_rotvec(root).apply([0, 0, 1.0])
    return np.arctan2(ahead[..., 1], ahead[..., 0])


def shortest(angle: float) -> float:
    """The same turn between -pi and pi."""
    return (angle + np.pi) % (2 * np.pi) - np.pi


def turned(vectors: np.ndarray, angle) -> np.ndarray:
    """Ground vectors (..., 2) turned by `angle`."""
    c, s = np.cos(angle), np.sin(angle)
    return np.stack([c * vectors[..., 0] - s * vectors[..., 1], s * vectors[..., 0] + c * vectors[..., 1]], axis=-1)


def mix(a: np.ndarray, b: np.ndarray, weight: float) -> np.ndarray:
    """Between two rotation vectors (3,) or two sets of them (n, 3), each on the shortest way."""
    pairs = np.stack([np.atleast_2d(a), np.atleast_2d(b)], axis=1)
    out = np.stack([Slerp([0, 1], Rotation.from_rotvec(pair))(weight).as_rotvec() for pair in pairs])
    return out.reshape(np.shape(a))


def features(joints: np.ndarray, hip: np.ndarray, root: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Heading (n,), and the pose as the comparison sees it (n, 18): ankles, wrists and speed of the ankles, seen from the player."""
    direction = heading(root)
    local = joints - np.column_stack([hip[:, :2], np.zeros(len(hip))])[:, None]
    local = np.concatenate([turned(local[..., :2], -direction[:, None]), local[..., 2:]], axis=-1)
    speed = np.gradient(local, axis=0) * FPS
    parts = [local[:, [L_ANKLE, R_ANKLE]] / 0.12, local[:, [L_WRIST, R_WRIST]] / 0.25, speed[:, [L_ANKLE, R_ANKLE]] / 1.2]
    return direction, np.concatenate([part.reshape(len(hip), 6) for part in parts], axis=1)


@dataclass
class Piece:
    """A stretch of really seen movement."""

    root: np.ndarray
    body: np.ndarray
    hip: np.ndarray
    joints: np.ndarray
    size: float
    heading: np.ndarray = field(init=False)
    pose: np.ndarray = field(init=False)

    def __post_init__(self) -> None:
        direction, self.pose = features(self.joints, self.hip, self.root)
        self.heading = np.unwrap(direction)

    def __len__(self) -> int:
        return len(self.root)

    def mirrored(self) -> "Piece":
        matrices = np.diag(MIRROR) @ Rotation.from_rotvec(self.root).as_matrix() @ np.diag([-1.0, 1, 1])
        return Piece(Rotation.from_matrix(matrices).as_rotvec(), self.body[:, SWAP] * [1, -1, -1], self.hip * MIRROR, (self.joints * MIRROR)[:, SWAP_JOINTS], self.size)

    def pose_at(self, i: int) -> np.ndarray:
        """The pose as features() gives it, from the frames right around i."""
        near = slice(max(0, i - 1), i + 2)
        return features(self.joints[near], self.hip[near], self.root[near])[1][min(1, i)]


def pieces_of(motion: dict) -> list[Piece]:
    """The well-read stretches of one player in which they are on their feet and keep their hands below the neck, each also mirrored."""
    joints, seen = motion["joints"], motion["seen"]
    if not seen.any():
        return []
    height = joints[:, HEAD, 2] - joints[:, [L_ANKLE, R_ANKLE], 2].min(axis=1)
    trunk = joints[:, NECK] - joints[:, 0]
    good = seen & (motion["qual"] > 0.6) & (height > FULL_HEIGHT * np.nanmedian(height[seen])) & (trunk[:, 2] / np.linalg.norm(trunk, axis=1) > UPRIGHT)
    good &= ~(joints[:, [L_WRIST, R_WRIST], 2] > joints[:, NECK, 2][:, None]).any(axis=1)
    out = []
    for start, end in segments(good, MIN_PIECE):
        hip = motion["hip"][start:end].copy()
        hip[:, :2] = gaussian_filter1d(hip[:, :2], 1, axis=0, mode="nearest")
        piece = Piece(motion["root"][start:end], motion["body"][start:end], hip, joints[start:end], float(motion["scale"]))
        out += [piece, piece.mirrored()]
    return out


class Library:
    """All pieces, and for every frame that can start a stretch: where the player goes from there, how far they turn, and their pose."""

    def __init__(self, pieces: list[Piece]) -> None:
        self.pieces = pieces
        starts, ways, poses = [], [], []
        for k, piece in enumerate(pieces):
            for i in range(len(piece) - AHEAD[-1] - 1):
                way = [turned(piece.hip[i + a, :2] - piece.hip[i, :2], -piece.heading[i]) for a in AHEAD]
                turn = piece.heading[i + AHEAD[-1]] - piece.heading[i]
                starts.append((k, i))
                ways.append(np.concatenate([*way, [np.cos(turn), np.sin(turn)]]))
                poses.append(piece.pose[i])
        self.starts, self.ways, self.poses = np.array(starts, int).reshape(-1, 2), np.array(ways), np.array(poses)

    def best(self, way: np.ndarray, turn: float, pose: np.ndarray | None, current: tuple[int, int] | None) -> tuple[int, int]:
        """(piece, frame) that fits the way ahead (6,), the turn and the pose best. current: where the player is now. Going on is preferred, going back is avoided."""
        cost = (((self.ways[:, :6] - way) / [0.12, 0.12, 0.2, 0.2, 0.3, 0.3]) ** 2).sum(axis=1)
        cost += 3 * ((self.ways[:, 6] - np.cos(turn)) ** 2 + (self.ways[:, 7] - np.sin(turn)) ** 2)
        if pose is not None:
            cost += POSE * ((self.poses - pose) ** 2).mean(axis=1)
        if current is not None:
            same, frame = self.starts[:, 0] == current[0], self.starts[:, 1]
            cost[same & (np.abs(frame - current[1] - 1) <= 1)] -= 1.5
            cost[same & (frame <= current[1]) & (frame > current[1] - 20)] += 2
        return tuple(int(value) for value in self.starts[cost.argmin()])


def gaps(blind: np.ndarray, place: np.ndarray) -> list[tuple[int, int]]:
    """Stretches [(from, to)] to fill. Readings that jump right before the player leaves the picture or right after they come back belong to the gap."""
    count, step = len(blind), np.linalg.norm(np.diff(place, axis=0), axis=1)
    out = []
    for start, end in segments(blind, MIN_GAP):
        before = [f for f in range(max(1, start - NEAR), min(start + 1, count)) if step[f - 1] > JUMP]
        after = [f for f in range(end, min(count, end + NEAR)) if (step[f - 1:f + 1] > JUMP).any()]
        out.append((min(before, default=start), max(after, default=end - 1) + 1))
    return out


class Filler:
    """Fills the gaps of one player."""

    def __init__(self, library: Library, motion: dict, track: np.ndarray, ball: np.ndarray | None) -> None:
        """track (frames, 2): path of the scene. ball (frames, 2) or None."""
        self.library, self.motion, self.ball, self.frames = library, motion, ball, len(track)
        known = ~np.isnan(track[:, 0])
        self.track = gaussian_filter1d(rules.fill_gaps(track, known), 6, axis=0, mode="nearest")
        self.root, self.body, self.hip = (motion[name].copy() for name in ("root", "body", "hip"))
        self.use = np.zeros(self.frames, bool)
        self.seen_heading, self.seen_pose = features(motion["joints"], motion["hip"], motion["root"])

    def _path(self, start: int, end: int) -> np.ndarray:
        """The path through the gap, bent so that it begins and ends where the player was solved."""
        first, last = start == 0, end == self.frames
        off_start = 0 if first else self.motion["hip"][start - 1, :2] - self.track[start - 1]
        off_end = 0 if last else self.motion["hip"][end, :2] - self.track[end]
        share = np.linspace(0, 1, end - start)[:, None]
        return self.track[start:end] + (1 - share) * off_start + share * off_end

    def _to_ball(self, frame: int, place: np.ndarray) -> float:
        x, y = self.ball[min(frame, self.frames - 1)] - place
        return np.arctan2(y, x)

    def _first_heading(self, path: np.ndarray, start: int, place: np.ndarray) -> float:
        if start > 0:
            return self.seen_heading[start - 1]
        way = path[min(12, len(path) - 1)] - path[0]
        if np.linalg.norm(way) > 0.5:
            return np.arctan2(way[1], way[0])
        return 0.0 if self.ball is None else self._to_ball(start, place)

    def _wanted_heading(self, now: np.ndarray, later: np.ndarray, frame: int, end: int, place: np.ndarray, direction: float) -> float:
        """Where the player should face half a second later."""
        if end < self.frames and end - frame <= 30:
            return self.seen_heading[end]
        way = later - now
        pace = np.linalg.norm(way) / AHEAD[-1] * FPS
        if pace <= RUNNING and self.ball is not None:
            return self._to_ball(frame + AHEAD[-1], place)
        return np.arctan2(way[1], way[0]) if pace > MOVING else direction

    def fill(self, start: int, end: int) -> int:
        """Fills one gap. Returns how often the piece changed."""
        path = self._path(start, end)

        def ahead(frame: int) -> np.ndarray:
            return path[min(frame - start, len(path) - 1)]

        place = (self.motion["hip"][start - 1, :2] if start else self.track[0]).copy()
        direction = self._first_heading(path, start, place)
        pose = self.seen_pose[start - 1] if start else None
        current, since, changes, began, before, turn = None, 0, 0, start, None, 0.0
        for frame in range(start, end):
            if current is None or since >= EVERY or current[1] + 1 >= len(self.library.pieces[current[0]]) - 1:
                way = np.concatenate([turned(ahead(frame + h) - place, -direction) for h in AHEAD])
                wanted = self._wanted_heading(ahead(frame), ahead(frame + AHEAD[-1]), frame, end, place, direction)
                rotate = np.clip(shortest(wanted - direction), -MAX_TURN, MAX_TURN)
                chosen = self.library.best(way, rotate, pose, current)
                if current is not None and chosen[0] == current[0] and abs(chosen[1] - current[1] - 1) <= 1:
                    chosen = chosen[0], min(current[1] + 1, len(self.library.pieces[chosen[0]]) - 1)
                else:
                    changes, began = changes + 1, frame
                    before = (self.root[frame - 1].copy(), self.body[frame - 1].copy(), self.hip[frame - 1, 2]) if frame else None
                current, since = chosen, 0
            else:
                current, since = (current[0], current[1] + 1), since + 1
            piece, i = self.library.pieces[current[0]], current[1]
            following = min(i + 1, len(piece) - 1)
            if frame == began:
                turn = direction - piece.heading[i]
            missing = shortest(self._wanted_heading(ahead(frame), ahead(frame + AHEAD[-1]), frame, end, place, direction) - direction)
            turn += PULL * np.clip(missing, -MAX_TURN, MAX_TURN)
            root = (Rotation.from_euler("z", turn) * Rotation.from_rotvec(piece.root[i])).as_rotvec()
            body, height = piece.body[i], piece.hip[i, 2] / piece.size * float(self.motion["scale"])
            weight = min(1, (frame - began + 1) / BLEND)
            if before is not None and weight < 1:
                root, body, height = mix(before[0], root, weight), mix(before[1], body, weight), before[2] * (1 - weight) + height * weight
            self.root[frame], self.body[frame], self.hip[frame], self.use[frame] = root, body, (*place, height), True
            place = place + turned(piece.hip[following, :2] - piece.hip[i, :2], turn) + (ahead(frame) - place) * PULL
            direction, pose = piece.heading[following] + turn, piece.pose_at(i)
        if end < self.frames:
            self._meet(start, end, place)
        return changes

    def _meet(self, start: int, end: int, place: np.ndarray) -> None:
        """The last frames of a gap lead into the first frame that is seen again."""
        weight = np.clip((np.arange(end - start) - (end - start - ARRIVE)) / ARRIVE, 0, 1)
        self.hip[start:end, :2] += (weight ** 2 * (3 - 2 * weight))[:, None] * (self.motion["hip"][end, :2] - place)
        count = min(MEET, end - start)
        for frame, share in zip(range(end - count, end), rules.between(count)):
            self.root[frame], self.body[frame] = mix(self.root[frame], self.motion["root"][end], share), mix(self.body[frame], self.motion["body"][end], share)
            self.hip[frame, 2] = self.hip[frame, 2] * (1 - share) + self.motion["hip"][end, 2] * share

    def result(self) -> dict[str, np.ndarray]:
        return {"root": self.root, "body": self.body, "hip": self.hip, "use": self.use}


def ball_path(scene: scene_file.Scene) -> np.ndarray | None:
    """Ground path (frames, 2) of the ball without gaps, None when the scene has none."""
    ball = next((e["id"] for e in scene.meta["entities"] if e["kind"] == "ball"), None)
    if ball is None or np.isnan(path := scene.path(ball)).all():
        return None
    return rules.fill_gaps(path, ~np.isnan(path[:, 0]))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scene")
    parser.add_argument("--players", type=lambda text: text.split(","))
    args = parser.parse_args(argv)
    config = scene_file.load(args.scene)
    motions = {}
    for path in sorted(config.out.glob("*/motion_seen.npz")):
        with np.load(path) as content:
            motions[path.parent.name] = dict(content)
    library = Library([piece for motion in motions.values() for piece in pieces_of(motion)])
    print(len(library.pieces), "pieces,", len(library.starts), "starts")
    ball = ball_path(scene_file.read_scene(config.scene))

    def work(player: str) -> None:
        motion = motions[player]
        with np.load(config.player_dir(player) / "obs.npz") as obs:
            filler = Filler(library, motion, obs["track"], ball)
        stretches = gaps(motion["blind"].astype(bool), motion["hip"][:, :2])
        if stretches and not len(library.starts):
            raise ValueError("nobody was read well enough to serve as example for the stretches nobody saw")
        changes = sum(filler.fill(start, end) for start, end in stretches)
        atomic_write.save_npz(config.player_dir(player) / "fill.npz", **filler.result())
        if stretches:
            off = np.linalg.norm(filler.hip[filler.use, :2] - filler.track[filler.use], axis=1)
            print(f"{player}: filled {[(int(a), int(b)) for a, b in stretches]}, {changes} changes, off the path {off.mean():.2f} m, at most {off.max():.2f} m", flush=True)
    return scene_file.for_each(args.players or motions, work)


if __name__ == "__main__":
    sys.exit(main())
