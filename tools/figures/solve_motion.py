#!/usr/bin/env python3
"""The whole movement of a player in one solve: the body model SMPL-X on the pitch, against the readings, the camera of the view, learned movement and the ground.

    models/gvhmr/venv/bin/python tools/figures/solve_motion.py SCENE.json --players ID,... --home models/gvhmr [--filled]

Runs in the environment of GVHMR, which brings SMPL-X along (docs/photoreal-models.md). Its pieces of work are too small for a GPU: every player gets one core. The
first run writes PLAYER/motion_seen.npz. fill_motion.py then says how a player moves where nobody sees them, and --filled solves those players again from there and
writes PLAYER/motion.npz. Both files, per scene frame: root and body (21) rotation vectors in pitch axes, hip (3) place of the hip centre in m, joints (22, 3), sole (4,
3) heel and toe left and right, low height of the lowest point of the body, seen, qual trust in the reading 0-1, blind out of sight, error of the picture in units of
observations.py (NaN where nothing was read); hip0 (3) hip centre of the unmoved model and scale, so that model * scale + hip - scale * hip0 lies on the pitch. A player
whose file exists is skipped. The rules without the body model: motion_rules.py.
"""
import argparse
import multiprocessing
import os
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import smplx
import torch
from pytorch3d.transforms import axis_angle_to_matrix, matrix_to_axis_angle, matrix_to_rotation_6d, rotation_6d_to_matrix

sys.path.insert(0, str(Path(__file__).parent.parent))
import atomic_write  # noqa: E402
import body_pose as bp  # noqa: E402
from figures import motion_rules as rules, scene_file  # noqa: E402
from figures.body_points import Body, JOINTS  # noqa: E402

