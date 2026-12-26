#!/usr/bin/env python3
"""What a player looks like in the video, to know them again in another scene and to know how long their sleeves are.

    .venv/bin/python tools/figures/traits.py SCENE.json --players ID,...

Boots, hair, face, forearms, upper arms, knees and socks are measured in the player's own view at the points of the body readings, in every third frame in which
nobody covers them. The shirt number is the sum of everything the number reader saw, not only a safe reading. traits.json: {player: {team, keeper, number, numbers,
PART: {rgb, lab, spread, n, dark}}}. Shirt and shorts are measured for colours.py, a comparison leaves them out. Tests: tests/test_figures_traits.py.
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
import atomic_write  # noqa: E402
import body_pose as bp  # noqa: E402
from figures import scene_file  # noqa: E402

EVERY = 3                 # frames
COVERED = 0.05            # share of the player that somebody else may cover
MIN_PIXELS = 6            # a part needs per frame
MIN_TRUNK = 20            # pixels: length of the trunk below which nothing is measured
DARK = 45                 # brightest channel below which cloth counts as black
READ = 0.15               # summed probability from which a number is listed

SIDES = {"boot": ((bp.L_BIG_TOE, bp.L_HEEL), (bp.R_BIG_TOE, bp.R_HEEL)), "arm": ((bp.L_ELBOW, bp.L_WRIST), (bp.R_ELBOW, bp.R_WRIST)),
         "upper": ((bp.L_ELBOW, bp.L_SHOULDER), (bp.R_ELBOW, bp.R_SHOULDER)), "sock": ((bp.L_KNEE, bp.L_ANKLE), (bp.R_KNEE, bp.R_ANKLE)),
         "knee": ((bp.L_KNEE, bp.L_ANKLE), (bp.R_KNEE, bp.R_ANKLE))}
# half width in trunk lengths, start and end along the segment
TUBES = {"boot": (0.05, 0.1, 0.8), "arm": (0.035, 0.25, 0.75), "upper": (0.04, 0.05, 0.3), "sock": (0.045, 0.4, 0.8), "knee": (0.05, -0.08, 0.12)}


def tube(image: np.ndarray, a: np.ndarray, b: np.ndarray, radius: float, start: float, end: float) -> np.ndarray:
    """Pixels (n, 3) along the segment a -> b between the shares start and end."""
    if not np.isfinite([*a, *b]).all():
        return image[:0, 0]
    mask = np.zeros(image.shape[:2], np.uint8)
    p, q = (tuple(int(round(v)) for v in a + (b - a) * share) for share in (start, end))
    cv2.line(mask, p, q, 1, max(1, int(round(2 * radius))))
    return image[mask > 0]


def without_grass(pixels: np.ndarray) -> np.ndarray:
    p = pixels.astype(float)
    return pixels[~((p[:, 1] > p[:, 0] * 1.15) & (p[:, 1] > p[:, 2] * 1.25))]


def to_lab(rgb) -> np.ndarray:
    """RGB values 0 to 255 (n, 3) in Lab."""
    return cv2.cvtColor(np.asarray(rgb, np.float32).reshape(1, -1, 3) / 255, cv2.COLOR_RGB2LAB)[0]


def trunk_middle(image: np.ndarray, points: np.ndarray) -> np.ndarray:
    """Pixels (n, 3) of the middle of chest and belly."""
    corners = points[[bp.L_SHOULDER, bp.R_SHOULDER, bp.R_HIP, bp.L_HIP]]
    centre, mask = corners.mean(axis=0), np.zeros(image.shape[:2], np.uint8)
    cv2.fillConvexPoly(mask, np.round(centre + (corners - centre) * 0.6).astype(np.int32), 1)
    return image[mask > 0]


def body_parts(image: np.ndarray, points: np.ndarray) -> list[tuple[str, np.ndarray]]:
    """(part, its pixels) of one person in an RGB picture; both sides of the body one after the other. points: MHR70 (70, 2) in pixels."""
    trunk = np.linalg.norm(points[[bp.L_SHOULDER, bp.R_SHOULDER]].mean(axis=0) - points[[bp.L_HIP, bp.R_HIP]].mean(axis=0))
    if not np.isfinite(trunk) or trunk < MIN_TRUNK:
        return []
    out = []
    for part, sides in SIDES.items():
        width, start, end = TUBES[part]
        for a, b in sides:
            pixels = tube(image, points[a], points[b], trunk * width, start, end)
            out.append((part, without_grass(pixels) if part == "boot" else pixels))
    out += [("shirt", trunk_middle(image, points)), ("shorts", tube(image, points[bp.L_HIP], points[bp.L_KNEE], trunk * 0.07, 0.36, 0.4)),
            ("shorts", tube(image, points[bp.R_HIP], points[bp.R_KNEE], trunk * 0.07, 0.36, 0.4))]
    ears = points[[bp.L_EAR, bp.R_EAR]].mean(axis=0)
    up = (ears - points[bp.NECK]) / (np.linalg.norm(ears - points[bp.NECK]) + 1e-6)
    out.append(("hair", without_grass(tube(image, ears + up * trunk * 0.18, ears + up * trunk * 0.24, trunk * 0.07, 0, 1))))
    out.append(("face", without_grass(tube(image, points[bp.NOSE], ears, trunk * 0.06, 0.2, 0.3))))
    return out


def faces_camera(rel: np.ndarray, track: np.ndarray, camera: np.ndarray) -> bool:
    """Whether the nose points towards the camera. rel (70, 3), track (2,), camera (3,)."""
    nose = rel[bp.NOSE] - rel[[bp.L_EAR, bp.R_EAR]].mean(axis=0)
    return bool(nose @ (camera - np.array([*track, 1.6])) > 0)


def summary(colours: np.ndarray) -> dict:
    """The colour of a part over the frames (n, 3 RGB)."""
    lab = to_lab(colours)
    middle = np.median(lab, axis=0)
    return {"rgb": np.median(colours, axis=0).round(1).tolist(), "lab": middle.round(2).tolist(),
            "spread": np.median(np.abs(lab - middle), axis=0).round(2).tolist(), "n": len(colours), "dark": float((colours.max(axis=1) < DARK).mean())}


def measure(folder: Path) -> dict[str, dict]:
    """{part: summary} from the player's view and observations in `folder`."""
    with np.load(folder / "obs.npz") as file:
        obs = {name: file[name] for name in ("occluded", "k2", "rel", "track", "C", "view_scale", "view_frame")}
    colours: dict[str, list] = {}
    for f in range(0, len(obs["occluded"]), EVERY):
        if not obs["occluded"][f] <= COVERED:      # also when nothing was read
            continue
        image = cv2.imread(str(folder / "view" / f"{int(obs['view_frame'][f]):04d}.jpg"))
        if image is None:
            continue
        front = faces_camera(obs["rel"][f], obs["track"][f], obs["C"][f])
        for part, pixels in body_parts(image[..., ::-1], obs["k2"][f] * float(obs["view_scale"])):
            if len(pixels) >= MIN_PIXELS and (part != "face" or front):
                colours.setdefault(part, []).append(np.median(pixels, axis=0))
    return {part: summary(np.array(values)) for part, values in colours.items()}


