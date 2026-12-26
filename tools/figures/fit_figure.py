#!/usr/bin/env python3
"""A figure from the front and back picture of a player (LHM++), sharpened until it repeats the two pictures.

    models/lhmpp/venv/bin/python tools/figures/fit_figure.py SCENE.json --players ID,... --home models/lhmpp [--shape]

--shape runs only the network: PLAYER/network.pt holds its figure until the fit is done, and PLAYER/shape.npy the body shape, which the movement needs (solve_motion.py).
A movement, figure and ball made with another shape are deleted. Without --shape follows the fit, about six minutes per player: PLAYER/figure.npz holds everything
export_figure.py needs, without the model: standing (n, 3) and points (n, 3) places with arms down and with straight arms, covariance (n, 6), colour (n, 3), opacity (n,),
weights (n, 55) of the bones, and joints, parents, hands of the skeleton. fit.png shows the pictures beside the figure, turn.png the figure from eight sides before and
after the fit. A player whose files exist is skipped. Runs in the environment of LHM++ (docs/photoreal-models.md).
"""
import argparse
import contextlib
import functools
import math
import os
import random
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
import atomic_write  # noqa: E402
from figures import scene_file  # noqa: E402
from figures.avatar import DEVICE, WEIGHTS, Lhm, Network, draw  # noqa: E402  (before torch: it sets its environment)
import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402
from figures.cut_out import VIEWS, forget_old_shape  # noqa: E402

NETWORK_SIZE = 504, 840              # width, height of the pictures the network takes
MARGIN = 1.06                        # height of that picture in body heights
HEAD, NECK, HIPS, ARMS = 0.145, 0.13, 0.50, 0.30      # shares of the height from the top; m from the middle
COPIES = 3                           # splats that one splat of head and trunk becomes
SPECK = 0.12                         # brighter than the hair around it
POSE_STEPS, OUTLINE_STEPS, FIT_STEPS = 400, 120, 600
SLOWER_FROM = 0.7                    # share of the steps after which the fit takes small steps
RATES = {"offset": 2e-4, "opacity": 0.02, "rotation": 0.002, "scale": 0.005, "colour": 0.006}
HOLD = {"offset": 3000.0, "opacity": 0.004, "rotation": 0.5, "scale": 0.05, "colour": 0.15}      # how hard each stays where the network put it
LARGEST = 0.03                       # m
SIDE_FOCAL, SIDE_SIZE, SIDE_AWAY = 1425.0, (1400, 620), 2.3
TURNS = (0.0, 0.6, 1.2, 1.57, 2.2, 3.14, -1.57, -0.6)      # of turn.png
WHITE = torch.ones(3)


# ---------------------------------------------------------------- pictures

@dataclass
class Photo:
    """One picture, and how the player stands in it: x right, y down, z away from the camera."""

    colour: torch.Tensor                    # (h, w, 3) 0 to 1
    alpha: torch.Tensor                     # (h, w)
    focal: float
    pose: dict[str, torch.Tensor]           # turn (6,), body (21, 3), place (3,), hands (2, 15, 3)
    start: torch.Tensor                     # body when the outline is fitted
    places: torch.Tensor = field(default=None)       # (n, 3) of the splats in the fixed pose
    map: torch.Tensor = field(default=None)          # (n, 3, 3)
    turned: torch.Tensor = field(default=None)       # (n, 4) the same as a quaternion
    middle: torch.Tensor = field(default=None)       # (3,) of the body

    def on(self, ground: torch.Tensor) -> torch.Tensor:
        return self.colour * self.alpha[..., None] + ground * (1 - self.alpha[..., None])


def cut_picture(folder: Path, view: str) -> np.ndarray:
    """RGBA (h, w, 4) 0 to 1."""
    picture = cv2.imread(str(folder / f"cut_{view}.png"), cv2.IMREAD_UNCHANGED)
    if picture is None:
        raise OSError(f"cut_{view}.png is missing, run cut_out.py")
    return cv2.cvtColor(picture, cv2.COLOR_BGRA2RGBA) / 255


