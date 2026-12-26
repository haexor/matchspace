"""Who of a new scene is already known from earlier scenes of the same match, from what they look like (traits.py).

Compared within a team: boots, hair, face, forearms, knees and socks in the light of the scene, and the shirt numbers that were read. Everybody gets at most one
partner. A pair is sure only when every other assignment is clearly worse, where staying new costs NEW: a wrong face on a player is worse than another picture. Two safe
numbers that differ rule a pair out, the same number settles it.

The limits come from three scenes of one match (45 pairs a person confirmed): 35 found, none wrong, also with the right partner taken away. They are not
tested on another match or camera. Tests: tests/test_figures_recognise.py.
"""
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from statistics import mean

import numpy as np
from scipy.optimize import linear_sum_assignment

WEIGHT = {"boot": 1.5, "hair": 1.0, "face": 0.6, "arm": 1.0, "upper": 0.4, "knee": 1.0, "sock": 0.5}
UNIT = {"boot": 9.0, "hair": 8.0, "face": 9.0, "arm": 10.0, "upper": 14.0, "knee": 12.0, "sock": 9.0}      # Lab distance that counts as 1
LIGHT_PARTS = ("sock", "face", "boot")   # parts whose brightness tells how the light differs between two scenes
MAX_PART = 3.0            # a single part never counts more than this
MIN_READINGS = 4          # frames a part must be measured in
MIN_WEIGHT = 1.5          # of all parts together: below it two players cannot be compared
UNKNOWN = 2.0             # distance of two players who cannot be compared
SAME_NUMBER = 0.2         # factor on the distance of two players with the same number
CLEAR = 0.5               # share of the readings one number needs to count as the same number
NEW = 1.0                 # cost of staying new
MARGIN = 0.3              # a sure pair is at least this much better than every assignment without it
EXCLUDED = 9.0            # distance of a pair that is ruled out

Traits = Mapping[str, dict]          # {player: content of traits.json}


@dataclass
class Match:
    """What was found for one player: the partner (or the nearest candidate) and whether it is sure."""

    best: str | None = None
    distance: float | None = None
    sure: bool = False
    same_number: bool = False
    lead: float | None = None        # how much worse the best assignment without this pair is
    parts: dict[str, float] = field(default_factory=dict)


# ---------------------------------------------------------------- one pair

def compare_numbers(a: dict, b: dict) -> int:
    """-1: the same number, 1: ruled out, 0: nothing to say."""
    if a["number"] and b["number"]:
        return -1 if a["number"] == b["number"] else 1
    read = np.zeros((2, 100))
    for row, traits in zip(read, (a, b)):
        for number, value in traits["numbers"].items():
            if number != "0":
                row[int(number)] = value
    amount, top = read.sum(axis=1), read.argmax(axis=1)
    if amount.min() < 1.2:
        return 0
    if top[0] == top[1] and amount.min() >= 2 and (read.max(axis=1) / amount).min() > CLEAR:
        return -1
    alike = read[0] @ read[1] / np.linalg.norm(read[0]) / np.linalg.norm(read[1])
    half_hidden = str(top[0]) in str(top[1]) or str(top[1]) in str(top[0])      # a half-hidden 15 reads as 1 or 5
    weight = (read.max(axis=1) / amount * np.minimum(amount, 9)).min()
    return 1 if alike < 0.15 and not half_hidden and weight > 4 else 0


def boot_difference(a, b, brightness: float) -> float:
    """Boots are small: line paint, socks and grass wash their colour out but hardly turn it. So the hue counts fully, the strength of the colour little."""
    u, v = np.array(a[1:]), np.array(b[1:])
    m, n = np.linalg.norm(u), np.linalg.norm(v)
    turned = abs(u[0] * v[1] - u[1] * v[0]) / max(m, n, 1e-6) if u @ v > 0 else min(m, n)
    return float(np.sqrt(turned**2 + (0.35 * (m - n))**2 + (0.6 * brightness)**2))


def looks_distance(a: dict, b: dict, light: float) -> tuple[float, dict[str, float]]:
    """How different two players look (about 1 = like two different people) and the share of each part. light: how much brighter b's scene is than a's."""
    total = weight = 0.0
    parts = {}
    for part, base in WEIGHT.items():
        if part not in a or part not in b or min(a[part]["n"], b[part]["n"]) < MIN_READINGS:
            continue
        difference = np.array(b[part]["lab"]) - np.array(a[part]["lab"])
        difference[0] = 0.6 * (difference[0] - light * a[part]["lab"][0])
        distance = boot_difference(a[part]["lab"], b[part]["lab"], difference[0]) if part == "boot" else float(np.linalg.norm(difference))
        steady = base / (1 + (max(a[part]["spread"][1], b[part]["spread"][1]) / 12)**2)
        parts[part] = min(MAX_PART, distance / UNIT[part])
        total, weight = total + steady * parts[part], weight + steady
    return (total / weight if weight > MIN_WEIGHT else UNKNOWN), parts


def comparable(a: dict, b: dict) -> bool:
    """Goalkeepers only with goalkeepers, everybody else within their team."""
    return a["keeper"] == b["keeper"] and (a["keeper"] or a["team"] == b["team"])