def joined_names(meta: dict) -> dict[str, str]:
    """{name of a track: player it belongs to in the scene}, for tracks that were joined while tracking (entity "joined") or afterwards (meta "joined")."""
    names = {name: e["id"] for e in meta["entities"] for name in (e["id"], *(e.get("joined") or []))}
    later = {pair["dropped"]: pair["kept"] for pair in meta.get("joined") or []}
    for name, player in names.items():
        while player in later:      # a kept track may itself have been joined to another one
            player = later[player]
        names[name] = player
    return names


def safe_number(meta: dict, player: str) -> int | None:
    """The shirt number of all tracks that were joined to `player`; None when none was read or they contradict each other."""
    names = joined_names(meta)
    numbers = {e["number"] for e in meta["entities"] if e.get("number") and names[e["id"]] == player}
    return numbers.pop() if len(numbers) == 1 else None


def number_sums(detections: Path, meta: dict) -> dict[str, np.ndarray]:
    """{player: (100,) summed probability of each number, 0 = nothing readable}. Empty when the number reader did not run (tools/jersey_reader.py)."""
    identity, numbers = Path(f"{detections}.identity.json"), Path(f"{detections}.numbers.npz")
    if not identity.exists() or not numbers.exists():
        return {}
    with np.load(numbers) as read:
        row = {(int(f), int(lens), int(box)): i for i, (f, lens, box) in enumerate(zip(read["frame"], read["lens"], read["box"], strict=True))}
        probabilities = read["probs"].astype(float)
    names, sums = joined_names(meta), {}
    for track, content in json.loads(identity.read_text())["players"].items():
        rows = [row[tuple(d)] for d in content["detections"] if tuple(d) in row]
        player = names.get(track, track)
        sums[player] = sums.get(player, np.zeros(100)) + probabilities[rows].sum(axis=0)
    return sums


def listed(sums: np.ndarray | None, most: int = 12) -> dict[str, float]:
    return {} if sums is None else {str(i): round(float(sums[i]), 2) for i in np.argsort(-sums)[:most] if sums[i] > READ}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scene")
    parser.add_argument("--players", required=True, type=lambda text: text.split(","))
    args = parser.parse_args(argv)
    config = scene_file.load(args.scene)
    meta = json.loads((config.scene / "meta.json").read_text())
    entities, sums, result = {e["id"]: e for e in meta["entities"]}, number_sums(config.detections, meta), {}
    for player in args.players:
        entity, parts = entities[player], measure(config.player_dir(player))
        result[player] = {"team": entity.get("team"), "keeper": entity.get("role") == "goalkeeper", "number": safe_number(meta, player), **parts,
                          "numbers": listed(sums.get(player))}
        print(player, *(f"{part} {np.round(value['rgb']).astype(int).tolist()}" for part, value in parts.items()), result[player]["numbers"], flush=True)
    atomic_write.write_json(config.out / "traits.json", result, trailing_newline=True, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
