"""High balls: throws with air resistance and spin through the finds of the detector. Used by ball_path.py. Tests: tests/test_figures_ball.py.

One camera leaves the distance of a throw open. It is settled where throws begin and end: on the path of the scene before and after, at the next throw, at a player or on
the grass.
"""
import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares

from figures import ball_rays as br

GRAVITY = 9.81
DRAG = 0.013                     # per m
STEP = 0.02                      # s
LIMIT = 200.0                    # m/s: followed backwards a ball gets faster and faster; from here on it is wrong anyway
COARSE, FINE = np.radians(0.45), np.radians(0.22)      # how far a find may lie from the throw
UNIT = np.radians(0.1)           # error of a find that counts as one

# search
TRIES = 6000
MIN_SEEN = 8                     # frames
SPAN, APART = 2.6, 0.12          # s: the three finds of a try lie within SPAN and at least APART from each other
FASTEST, HIGHEST = 32.0, 16.0    # m/s, m
AREA = (58.0, 42.0)              # m from the middle of the pitch
PAUSE, PER_FRAME = 9, 0.12       # frames without a find that end a throw, price per frame of its length
DENSE = 0.25                     # share of its frames in which a throw is found
AROUND = 10                      # frames before and after in which more finds are collected

# join
NEXT = 0.7                       # s: throws this close follow each other
ANCHOR = 0.8                     # s: the path of the scene counts as beginning or end when it is known this close
REACH, HEAD = 0.6, 2.4           # m: a player reaches the ball this far aside and this high
LOW = 0.35                       # m: up to here the ball touches the grass, not a player
NOBODY = 100.0                   # m: how far away a player is when nobody is known at that moment
STARTS = 7                       # moments of the first contact from which the solve starts
PARAMETERS = 8                   # of a throw: place (3), speed (3), lift, side


def fly(place: np.ndarray, speed: np.ndarray, times: np.ndarray, lift: float = 0.0, side: float = 0.0) -> np.ndarray:
    """Places (n, 3) at `times`, all on one side of 0, of a ball that is at `place` with `speed` at 0. lift and side: spin, per m like DRAG."""
    longest = float(times[np.abs(times).argmax()])
    count = max(2, math.ceil(abs(longest) / STEP))
    dt = longest / count

    def acceleration(a: float, b: float, c: float) -> tuple[float, float, float]:      # plain numbers: many times faster than small arrays
        ground = math.hypot(a, b)
        pace, up = min(math.hypot(ground, c), LIMIT), lift / max(ground, 1e-6)
        return (pace * (-DRAG * a - side * b - up * a * c), pace * (-DRAG * b + side * a - up * b * c), pace * (-DRAG * c + up * ground * ground) - GRAVITY)

    x, y, z = map(float, place)
    a, b, c = map(float, speed)
    path = [(x, y, z)]
    for _ in range(count):
        da, db, dc = acceleration(a, b, c)
        ha, hb, hc = a + da * dt / 2, b + db * dt / 2, c + dc * dt / 2      # speed in the middle of the step
        x, y, z = x + ha * dt, y + hb * dt, z + hc * dt
        da, db, dc = acceleration(ha, hb, hc)
        a, b, c = (max(-LIMIT, min(LIMIT, value)) for value in (a + da * dt, b + db * dt, c + dc * dt))
        path.append((x, y, z))
    return br.at_times(np.array(path), np.arange(count + 1) * abs(dt), np.abs(times))


def throw(parameters: np.ndarray, times: np.ndarray) -> np.ndarray:
    """Places (n, 3) before and after the moment 0 at which the ball has the place and speed in `parameters` (6 or 8 values)."""
    out, later = np.zeros((len(times), 3)), times >= 0
    for part in (later, ~later):
        if part.any():
            out[part] = fly(parameters[:3], parameters[3:6], times[part], *parameters[6:8])
    return out