def for_network(picture: np.ndarray) -> np.ndarray:
    """The person in the middle of a white picture of NETWORK_SIZE."""
    rows, columns = np.nonzero(picture[..., 3] > 0.5)
    height = (rows.max() - rows.min()) * MARGIN
    width = height * NETWORK_SIZE[0] / NETWORK_SIZE[1]
    left, top = round(width / 2 - (columns.min() + columns.max()) / 2), round(height / 2 - (rows.min() + rows.max()) / 2)
    white = picture[..., :3] * picture[..., 3:] + 1 - picture[..., 3:]
    moved = cv2.warpAffine(white, np.float32([[1, 0, left], [0, 1, top]]), (round(width), round(height)), borderValue=(1, 1, 1))
    return cv2.resize(moved, NETWORK_SIZE, interpolation=cv2.INTER_AREA).clip(0, 1)


# ---------------------------------------------------------------- what is improved before the fit

def height_shares(standing: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    """Which splats belong to the head and which to the trunk."""
    y = standing[:, 1]
    top, tall = y.max(), y.max() - y.min()
    return y > top - HEAD * tall, (y < top - NECK * tall) & (y > top - HIPS * tall) & (standing[:, 0].abs() < ARMS)


def without_specks(standing: torch.Tensor, colour: torch.Tensor, head: torch.Tensor) -> torch.Tensor:
    """Single bright splats in the hair get the colour of their neighbourhood."""
    index = head.nonzero()[:, 0]
    near = torch.cat([torch.cdist(standing[part], standing[index]).topk(25, largest=False).indices for part in index.split(4000)])
    around = colour[index][near].median(1).values
    bad = colour[index].mean(1) - around.mean(1) > SPECK
    out = colour.clone()
    out[index[bad]] = around[bad]
    return out


def finer(splats: dict[str, torch.Tensor], fine: torch.Tensor) -> tuple[dict[str, torch.Tensor], torch.Tensor]:
    """Splats with `fine` ones split into COPIES smaller ones. Returns them and the splat each one came from."""
    from pytorch3d.transforms import quaternion_to_matrix
    parents = torch.cat([torch.arange(len(fine), device=DEVICE), *[fine.nonzero()[:, 0]] * (COPIES - 1)])
    out, small = {name: value[parents].clone() for name, value in splats.items()}, fine[parents]
    shift = (quaternion_to_matrix(F.normalize(out["rotation"], dim=1)) @ (torch.randn(len(parents), 3, device=DEVICE) * out["scale"])[..., None])[..., 0]
    out["offset"][small] += 0.8 * shift[small]
    out["scale"][small] *= 0.62
    return out, parents


# ---------------------------------------------------------------- pose of the pictures

def stand(lhm: Lhm, network: Network, readings: dict, view: str, picture: np.ndarray) -> Photo:
    """The body model in the pose of the picture, from the body readings (photo_pose.py). Size and distance in the picture are free."""
    import smplx
    from pytorch3d.transforms import axis_angle_to_matrix, matrix_to_rotation_6d
    from figures.solve_motion import IN_PICTURE, JOINT, POINTS
    model = smplx.create(str(WEIGHTS / "human_model_files"), "smplx", gender="neutral", use_pca=False, num_betas=10, flat_hand_mean=True).to(DEVICE)
    wanted = torch.tensor(readings[f"{view}_kp3d"] + readings[f"{view}_cam_t"], device=DEVICE).float()
    trust = torch.tensor([1.0 if seen else 0.15 for seen in IN_PICTURE], device=DEVICE)
    facing = torch.tensor([math.pi, 0, 0] if view == "front" else [0, 0, math.pi], device=DEVICE)      # upright, towards or away from the camera
    turn, body = matrix_to_rotation_6d(axis_angle_to_matrix(facing)).requires_grad_(), torch.zeros(21, 3, device=DEVICE, requires_grad=True)
    place, size = wanted[[9, 10]].mean(0).clone().requires_grad_(), torch.zeros(1, device=DEVICE, requires_grad=True)
    optimizer = torch.optim.Adam([{"params": [turn, body], "lr": 0.03}, {"params": [place], "lr": 0.02}, {"params": [size], "lr": 0.01}])
    for _ in range(POSE_STEPS):
        joints = model(global_orient=vector(turn)[None], body_pose=body.reshape(1, -1), betas=network.betas).joints[0][list(JOINT.values())] + place
        error = joints - wanted[POINTS] * torch.exp(size)
        loss = 20 * (trust * (error ** 2).sum(1)).sum() + 0.003 * (body ** 2).sum() + 0.03 * (body[[2, 5, 8, 12, 13]] ** 2).sum()
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
    print(f"  {view}: joints {error.norm(dim=1).mean().item() * 100:.1f} cm from the reading")
    pose = {"turn": turn, "body": body, "place": place, "hands": lhm.hands.clone()}
    image = torch.tensor(picture, device=DEVICE).float()
    return Photo(image[..., :3], image[..., 3], float(readings[f"{view}_focal"]), {name: value.detach().requires_grad_() for name, value in pose.items()},
                 body.detach().clone())


def vector(turn: torch.Tensor) -> torch.Tensor:
    from pytorch3d.transforms import matrix_to_axis_angle, rotation_6d_to_matrix
    return matrix_to_axis_angle(rotation_6d_to_matrix(turn))


class Fit:
    """The splats of one player against their pictures."""

    def __init__(self, lhm: Lhm, network: Network, splats: dict[str, torch.Tensor], query: torch.Tensor, photos: list[Photo]) -> None:
        self.lhm, self.network, self.first, self.query, self.photos = lhm, network, splats, query, photos
        self.white = WHITE.to(DEVICE)

    def outline(self) -> None:
        """Moves the poses until the outlines fit, then fixes them: from here on a pose is one map per splat."""
        from pytorch3d.transforms import matrix_to_quaternion, quaternion_multiply
        poses = [photo.pose for photo in self.photos]
        optimizer = torch.optim.Adam([{"params": [pose[name] for pose in poses for name in ("turn", "body", "hands")], "lr": 0.004},
                                      {"params": [pose["place"] for pose in poses], "lr": 0.003}])
        for _ in range(OUTLINE_STEPS):
            loss = 0
            for photo in self.photos:
                places, moved = self._posed(photo)
                turned = quaternion_multiply(F.normalize(matrix_to_quaternion(moved), dim=1), self.first["rotation"])
                picture, coverage = draw(places, turned, self.first, photo.focal, photo.alpha.shape, self.white)
                loss = (loss + 4 * (coverage - photo.alpha).abs().mean() + 2 * (picture - photo.on(self.white)).abs().mean()
                        + 0.002 * ((photo.pose["body"] - photo.start) ** 2).sum())
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
        print(f"  outline {loss.item():.3f}")
        with torch.no_grad():
            for photo in self.photos:
                places, moved = self._posed(photo)
                photo.places, photo.map, photo.turned = places.clone(), moved.clone(), F.normalize(matrix_to_quaternion(moved), dim=1)
                order = places.sort(dim=0).values
                photo.middle = (order[int(0.001 * len(order))] + order[int(0.999 * len(order))]) / 2

    def _posed(self, photo: Photo) -> tuple[torch.Tensor, torch.Tensor]:
        pose = photo.pose
        return self.lhm.posed(self.first, self.query, self.network.regions, self.lhm.pose(self.network, vector(pose["turn"]), pose["body"], pose["place"], pose["hands"]))

    def view(self, splats: dict[str, torch.Tensor], photo: Photo, ground: torch.Tensor, turn: float | None = None) -> tuple[torch.Tensor, torch.Tensor]:
        """Picture and coverage as in the photo, or turned by `turn` about the upright axis before a camera of its own."""
        from pytorch3d.transforms import axis_angle_to_matrix, matrix_to_quaternion, quaternion_multiply
        places = photo.places + (photo.map @ (splats["offset"] - self.first["offset"])[..., None])[..., 0]
        rotation = quaternion_multiply(photo.turned, splats["rotation"])
        if turn is None:
            return draw(places, rotation, splats, photo.focal, photo.alpha.shape, ground)
        around = axis_angle_to_matrix(torch.tensor([0, turn, 0], device=DEVICE).float())
        places = (places - photo.middle) @ around.T + torch.tensor([0, 0, SIDE_AWAY], device=DEVICE)
        return draw(places, quaternion_multiply(matrix_to_quaternion(around)[None], rotation), splats, SIDE_FOCAL, SIDE_SIZE, ground)

    def _splats(self) -> dict[str, torch.Tensor]:
        free = self.free
        return {"offset": free["offset"], "opacity": free["opacity"].sigmoid(), "rotation": F.normalize(free["rotation"], dim=1), "scale": free["scale"].exp().clamp(max=LARGEST),
                "colour": free["colour"].clamp(0, 1)}

    def _loss(self, step: int) -> tuple[torch.Tensor, float]:
        ground, now, loss = torch.rand(3, device=DEVICE), self._splats(), 0
        for photo in self.photos:
            wanted = photo.on(ground)
            picture, coverage = self.view(now, photo, ground)
            loss = loss + 8 * (picture - wanted).abs().mean() + 2 * (1 - likeness(picture, wanted)) + 2 * (coverage - photo.alpha).abs().mean()
        on_photos = loss.item()
        for middle in (math.pi / 2, -math.pi / 2):             # the sides, which no picture shows, stay as the network made them
            photo, turn = self.photos[step % 2], middle + random.uniform(-0.75, 0.75)
            with torch.no_grad():
                wanted, alpha = self.view(self.start, photo, ground, turn)
            picture, coverage = self.view(now, photo, ground, turn)
            weight = 1 - abs(abs(turn) - math.pi / 2) / 1.1
            loss = loss + weight * (6 * (picture - wanted).abs().mean() + 1 - likeness(picture, wanted)) + 8 * (coverage - alpha).abs().mean()
        for name, value in self.free.items():
            change = (value - self.held[name]) ** 2
            loss = loss + HOLD[name] * (change.sum(1) if name == "offset" else change).mean()
        too_large = F.relu(self.free["scale"] - self.held["scale"] - math.log(1.25)) ** 2
        return loss + 20 * too_large.mean(), on_photos

    def run(self) -> dict[str, torch.Tensor]:
        """The splats after the fit."""
        first = self.first
        self.free = {"offset": first["offset"].clone(), "opacity": torch.logit(first["opacity"].clamp(0.001, 0.999)), "rotation": first["rotation"].clone(),
                     "scale": first["scale"].clamp(min=1e-5).log(), "colour": first["colour"].clone()}
        self.held = {name: value.clone() for name, value in self.free.items()}
        self.start = {name: value.clone() for name, value in self._splats().items()}
        for value in self.free.values():
            value.requires_grad_()
        self._loss(0)[0].backward()          # splats that no view shows have next to no gradient: a floor under the step of Adam keeps them still
        floor = {name: max(value.grad.abs().flatten()[::7].quantile(0.8).item(), 1e-12) for name, value in self.free.items()}
        optimizer = torch.optim.Adam([{"params": [value], "lr": RATES[name], "eps": floor[name]} for name, value in self.free.items()])
        for step in range(FIT_STEPS):
            if step == int(FIT_STEPS * SLOWER_FROM):
                for group in optimizer.param_groups:
                    group["lr"] *= 0.25
            loss, on_photos = self._loss(step)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            if step % 100 == 0 or step == FIT_STEPS - 1:
                print(f"  step {step}: {on_photos:.3f} on the pictures", flush=True)
        return {name: value.detach() for name, value in self._splats().items()}


@functools.cache
def bell() -> torch.Tensor:
    weights = torch.exp(-(torch.arange(11, device=DEVICE).float() - 5) ** 2 / 4.5)
    return torch.outer(weights, weights)[None, None] / weights.sum() ** 2


def likeness(a: torch.Tensor, b: torch.Tensor) -> torch.Tensor:
    """Structural similarity (SSIM) of two pictures (h, w, 3), 1 when they are equal. As a convolution: the gradient of avg_pool2d came out wrong here."""

    def mean(x: torch.Tensor) -> torch.Tensor:
        return F.conv2d(x, bell(), padding=5)
    a, b = a.permute(2, 0, 1)[:, None], b.permute(2, 0, 1)[:, None]
    ma, mb = mean(a), mean(b)
    upper = (2 * ma * mb + 1e-4) * (2 * (mean(a * b) - ma * mb) + 9e-4)
    return (upper / ((ma ** 2 + mb ** 2 + 1e-4) * (mean(a * a) - ma ** 2 + mean(b * b) - mb ** 2 + 9e-4))).mean()


def without_grey_flecks(query: torch.Tensor, colour: torch.Tensor) -> torch.Tensor:
    """Grey flecks of the cut-out and of highlights in dark hair: only where they are far lighter than this player's own hair."""
    cap, light = query[:, 1] > query[:, 1].max() - 0.11, colour.mean(1)
    hair = float(light[cap].median())
    limit = max(0.2, hair + 0.12)
    if hair >= 0.3:
        return colour
    fleck = cap & (colour.max(1).values - colour.min(1).values < 0.12) & (light > limit)
    factor = torch.where(fleck, (hair + 0.04 + 0.35 * (light - limit)) / light.clamp(min=1e-3), torch.ones_like(light))
    return colour * factor[:, None]


# ---------------------------------------------------------------- one player

def picture_row(path: Path, pictures: list[torch.Tensor], columns: int, scale: float = 1.0) -> None:
    rows = [torch.cat(pictures[i:i + columns], 1) for i in range(0, len(pictures), columns)]
    image = (torch.cat(rows).clamp(0, 1).cpu().numpy() * 255).astype(np.uint8)
    cv2.imwrite(str(path), cv2.resize(image[..., ::-1], None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA))


def run_network(lhm: Lhm, folder: Path) -> Network:
    return lhm.network(*(for_network(cut_picture(folder, view)) for view in VIEWS))


def network_before_fit(lhm: Lhm, folder: Path) -> Network:
    """For a figure that is fitted again after network.pt was deleted. The model and the fit together do not fit on 8 GB."""
    try:
        return run_network(lhm, folder)
    finally:                                      # also after a failure: the next player needs the memory
        lhm.model.to("cpu")
        lhm.renderer.to(DEVICE)
        torch.cuda.empty_cache()


def make_network(lhm: Lhm, folder: Path) -> None:
    """Writes network.pt and shape.npy."""
    network = run_network(lhm, folder)
    with contextlib.suppress(FileNotFoundError):
        (folder / "shape.npy").unlink()           # last file of this step: it tells that the others are complete
    atomic_write.atomic_write(folder / "network.pt", lambda file: torch.save(vars(network), file))
    forget_old_shape(folder)
    atomic_write.atomic_write(folder / "shape.npy", lambda file: np.save(file, network.betas.cpu().numpy()))


def fit_player(lhm: Lhm, folder: Path) -> None:
    """Writes figure.npz, fit.png and turn.png."""
    torch.manual_seed(0)
    random.seed(0)
    kept = folder / "network.pt"
    network = Network(**torch.load(kept, map_location=DEVICE)) if kept.exists() else network_before_fit(lhm, folder)
    count, standing = len(network.query), network.query + network.splats["offset"]
    head, trunk = height_shares(standing)
    network.splats["colour"] = without_specks(standing, network.splats["colour"], head)
    splats, parents = finer(network.splats, head | trunk)
    query = network.query[parents]
    with np.load(folder / "photo_pose.npz") as content:
        readings = dict(content)
    photos = [stand(lhm, network, readings, view, cut_picture(folder, view)) for view in VIEWS]
    with lhm.split(parents, count):
        fit = Fit(lhm, network, splats, query, photos)
        fit.outline()
        result = fit.run()
        result["colour"] = without_grey_flecks(query, result["colour"])
        with torch.no_grad():
            picture_row(folder / "fit.png", [p for photo in photos for p in (photo.on(fit.white), fit.view(result, photo, fit.white)[0])], 4)
            picture_row(folder / "turn.png", [fit.view(s, photos[0], fit.white, turn)[0] for s in (fit.start, result) for turn in TURNS], len(TURNS), 0.5)
            rest = lhm.at_rest(result, query, network)
    rest["covariance"] = rest["covariance"][:, [0, 0, 0, 1, 1, 2], [0, 1, 2, 1, 2, 2]]
    arrays = {name: value.cpu().numpy() for name, value in {**rest, "colour": result["colour"], "opacity": result["opacity"][:, 0]}.items()}
    arrays["weights"] = arrays["weights"].astype(np.float16)
    atomic_write.save_npz(folder / "figure.npz", **arrays)
    kept.unlink(missing_ok=True)                 # half a gigabyte that nobody needs any more


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scene")
    parser.add_argument("--players", required=True, type=lambda text: text.split(","))
    parser.add_argument("--home", default="models/lhmpp", help="folder with src/ (LHM++ and its weights)")
    parser.add_argument("--shape", action="store_true", help="only the network and the body shape")
    args = parser.parse_args(argv)
    config, output = scene_file.load(args.scene), "shape.npy" if args.shape else "figure.npz"
    folders = {player: config.player_dir(player).resolve() for player in args.players}
    todo = [player for player, folder in folders.items() if not (folder / output).exists()]
    if not todo:
        return 0
    os.chdir(Path(args.home) / "src")            # LHM++ looks for its files from here
    lhm = Lhm()
    if not args.shape:
        lhm.renderer.to(DEVICE)

    def work(player: str) -> None:
        start = time.time()
        print(player, flush=True)
        (make_network if args.shape else fit_player)(lhm, folders[player])
        print(f"  {time.time() - start:.0f} s, {torch.cuda.max_memory_allocated() / 1e9:.1f} GB", flush=True)
        torch.cuda.empty_cache()
    return scene_file.for_each(todo, work)


if __name__ == "__main__":
    sys.exit(main())