def cost(numbers: int, distance: float) -> float:
    return EXCLUDED if numbers > 0 else distance * SAME_NUMBER if numbers < 0 else distance


def light_between(new: Traits, known: Traits) -> float:
    """How much brighter the known scene is than the new one (0.1 = 10 %), from the pairs that look alike anyway."""
    light, a, b = 0.0, list(new), list(known)
    for _ in range(3):
        costs = np.full((len(a), len(b)), EXCLUDED)
        for i, p in enumerate(a):
            for j, q in enumerate(b):
                if comparable(new[p], known[q]):
                    costs[i, j] = cost(compare_numbers(new[p], known[q]), looks_distance(new[p], known[q], light)[0])
        pairs = [(new[a[i]], known[b[j]]) for i, j in zip(*linear_sum_assignment(np.minimum(costs, 1.6))) if costs[i, j] < 1]
        ratios = [q[part]["lab"][0] / max(p[part]["lab"][0], 5) for p, q in pairs for part in LIGHT_PARTS if part in p and part in q]
        light = float(np.clip(np.median(ratios) - 1, -0.4, 0.6)) if len(ratios) > 4 else 0.0
    return light


# ---------------------------------------------------------------- everybody at once

def group(scenes: Mapping[str, Traits], links: Sequence[tuple[str, str]]) -> list[list[str]]:
    """The same person in several scenes is one person. links: pairs of "scene/player". Returns [["scene/player", ...], ...]; nobody is in one scene twice."""
    groups = {f"{scene}/{player}": [f"{scene}/{player}"] for scene in scenes for player in scenes[scene]}
    order = {name: i for i, name in enumerate(groups)}
    for a, b in links:
        if a not in groups or b not in groups or groups[a] is groups[b]:
            continue
        if {name.split("/")[0] for name in groups[a]} & {name.split("/")[0] for name in groups[b]}:
            continue
        merged = sorted(groups[a] + groups[b], key=order.__getitem__)
        for name in merged:
            groups[name] = merged
    return [members for name, members in groups.items() if members[0] == name]


def only_referee(traits: Traits, player: dict) -> bool:
    return player["team"] == "referee" and sum(t["team"] == "referee" for t in traits.values()) == 1


def settle(new: Sequence[str], known: Sequence[str], costs: np.ndarray, details: Mapping[tuple[str, str], tuple]) -> dict[str, Match]:
    """One partner each at the lowest total. details: {(new, known): (compare_numbers, distance, parts)}."""
    n, m, never = len(new), len(known), EXCLUDED * 9
    matrix = np.full((n, m + n), never)
    matrix[:, :m] = np.where(costs >= EXCLUDED, never, costs)
    matrix[np.arange(n), m + np.arange(n)] = NEW

    def total(values: np.ndarray) -> float:
        return values[linear_sum_assignment(values)].sum()

    best, result = total(matrix), {}
    for i, j in zip(*linear_sum_assignment(matrix)):
        if j >= m:
            nearest = int(costs[i].argmin()) if m and costs[i].min() < EXCLUDED else None
            result[new[i]] = Match() if nearest is None else Match(known[nearest], round(details[new[i], known[nearest]][1], 2))
            continue
        without = matrix.copy()
        without[i, j] = never
        numbers, distance, parts = details[new[i], known[j]]
        lead = float(total(without) - best)
        result[new[i]] = Match(known[j], round(distance, 2), bool(numbers < 0 or lead > MARGIN), numbers < 0, round(lead, 2), parts)
    return result


def recognise(new: Traits, scenes: Mapping[str, Traits], people: Sequence[Sequence[str]], confirmed: Mapping[str, str] | None = None) -> dict[str, Match]:
    """Players of a new scene against the people of earlier ones (group): looks averaged over the scenes, readings of the number added up.
    confirmed: {player: first name of the person a human named}; neither of the two is offered to anybody else."""
    confirmed = confirmed or {}
    light = {scene: light_between(new, traits) for scene, traits in scenes.items()}
    names, known = list(new), [members[0] for members in people]
    costs, details = np.full((len(names), len(known)), EXCLUDED), {}
    for j, members in enumerate(people):
        if members[0] in confirmed.values():
            continue
        seen = [(scene, scenes[scene][player]) for scene, player in (name.split("/", 1) for name in members)]
        numbers: dict[str, float] = {}
        for _, traits in seen:
            for number, value in traits["numbers"].items():
                numbers[number] = numbers.get(number, 0) + value
        person = {"numbers": numbers, "number": next((t["number"] for _, t in seen if t["number"]), None)}
        for i, name in enumerate(names):
            if name in confirmed or not all(comparable(new[name], t) for _, t in seen):
                continue
            same_referee = only_referee(new, new[name]) and all(only_referee(scenes[scene], t) for scene, t in seen)
            numbers_say = -1 if same_referee else compare_numbers(new[name], person)
            looks = [looks_distance(new[name], t, light[scene]) for scene, t in seen]
            distance = float(mean(d for d, _ in looks))
            parts = {part: round(mean(p[part] for _, p in looks if part in p), 1) for part in WEIGHT if any(part in p for _, p in looks)}
            details[name, known[j]] = (numbers_say, distance, parts)
            costs[i, j] = cost(numbers_say, distance)
    return settle(names, known, costs, details)