def aside(points: np.ndarray, finds: br.Finds) -> np.ndarray:
    """How far (3 values per find, in UNIT) each point lies from the ray of its find."""
    way = points - finds.origin
    return (np.cross(way / np.linalg.norm(way, axis=1)[:, None], finds.ray) / UNIT).ravel()


@dataclass(frozen=True)
class Throw:
    parameters: np.ndarray       # (6,) or (8,)
    moment: float                # s: the time 0 of the parameters
    first: int                   # frames of the video in which it was seen
    last: int

    def at(self, times: np.ndarray) -> np.ndarray:
        return throw(self.parameters, times - self.moment)

    def explains(self, finds: br.Finds, tolerance: float) -> np.ndarray:
        return br.angle(self.at(finds.time), finds.origin, finds.ray) < tolerance


# ---------------------------------------------------------------- search

def through_three(finds: br.Finds) -> np.ndarray:
    """Place and speed at the moment of the second of three finds, without air resistance: six unknowns, two equations per ray."""
    left, right = [], []
    for time, origin, ray in zip(finds.time - finds.time[1], finds.origin, finds.ray):
        across = np.eye(3) - np.outer(ray, ray)
        left.append(np.hstack([across, across * time]))
        right.append(across @ (origin + [0, 0, 0.5 * GRAVITY * time ** 2]))
    return np.linalg.lstsq(np.vstack(left), np.concatenate(right), rcond=None)[0]


def possible(parameters: np.ndarray) -> bool:
    place, speed = parameters[:3], parameters[3:]
    return np.linalg.norm(speed) <= FASTEST and -0.2 < place[2] < HIGHEST and abs(place[0]) <= AREA[0] and abs(place[1]) <= AREA[1]


def longest_run(frames: np.ndarray) -> np.ndarray:
    """The frames between two longer pauses, where there are most of them."""
    return max(np.split(frames, np.flatnonzero(np.diff(frames) > PAUSE) + 1), key=len)


def search(finds: br.Finds, first: int, last: int, random: np.random.Generator) -> Throw | None:
    """The throw between two video frames that explains most finds: tried through three finds each, the best one fitted with air resistance."""
    finds = finds.take(np.flatnonzero((finds.frame >= first) & (finds.frame <= last)))
    if finds.frames_seen() < MIN_SEEN:
        return None
    best, best_score = None, -np.inf
    for _ in range(TRIES):
        three = np.sort(random.choice(len(finds), 3, replace=False))
        a, b, c = finds.time[three]
        if c - a > SPAN or min(b - a, c - b) < APART:
            continue
        parameters = through_three(finds.take(three))
        if not possible(parameters):
            continue
        times = finds.time - b
        points = parameters[:3] + parameters[3:] * times[:, None] - np.array([0, 0, 0.5 * GRAVITY]) * (times ** 2)[:, None]
        hit = np.unique(finds.frame[(br.angle(points, finds.origin, finds.ray) < COARSE) & (points[:, 2] > -0.4)])
        if len(hit) < MIN_SEEN:
            continue
        run = longest_run(hit)
        score = len(run) - PER_FRAME * (run[-1] - run[0])
        if len(run) >= MIN_SEEN and score > best_score:
            best, best_score = Throw(parameters, b, run[0], run[-1]), score
    return None if best is None else refine(best, finds)


def refine(rough: Throw, finds: br.Finds) -> Throw | None:
    """The throw with air resistance, fitted to the finds it explains, in three rounds with less and less tolerance."""
    near = finds.take(np.flatnonzero((finds.frame >= rough.first - AROUND) & (finds.frame <= rough.last + AROUND)))
    found = rough
    for tolerance in (1.6 * COARSE, COARSE, FINE):
        used = near.take(np.flatnonzero(found.explains(near, tolerance) & (found.at(near.time)[:, 2] > -0.2)))
        if len(used) < MIN_SEEN:
            return None

        def error(parameters: np.ndarray) -> np.ndarray:
            points = throw(parameters, used.time - rough.moment)
            return np.r_[aside(points, used), 5 * max(0, -points[:, 2].min())]
        found = Throw(least_squares(error, found.parameters, loss="soft_l1", max_nfev=60).x, rough.moment, rough.first, rough.last)
    frames = np.unique(used.frame[found.explains(used, FINE)])
    if len(frames) < MIN_SEEN or len(frames) < DENSE * (frames[-1] - frames[0]):
        return None
    return Throw(found.parameters, found.moment, int(frames[0]), int(frames[-1]))