FPS = rules.FPS
WORKERS = max(1, (os.cpu_count() or 2) // 2)       # players solved at the same time; the rest of the computer stays usable
# MHR70 point -> SMPL-X joint (eyes are 1 and 2 in MHR70). From SKIN_JOINT on they are points of the skin.
JOINT = {bp.NOSE: 55, 1: 57, 2: 56, bp.L_EAR: 59, bp.R_EAR: 58, bp.L_SHOULDER: 16, bp.R_SHOULDER: 17, bp.L_ELBOW: 18, bp.R_ELBOW: 19, bp.L_KNEE: 4, bp.R_KNEE: 5,
         bp.L_ANKLE: 7, bp.R_ANKLE: 8, bp.L_BIG_TOE: 60, bp.L_SMALL_TOE: 61, bp.L_HEEL: 62, bp.R_BIG_TOE: 63, bp.R_SMALL_TOE: 64, bp.R_HEEL: 65, bp.R_WRIST: 21,
         bp.L_WRIST: 20, bp.L_HIP: 1, bp.R_HIP: 2, bp.NECK: 12}
POINTS = list(JOINT)
IN_PICTURE = [p not in (bp.L_HIP, bp.R_HIP, bp.NECK) for p in POINTS]       # hips and neck lie elsewhere in the two body models
SKIN_JOINT = 55
SOLES = [8846, 5770, 8634, 8463]        # vertices: left heel, left toe, right heel, right toe
# joints that stay above the grass, and how far the surface of the body lies from each (m)
SURFACE = {1: 0.11, 2: 0.11, 4: 0.055, 5: 0.055, 6: 0.12, 12: 0.07, 15: 0.10, 18: 0.045, 19: 0.045, 20: 0.035, 21: 0.035}
TRUNK = [3, 6, 9, 12, 15, 16, 17]
NECK, HEAD = 12, 15
PUSH = 20.0                             # m/s^2: the whole body is not pushed along the ground harder than this
HIP_HEIGHT = 0.93                       # m: where the solve starts
# body_pose holds the joints 1 to 21, so joint n is entry n - 1
KNEE_TURN, L_ELBOW_TURN, R_ELBOW_TURN, NECK_TURN, HEAD_TURN = [3, 4], 17, 18, 11, 14
ELBOW_TURN = [L_ELBOW_TURN, R_ELBOW_TURN]
TURNS = JOINTS - 1

# weights per joint: how closely the learned pose is followed, how calmly a joint turns, and the acceleration (m/s^2) that is still normal for it
FOLLOW = (3.0, {8.0: (0, 1, 3, 4), 6.0: (15, 16, 17, 18), 1.0: (19, 20), 1.5: (6, 7, 9, 10)})
CALM = (1.0, {0.12: (0, 1, 3, 4, 6, 7, 9, 10), 0.3: (15, 16, 17, 18)})
ACCELERATION = (12.0, {35.0: (4, 5), 80.0: (7, 8, 10, 11), 30.0: (18, 19), 45.0: (20, 21)})     # a foot stops hard, the trunk moves calmly

# (iterations, learning rate, weight against gliding) of the rounds after the first, each with the standing feet found anew
ROUNDS = ((120, 0.015, 0.6), (120, 0.012, 1.2), (120, 0.01, 2.0), (220, 0.008, 3.0))


def spread(rule: tuple[float, dict], count: int) -> torch.Tensor:
    """One weight per joint from (default, {weight: joints})."""
    default, special = rule
    out = torch.full((count,), default)
    for value, joints in special.items():
        out[list(joints)] = value
    return out


def tensor(values) -> torch.Tensor:
    return torch.tensor(np.asarray(values)).float()


def robust(error: torch.Tensor, limit: float) -> torch.Tensor:
    """Squared error that stops growing at `limit` squared: a swapped limb does not pull."""
    return limit ** 2 * (1 - torch.exp(-error / limit ** 2))


def squared(values: torch.Tensor) -> torch.Tensor:
    return (values ** 2).sum(-1)


def turn6(vectors: torch.Tensor) -> torch.Tensor:
    return matrix_to_rotation_6d(axis_angle_to_matrix(vectors))


def load_model(home: Path) -> torch.nn.Module:
    folder = home / "src/inputs/checkpoints/body_models"
    return smplx.create(str(folder), "smplx", gender="neutral", use_pca=False, num_betas=10, flat_hand_mean=True)


class Solver:
    """One player. The unknowns are the turn of the root, the pose, the place of the hip and the size of the body."""

    def __init__(self, model: torch.nn.Module, obs: dict, learned: dict, betas: np.ndarray, first: dict | None = None, fill: dict | None = None) -> None:
        """obs: obs.npz, learned: learned.npz, first and fill: motion_seen.npz and fill.npz when solved again."""
        self.frames = frames = len(obs["track"])
        on_skin = model.vertex_joint_selector.extra_joints_idxs.tolist()
        read = [on_skin[joint - SKIN_JOINT] for joint in JOINT.values() if joint >= SKIN_JOINT]
        self.model = Body(model, tensor(betas).reshape(1, -1)[:, :10], [*SOLES, *read])
        # places of the points to compare with the readings among the joints, the soles and the other points of the skin
        behind = iter(range(JOINTS + len(SOLES), JOINTS + len(SOLES) + len(read)))
        self.compared = [joint if joint < SKIN_JOINT else next(behind) for joint in JOINT.values()]
        self.camera = {name: tensor(obs[name]) for name in "WCK"}
        self._read(obs, "root" in learned, first, fill)
        self._start(learned, first, fill)

    def _read(self, obs: dict, has_learned: bool, first: dict | None, fill: dict | None) -> None:
        """What is known: points around the hip, points in the picture, the path, and how far each is trusted."""
        points, scene_pose = rules.straighten(obs["rel"])[:, POINTS], obs["syn"][:, POINTS]
        self.seen = ~np.isnan(points[:, 0, 0])
        in_scene = ~np.isnan(obs["syn"][:, bp.L_SHOULDER, 0])
        self.filled = fill["use"] if fill else np.zeros(self.frames, bool)
        blind = rules.out_of_sight(self.seen) & (in_scene | has_learned)
        self.quality = np.where(self.seen & ~self.filled, np.clip(1.2 - np.nan_to_num(obs["occluded"]), 0.3, 1), 0)
        self.points = tensor(rules.fill_gaps(points, self.seen) if self.seen.any() else np.nan_to_num(scene_pose))
        self.pixels = tensor(np.nan_to_num(obs["k2"][:, POINTS]))
        known = np.where(blind[:, None], ~np.isnan(scene_pose).any(axis=2), True) & ~self.filled[:, None]
        self.blind = blind | self.filled
        importance = [0.1 if p in (bp.L_HIP, bp.R_HIP) else 0.3 if p == bp.NECK else 1.0 for p in POINTS]
        self.weight3 = tensor(np.where(self.blind, 0.8, self.quality)[:, None] * known * importance)
        self.weight2 = tensor(self.quality[:, None] * IN_PICTURE)
        path = first["hip"][:, :2].copy() if first else rules.fill_gaps(obs["track"], ~np.isnan(obs["track"][:, 0]))
        height = first["hip"][:, 2:].copy() if first else np.full((self.frames, 1), HIP_HEIGHT)
        if fill:
            path[self.filled], height[self.filled] = fill["hip"][self.filled, :2], fill["hip"][self.filled, 2:]
        self.path, self.height = tensor(path), tensor(height)
        # out of sight the learned pose is only a guess; the movement of a filled stretch is a better one
        self.follow = tensor(np.where(self.blind & in_scene, 0.08 if has_learned else 0.02, 1.0) * np.where(self.filled, 2.0, 1.0))
        self.in_fill = tensor(self.filled)

    def _start(self, learned: dict, first: dict | None, fill: dict | None) -> None:
        if "root" in learned:
            body, root = learned["body"].copy(), learned["root"].copy()
        else:                                                      # upright as the hips and shoulders say, arms down
            body, root = np.zeros((self.frames, TURNS, 3)), self._upright()
            body[:, L_ELBOW_TURN, 1], body[:, R_ELBOW_TURN, 1], body[:, KNEE_TURN, 0] = -0.7, 0.7, 0.3
        if fill:
            body[self.filled], root[self.filled] = fill["body"][self.filled], fill["root"][self.filled]
        self.learned_body, self.learned_root = axis_angle_to_matrix(tensor(body)), axis_angle_to_matrix(tensor(root))
        if first:
            use = self.filled
            body, root = np.where(use[:, None, None], body, first["body"]), np.where(use[:, None], root, first["root"])
        self.root = turn6(tensor(root)).requires_grad_()
        self.body = tensor(body).requires_grad_()
        self.place = torch.cat([self.path, self.height], 1).requires_grad_()
        self.size = torch.zeros(1, requires_grad=True)
        self.reading_size = torch.zeros(1, requires_grad=True)
        self.follow_joint, self.calm, self.acceleration = spread(FOLLOW, TURNS), spread(CALM, TURNS), spread(ACCELERATION, JOINTS)

    def _upright(self) -> np.ndarray:
        left, right = POINTS.index(bp.L_SHOULDER), POINTS.index(bp.R_SHOULDER)
        aside = torch.nn.functional.normalize(self.points[:, left] - self.points[:, right], dim=1)
        up = (self.points[:, left] + self.points[:, right]) / 2
        up = torch.nn.functional.normalize(up - (up * aside).sum(1, keepdim=True) * aside, dim=1)
        return matrix_to_axis_angle(torch.stack([aside, up, torch.cross(aside, up, dim=1)], -1)).numpy()

    def pose(self) -> tuple[torch.Tensor, ...]:
        """Points to compare with the readings, soles and joints on the pitch, and the hip centre of the unmoved model."""
        joints, skin = self.model(rotation_6d_to_matrix(self.root), self.body)
        hip = (joints[:, 1:2] + joints[:, 2:3]) / 2
        placed = (torch.cat([joints, skin], 1) - hip) * torch.exp(self.size) + self.place[:, None]
        return placed[:, self.compared], placed[:, JOINTS:JOINTS + len(SOLES)], placed[:, :JOINTS], hip

    def project(self, points: torch.Tensor) -> torch.Tensor:
        local = (points - self.camera["C"][:, None]) @ self.camera["W"].transpose(1, 2)
        return local[..., :2] / local[..., 2:] * self.camera["K"][:, None, :2] + self.camera["K"][:, None, 2:]

    @staticmethod
    def surface_height(joints: torch.Tensor) -> torch.Tensor:
        """Height (frames, parts) of the lower surface of knees, hips, trunk, arms and head."""
        return joints[:, list(SURFACE), 2] - tensor(list(SURFACE.values()))

    # ------------------------------------------------------------ what makes a movement wrong

    def _readings(self, points: torch.Tensor, limit: float) -> torch.Tensor:
        """Across the view a reading is good to 5 cm, along it to 30 cm. In the picture to 2.5 units."""
        error = points - self.place[:, None] - self.points * torch.exp(self.reading_size)
        ray = self.place.detach() - self.camera["C"]
        depth = (error * (ray / ray.norm(dim=1, keepdim=True))[:, None]).sum(-1) ** 2
        in_space = (self.weight3 * robust((squared(error) - depth) / 0.05 ** 2 + depth / 0.30 ** 2, limit)).sum(-1).mean()
        return in_space + (self.weight2 * robust(squared(self.project(points) - self.pixels) / 2.5 ** 2, 4.0)).sum(-1).mean()

    def _restless(self, joints: torch.Tensor) -> torch.Tensor:
        acceleration = (joints[2:] - 2 * joints[1:-1] + joints[:-2]) * FPS ** 2 / self.acceleration[None, :, None]
        turning = self.body[2:] - 2 * self.body[1:-1] + self.body[:-2]
        push = torch.nn.functional.relu(((self.place[2:] - 2 * self.place[1:-1] + self.place[:-2])[:, :2] * FPS ** 2).norm(dim=1) / PUSH - 1)
        pushed = torch.nn.functional.huber_loss(push, torch.zeros_like(push), delta=1.0)        # not robust: nobody is suddenly somewhere else
        return 3 * robust(squared(acceleration), 4.0).mean() + 30 * (squared(turning) * self.calm).sum(1).mean() + 40 * pushed

    def _unlike_people(self, joints: torch.Tensor) -> torch.Tensor:
        """Far from the learned pose, or against the joints: elbows and knees bend one way only, hardly sideways and with little twist."""
        body, relu = self.body, torch.relu
        pose = (((axis_angle_to_matrix(body) - self.learned_body) ** 2).sum((-1, -2)) * self.follow_joint).sum(1)
        root = ((rotation_6d_to_matrix(self.root) - self.learned_root) ** 2).sum((-1, -2))
        loss = ((pose + 10 * root) * self.follow).mean()
        elbow, knee = torch.stack([-body[:, L_ELBOW_TURN, 1], body[:, R_ELBOW_TURN, 1]], 1), body[:, KNEE_TURN, 0]
        loss = loss + 60 * (squared(relu(0.08 - elbow)) + squared(relu(elbow - 2.5)) + squared(relu(0.03 - knee))).mean()
        loss = loss + 6 * squared(body[:, ELBOW_TURN, 2]).mean() + 6 * (body[:, KNEE_TURN, 1:] ** 2).sum((1, 2)).mean()
        loss = loss + 4 * squared(relu(body[:, ELBOW_TURN, 0].abs() - 0.9)).mean()
        loss = loss + 12 * (relu(body[:, NECK_TURN, 0].abs() - 0.08) ** 2).mean() + 8 * (relu(body[:, HEAD_TURN, 0].abs() - 0.25) ** 2).mean()
        # the neck stands at most about 20 degrees off upright: seen from behind its lean cannot be measured
        neck = joints[:, HEAD] - joints[:, NECK]
        lean = neck[:, :2].norm(dim=-1) / neck[:, 2].clamp(min=0.02)
        return loss + 20 * (relu(lean - 0.36) ** 2).clamp(max=1).mean()

    def _off_the_ground(self, soles: torch.Tensor, joints: torch.Tensor, no_glide: float) -> torch.Tensor:
        height, surface = soles[..., 2], self.surface_height(joints)
        loss = squared(torch.relu(-height)).mean() / 0.01 ** 2 + squared(torch.relu(-surface)).mean() / 0.02 ** 2
        # within any third of a second some part of the body touches the ground, and mostly a foot is near it
        lowest = torch.cat([height, surface], 1).min(1).values
        window = -torch.nn.functional.max_pool1d(-lowest[None, None], rules.FLIGHT, 1, rules.FLIGHT // 2)[0, 0]
        loss = loss + 2 * torch.nn.functional.huber_loss(window / 0.02, torch.zeros_like(window), delta=2.0) + 0.6 * robust((lowest / 0.015) ** 2, 5.0).mean()
        # a sole close to the grass stands still, else it lifts
        speed = (soles[2:, :, :2] - soles[:-2, :, :2]) * FPS / 2
        near = torch.exp(-(height[1:-1].clamp(min=0) / 0.025) ** 2)
        return loss + no_glide * (near * robust(squared(speed) / 0.25 ** 2, 6.0)).sum(-1).mean()

    def _off_the_fill(self) -> torch.Tensor:
        aside, height = squared(self.place[:, :2] - self.path), (self.place[:, 2] - self.height[:, 0]) ** 2
        return (self.in_fill * aside).mean() / 0.10 ** 2 + (self.in_fill * height).mean() / 0.03 ** 2

    @staticmethod
    def _sliding(soles: torch.Tensor, standing: torch.Tensor) -> torch.Tensor:
        speed, both = squared((soles[1:, :, :2] - soles[:-1, :, :2]) * FPS), standing[1:] * standing[:-1]
        return 0.5 * (both * speed).sum(-1).mean() / 0.05 ** 2 + 0.5 * (standing * soles[..., 2] ** 2).sum(-1).mean() / 0.01 ** 2

    # ------------------------------------------------------------ solve

    def solve(self, iterations: int, rate: float, no_glide: float, standing: np.ndarray | None = None, limit: float = 4.0) -> None:
        optimiser = torch.optim.Adam([{"params": [self.root, self.body], "lr": rate}, {"params": [self.place], "lr": rate * 0.7},
                                      {"params": [self.size, self.reading_size], "lr": rate * 0.2}])
        on_grass = None if standing is None else tensor(standing)
        for step in range(iterations):
            if step == int(iterations * 0.7):
                for group in optimiser.param_groups:
                    group["lr"] *= 0.2
            points, soles, joints, _ = self.pose()
            loss = self._readings(points, limit) + self._restless(joints) + self._unlike_people(joints) + self._off_the_ground(soles, joints, no_glide)
            if self.filled.any():
                loss = loss + self._off_the_fill()
            if on_grass is not None:
                loss = loss + self._sliding(soles, on_grass)
            optimiser.zero_grad()
            loss.backward()
            optimiser.step()

    @torch.no_grad()
    def lowest(self) -> np.ndarray:
        _, soles, joints, _ = self.pose()
        return torch.cat([soles[..., 2], self.surface_height(joints)], 1).min(1).values.numpy()

    @torch.no_grad()
    def land(self) -> None:
        self.place[:, 2] -= tensor(np.where(self.filled, 0, rules.surplus_height(self.lowest())))

    @torch.no_grad()
    def standing(self) -> np.ndarray:
        return rules.standing_soles(self.pose()[1].numpy(), self.place.numpy()[:, :2])[0]

    @torch.no_grad()
    def take_out_jumps(self) -> None:
        ground = self.place[:, None] * tensor([1, 1, 0])        # the height counts too: nobody sinks to their knees for two frames
        trunk = (self.pose()[2] - ground)[:, TRUNK].numpy()
        for start, end in rules.jumps(trunk):
            weight = tensor(rules.between(end - start))[:, None]

            def blend(values: torch.Tensor, w: torch.Tensor) -> torch.Tensor:
                return values[start - 1] * (1 - w) + values[end] * w
            self.root[start:end], self.place[start:end] = blend(self.root, weight), blend(self.place, weight)
            pose = torch.stack([turn6(self.body[start - 1]), turn6(self.body[end])])
            self.body[start:end] = matrix_to_axis_angle(rotation_6d_to_matrix(pose[0] * (1 - weight[..., None]) + pose[1] * weight[..., None]))

    def run(self) -> dict[str, np.ndarray]:
        self.solve(150, 0.015, no_glide=0.2, limit=30.0)
        for iterations, rate, no_glide in ROUNDS:
            self.land()
            self.solve(iterations, rate, no_glide, standing=self.standing())
        self.take_out_jumps()
        self.land()
        with torch.no_grad():
            points, soles, joints, hip = self.pose()
            error = (self.project(points) - self.pixels).norm(dim=-1)[:, IN_PICTURE].mean(1)
            root, size = matrix_to_axis_angle(rotation_6d_to_matrix(self.root)), torch.exp(self.size)
        arrays = {"root": root, "body": self.body, "hip": self.place, "hip0": hip[:, 0], "joints": joints, "sole": soles, "error": error}
        found = {name: values.detach().numpy() for name, values in arrays.items()}
        found["error"][~self.seen] = np.nan
        return {**found, "scale": float(size), "low": self.lowest(), "seen": self.seen,
                "qual": self.quality, "blind": self.blind}


def read(path: Path) -> dict:
    with np.load(path) as content:
        return dict(content)


def solve_player(folder: Path, model: torch.nn.Module, filled: bool) -> str:
    """Writes motion_seen.npz, or motion.npz when `filled`. Returns what was done."""
    fill = read(folder / "fill.npz") if filled else None
    if fill is not None and not fill["use"].any():
        shutil.copyfile(folder / "motion_seen.npz", folder / "motion.tmp.npz")
        (folder / "motion.tmp.npz").replace(folder / "motion.npz")
        return "always seen"
    learned = read(folder / "learned.npz")
    shape = folder / "shape.npy"                 # body shape from the pictures of the player (fit_figure.py)
    betas = np.load(shape) if shape.exists() else learned.get("betas", np.zeros(10))
    solver = Solver(model, read(folder / "obs.npz"), learned, betas, read(folder / "motion_seen.npz") if filled else None, fill)
    result = solver.run()
    atomic_write.save_npz(folder / ("motion.npz" if filled else "motion_seen.npz"), **result)
    good = result["qual"] > 0.8
    return f"size {result['scale']:.2f}, error in the picture {np.median(result['error'][good]) if good.any() else np.nan:.1f}, unseen {int(result['blind'].sum())} frames"


def keep(model: torch.nn.Module) -> None:
    """The body model for all players this process solves."""
    global shared_model
    shared_model = model


def work(folder: Path, filled: bool) -> str:
    start = time.time()
    return f"{solve_player(folder, shared_model, filled)}, {time.time() - start:.0f} s"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scene")
    parser.add_argument("--players", required=True, type=lambda text: text.split(","))
    parser.add_argument("--home", default="models/gvhmr", help="folder with src/ (GVHMR with SMPL-X among its weights)")
    parser.add_argument("--filled", action="store_true", help="solve again with the movement of fill_motion.py")
    args = parser.parse_args(argv)
    config, output = scene_file.load(args.scene), "motion.npz" if args.filled else "motion_seen.npz"
    todo = [player for player in args.players if not (config.player_dir(player) / output).exists()]
    if not todo:
        return 0
    torch.set_num_threads(1)
    model = load_model(Path(args.home))                  # read once: the processes share its memory
    with ProcessPoolExecutor(min(len(todo), WORKERS), multiprocessing.get_context("fork"), initializer=keep, initargs=(model,)) as pool:
        lines = {player: pool.submit(work, config.player_dir(player), args.filled) for player in todo}
        return scene_file.for_each(todo, lambda player: print(f"{player}: {lines[player].result()}", flush=True))


if __name__ == "__main__":
    sys.exit(main())
