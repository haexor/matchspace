#!/usr/bin/env python3
"""Colours of the figures as the video shows them.

    .venv/bin/python tools/figures/colours.py SCENE.json --players ID,...

The image AI has its own light: in its pictures shirts and hair are brighter than in the match. traits.json holds what was measured in the video, the pictures are measured
at the same places. colours.json: shirt per player (one colour per team, one per goalkeeper), brightness of the hair per player, and one factor for the light on skin and one
for white cloth in the whole scene, so that the skin tones of the players keep their differences. export_figure.py applies them with recolour(). Only these values change
(principle VII of the constitution). Needs photo_pose.npz and the cut pictures. Tests: tests/test_figures_colours.py.
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
import atomic_write  # noqa: E402
from figures import scene_file, traits  # noqa: E402

LUMINANCE = np.array([0.299, 0.587, 0.114])
PAGE_LIGHT = 1.35                  # so much brighter than the video the page shows the ground
ENOUGH = 5                         # readings of a part
FEWEST = 3                         # players from whom a factor of the scene is taken
WHITE = 150                        # darkest channel from which shorts in a picture are white
SKIN_LIGHT, WHITE_LIGHT = (0.55, 1.1), (0.6, 1.0)
DARKEST_HAIR = 14.0

# shares of the body height from the top of the head
CAP, HAIR_BACK, FOREHEAD, NECK, HEAD, CHEST, SOCKS_END = 0.045, 0.10, 0.06, 0.115, 0.145, (0.24, 0.42), 0.955


def measure_pictures(folder: Path) -> dict[str, np.ndarray]:
    """{part: RGB} of the front picture."""
    picture = cv2.imread(str(folder / "cut_front.png"), cv2.IMREAD_UNCHANGED)[..., 2::-1]
    with np.load(folder / "photo_pose.npz") as pose:
        found = traits.body_parts(picture, pose["front_kp2d"])
    parts: dict[str, list] = {}
    for part, pixels in found:
        parts.setdefault(part, []).extend(pixels)
    return {part: np.median(pixels, axis=0) for part, pixels in parts.items() if pixels}


def scene_light(part: str, video: dict[str, dict], pictures: dict[str, dict], limits: tuple[float, float]) -> float:
    """One factor for everybody: how bright `part` is in the video beside the pictures, in the light of the page."""
    ratios = [float(video[p][part] @ LUMINANCE / max(pictures[p][part] @ LUMINANCE, 1)) for p in pictures if part in video[p] and part in pictures[p]]
    return float(np.clip(np.median(ratios) * PAGE_LIGHT if len(ratios) >= FEWEST else 1.0, *limits))


def measure(looks: dict[str, dict], pictures: dict[str, dict[str, np.ndarray]]) -> dict:
    """The content of colours.json. looks: traits.json, pictures: {player: measure_pictures}."""
    video = {p: {part: np.array(value["rgb"]) for part, value in look.items() if isinstance(value, dict) and value.get("n", 0) >= ENOUGH} for p, look in looks.items()}
    white = {p: parts for p, parts in pictures.items() if "shorts" in parts and parts["shorts"].min() > WHITE}
    players = {}
    for player in pictures:
        look = looks[player]
        same = [player] if look["keeper"] else [p for p in looks if looks[p]["team"] == look["team"] and not looks[p]["keeper"]]
        shirts, hair = [video[p]["shirt"] for p in same if "shirt" in video[p]], video[player].get("hair")
        players[player] = {"shirt": (np.median(shirts, axis=0) * PAGE_LIGHT).clip(3, 255).round(1).tolist() if shirts else None,
                           "hair": round(float(np.clip(hair @ LUMINANCE * PAGE_LIGHT, DARKEST_HAIR, 255)), 1) if hair is not None else None}
    return {"skin": round(scene_light("face", video, pictures, SKIN_LIGHT), 3), "white": round(scene_light("shorts", video, white, WHITE_LIGHT), 3), "players": players}


# ---------------------------------------------------------------- onto a figure

def ramp(x: np.ndarray, start: float, end: float) -> np.ndarray:
    """0 below start, 1 above end, smooth between them."""
    share = np.clip((x - start) / (end - start), 0, 1)
    return share * share * (3 - 2 * share)


class Painter:
    """Changes the colours of one figure. points (n, 3): places of the unmoved body, y up, looking along +z. colours (n, 3) 0 to 1. `free` is the share of a point that no
    step has painted yet."""

    def __init__(self, points: np.ndarray, colours: np.ndarray) -> None:
        self.x, self.y, self.z = points.T
        self.before = np.asarray(colours, float).clip(0, 1)
        self.colours, self.free = self.before.copy(), np.ones(len(points))
        self.top = np.quantile(self.y, 0.9995)
        self.height = self.top - np.quantile(self.y, 0.0005)
        self.light, self.brightest, darkest = self.before @ LUMINANCE, self.before.max(axis=1), self.before.min(axis=1)
        self.saturation = (self.brightest - darkest) / np.maximum(self.brightest, 1e-3)
        self.head, self.above_soles = self.lower_than(HEAD, above=True), self.lower_than(SOCKS_END, above=True)
        red, green, blue = self.before.T
        self.skin = (red > green * 1.12) & (green > blue * 1.02) & (red - blue > 0.13) & (green > red * 0.45)

    def lower_than(self, share: float, above: bool = False) -> np.ndarray:
        """Points below (or above) this share of the height from the top."""
        line = self.top - share * self.height
        return self.y > line if above else self.y < line

    def in_front(self, by: float) -> np.ndarray:
        return self.z > np.median(self.z[self.head]) + by

    def face(self) -> np.ndarray:
        return self.head & self.skin & self.in_front(0.03) & self.lower_than(FOREHEAD)

    def paint(self, share: np.ndarray, colours: np.ndarray, final: bool = True) -> None:
        self.colours += share[:, None] * (colours - self.colours)
        if final:
            self.free *= 1 - share

    def shirt(self, wanted: list[float]) -> None:
        """A shirt of one colour, with shorts and socks of the same colour. White and patterned shirts stay: of stripes the video only shows the mixture."""
        chest = self.lower_than(CHEST[0]) & self.lower_than(CHEST[1], above=True) & (np.abs(self.x - np.median(self.x)) < 0.13) & (self.brightest > 0.15)
        if not chest.any():
            return
        cloth = np.median(self.before[chest], axis=0)
        if cloth.max() - cloth.min() <= 0.24 or ((self.saturation[chest] < 0.3) & (self.light[chest] > 0.45)).mean() >= 0.25:
            return
        hue = self.before / np.maximum(self.brightest, 1e-3)[:, None]

        def unlike(colour: np.ndarray) -> np.ndarray:
            return np.linalg.norm(hue - colour / colour.max(), axis=1)
        like = chest & (unlike(cloth) < 0.35)
        cloth = np.median(self.before[like], axis=0) if like.any() else cloth
        share = ramp(-unlike(cloth), -0.5, -0.3) * ramp(self.brightest, 0.06, 0.14) * self.lower_than(NECK) * self.above_soles
        face = self.face()
        if face.any():                          # a shirt nearly as reddish as skin: what is closer to the face than to the shirt is no cloth
            skin = np.median(self.before[face], axis=0)
            if np.linalg.norm(cloth / cloth.max() - skin / skin.max()) < 0.5:
                share = share * (unlike(cloth) < unlike(skin))
        self.paint(share, self.before * (np.array(wanted) / 255 / np.maximum(cloth, 0.03)).clip(0.05, 1.8))

    def hair(self, wanted: float) -> None:
        """Hair only gets darker: a small head mixes with the bright surroundings in the video."""
        cap = self.lower_than(CAP, above=True)
        if self.skin[cap].mean() > 0.5:         # bald
            return
        own = np.median(self.light[cap])
        face = self.face()
        between = (own + (np.median(self.light[face]) if face.any() else 0.6)) / 2
        front = self.in_front(0.04) & self.lower_than(FOREHEAD)
        dark = ramp(-self.light, -between - 0.04, -between + 0.04)
        high = ramp(self.y, self.top - 0.05 * self.height, self.top - 0.035 * self.height)
        share = self.head * np.maximum(dark, high) * np.where(front, 0.25, 1.0) * self.free
        share = np.maximum(share, self.head * ~front * ~self.skin * self.lower_than(HAIR_BACK, above=True) * self.free)      # light flecks at the hair are hair too
        factor = float(np.clip(wanted / 255 / max(own, 0.02), 0.4, 1.0))
        self.paint(share, self.colours * factor, final=False)
        light, limit = self.colours @ LUMINANCE, max(own * factor, 0.05) * 1.35
        calm = np.where(light > limit, (limit + 0.3 * (light - limit)) / np.maximum(light, 1e-3), 1.0)
        self.paint(share, self.colours * calm[:, None])

    def scene(self, skin: float, white: float) -> None:
        """The light of the scene on skin and on white cloth."""
        self.paint(self.skin * ramp(self.light, 0.15, 0.3) * self.free * self.above_soles, self.colours * skin, final=False)
        cloth = ~self.head & self.above_soles
        self.paint(cloth * ramp(-self.saturation, -0.22, -0.12) * ramp(self.light, 0.45, 0.6) * self.free, self.colours * white, final=False)


def recolour(points: np.ndarray, colours: np.ndarray, measured: dict, player: str) -> np.ndarray:
    """Colours (n, 3) 0 to 1 of a figure as the video shows them. measured: colours.json."""
    own = measured["players"].get(player)
    if own is None:
        return np.asarray(colours, float).clip(0, 1)
    painter = Painter(points, colours)
    if own["shirt"]:
        painter.shirt(own["shirt"])
    if own["hair"]:
        painter.hair(own["hair"])
    painter.scene(measured["skin"], measured["white"])
    return painter.colours.clip(0, 1)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scene")
    parser.add_argument("--players", required=True, type=lambda text: text.split(","))
    args = parser.parse_args(argv)
    config = scene_file.load(args.scene)
    looks = json.loads((config.out / "traits.json").read_text())
    result = measure(looks, {player: measure_pictures(config.player_dir(player)) for player in args.players if player in looks})
    atomic_write.write_json(config.out / "colours.json", result, trailing_newline=True, indent=1)
    print("light on skin", result["skin"], "on white", result["white"])
    for player, values in result["players"].items():
        print(player, values)
    return 0


if __name__ == "__main__":
    sys.exit(main())