def search_all(finds: br.Finds, stretches: list[tuple[int, int]], frames: int, shortest: int = 10) -> list[Throw]:
    """All throws in stretches [(from, to)] of the video that the path of the scene does not explain, in the order of time."""
    random, todo, out = np.random.default_rng(0), list(stretches), []
    while todo:
        first, last = todo.pop(0)
        found = search(finds, max(0, first - 4), min(frames - 1, last + 4), random)
        if found:
            out.append(found)
            todo += [part for part in ((first, found.first), (found.last, last)) if part[1] - part[0] >= shortest]
    return sorted(out, key=lambda t: t.moment)


# ---------------------------------------------------------------- join

def chains(throws: list[Throw], fps: float) -> list[list[Throw]]:
    """Throws that follow each other without the ball being out of play for long."""
    out: list[list[Throw]] = []
    for one in throws:
        if out and (one.first - out[-1][-1].last) / fps < NEXT:
            out[-1].append(one)
        else:
            out.append([one])
    return out


@dataclass(frozen=True)
class Known:
    """What a throw can begin and end at."""

    fps: float                                              # of the video
    agrees: np.ndarray                                      # video frames in which the path of the scene is right
    ball: Callable[[float], np.ndarray]                     # time -> place (3,) on that path
    players: Callable[[float], np.ndarray]                  # time -> places (n, 2), NaN for who is missing


class Chain:
    """Throws one after the other, solved together with the moments at which one ends and the next begins. x holds PARAMETERS per throw, then the moments."""

    def __init__(self, throws: list[Throw], finds: br.Finds, known: Known) -> None:
        self.throws, self.finds, self.known, self.count = throws, finds, known, len(throws)
        first, last, fps = throws[0].first, throws[-1].last, known.fps
        before, after = np.flatnonzero(known.agrees[:first + 4]), np.flatnonzero(known.agrees[max(0, last - 3):]) + max(0, last - 3)
        self.before = before[-1] / fps if len(before) and first - before[-1] < ANCHOR * fps else None     # s: where the path is known around the chain
        self.after = after[0] / fps if len(after) and after[0] - last < ANCHOR * fps else None
        start, end = first / fps, last / fps
        early, late = start - 0.5 if self.before is None else self.before, end + 0.5 if self.after is None else self.after
        between = [sorted((a.last / fps, b.first / fps)) for a, b in zip(throws, throws[1:])]      # both can explain the finds around the contact
        self.windows = [(min(start, early) - 0.3, start + 0.05), *((low - 0.05, high + 0.05) for low, high in between),
                        (end - 0.05, max(end, late) + 0.3)]
        self.usual_end = (end + (end + 0.1 if self.after is None else self.after)) / 2
        self.seen = [finds.take(np.flatnonzero((finds.frame >= t.first) & (finds.frame <= t.last) & t.explains(finds, FINE))) for t in throws]

    def parameters(self, x: np.ndarray, k: int) -> np.ndarray:
        return x[PARAMETERS * k:PARAMETERS * (k + 1)]

    def moments(self, x: np.ndarray) -> np.ndarray:
        return x[PARAMETERS * self.count:]

    def at(self, x: np.ndarray, k: int, times) -> np.ndarray:
        """Places (n, 3) of throw k at times of the clip."""
        return throw(self.parameters(x, k), np.atleast_1d(times) - self.throws[k].moment)

    def _touch(self, place: np.ndarray, time: float) -> list[float]:
        """A throw changes at a player who can reach the ball, or on the grass."""
        away = np.hypot(*(self.known.players(time) - place[:2]).T)
        away = np.nanmin(away) if np.isfinite(away).any() else NOBODY
        return [max(0, away - REACH) / 0.1 if place[2] > LOW else 0, min(0, place[2] - br.RADIUS) / 0.02, max(0, place[2] - HEAD) / 0.05]

    def _end(self, place: np.ndarray, time: float, anchored: bool) -> np.ndarray:
        return (place - self.known.ball(time)) / 0.03 if anchored else np.array(self._touch(place, time))

    def error(self, x: np.ndarray, seen: list[br.Finds]) -> np.ndarray:
        times, last = self.moments(x), self.count - 1
        parts = [aside(self.at(x, k, finds.time), finds) for k, finds in enumerate(seen)]
        parts.append(self._end(self.at(x, 0, times[0])[0], times[0], self.before is not None))
        for k in range(last):
            here, there = self.at(x, k, times[k + 1])[0], self.at(x, k + 1, times[k + 1])[0]
            parts += [(here - there) / 0.02, self._touch(here, times[k + 1])]
        parts.append(np.concatenate([self.parameters(x, k)[6:] for k in range(self.count)]) / 0.004)       # little spin
        parts.append(self._end(self.at(x, last, times[-1])[0], times[-1], self.after is not None))
        return np.concatenate(parts)

    def _start(self, share: float) -> np.ndarray:
        """Where the solve starts, with the first moment at `share` of its window."""
        (low, high), final = self.windows[0], self.windows[-1]
        times = [low + (high - low) * np.clip(share, 0.02, 0.98), *((a + b) / 2 for a, b in self.windows[1:-1]),
                 np.clip(self.usual_end, final[0] + 0.01, final[1] - 0.01)]
        parameters = [np.r_[t.parameters[:6], 0, 0] for t in self.throws]
        if self.before is not None:            # leave from the known path at that moment and pass through what was seen soon after
            place, seen, first = self.known.ball(times[0]), self.seen[0], self.throws[0]
            speed = least_squares(lambda v: aside(throw(np.r_[place, v], seen.time - times[0]), seen), parameters[0][3:6], loss="soft_l1", max_nfev=60).x
            around = throw(np.r_[place, speed], first.moment - times[0] + np.array([-0.02, 0.02]))
            parameters[0][:6] = np.r_[around.mean(axis=0), (around[1] - around[0]) / 0.04]
        return np.concatenate([*parameters, times])

    def solve(self) -> tuple[np.ndarray, list[br.Finds]]:
        """x, and per throw the finds it explains. The error is not smooth in the moments, so the solve starts from several."""
        free = np.full(PARAMETERS * self.count, np.inf)
        low, high = np.r_[-free, [a for a, _ in self.windows]], np.r_[free, [b for _, b in self.windows]]
        scale = np.r_[np.tile([5, 5, 2, 5, 5, 3, 0.01, 0.01], self.count), np.full(self.count + 1, 0.1)]
        best, best_score = None, -np.inf
        for share in np.linspace(0, 1, STARTS):
            seen, x = self.seen, self._start(share)
            for tolerance in (None, 1.2, 0.6, 0.35):         # degrees: collect the finds again between the moments, less and less generously
                if tolerance:
                    seen = [self._explained(x, k, np.radians(tolerance)) for k in range(self.count)]
                    x = np.clip(x, low + 1e-6, high - 1e-6)
                result = least_squares(self.error, x, args=(seen,), bounds=(low, high), loss="soft_l1", max_nfev=60, x_scale=scale, diff_step=1e-4)
                x = result.x
            score = sum(finds.frames_seen() for finds in seen) - result.cost / 6
            if score > best_score:
                best, best_score = (x, seen), score
        return best

    def _explained(self, x: np.ndarray, k: int, tolerance: float) -> br.Finds:
        times = self.moments(x)
        finds = self.finds.take(np.flatnonzero((self.finds.time >= times[k]) & (self.finds.time <= times[k + 1])))
        if not len(finds):
            return finds
        return finds.take(np.flatnonzero(br.angle(self.at(x, k, finds.time), finds.origin, finds.ray) < tolerance))
