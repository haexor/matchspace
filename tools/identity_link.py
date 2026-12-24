#!/usr/bin/env python3
"""One identity per player: carefully connect track pieces of the same person, without third-party data.

Pure logic without file, video or network access (except the command line):
  split_by_colour: if a track wears the shirt of the other team for at least MIN_FOREIGN_S, it no longer
        follows its person there (track switch in a scrum, research.md R3). It is split; the foreign
        stretch becomes a piece of the other team, unless a track of that team already runs there.
  split_by_numbers: if the backs before and after a contact of two tracks of the same team read as
        different sure numbers, it is split there.
  link: if a piece ends and another begins later, both are connected if exactly one candidate clearly
        fits. The main feature is the path (where could the player get to in the gap), plus the same
        sure shirt number; appearance and size only contribute (research.md R1, R2). If the second-best
        candidate is not clearly worse, the pieces stay separate: better separate than swapped.
Forbidden (specs/002-player-identity/data-model.md): other team, goalkeeper with outfield player,
referees among each other, visible at the same time for longer than OVERLAP_S, start in the middle of another piece,
unreachable, different sure numbers.

Usage (for checking):
    .venv/bin/python tools/identity_link.py SCENEVIDEO DETECTIONS.json CAMERA.json
"""
import math
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import jersey_identity  # noqa: E402
from scene_util import segments  # noqa: E402

MERGE_SPEED = 8.0       # m/s: no player bridges a gap faster than this (as in jersey_identity)
POSITION_NOISE = 1.5    # m: measurement noise of the ground position
OVERLAP_S = 0.5         # s: two pieces of one person may be visible at the same time for this long (handover)
HANDOVER_FRAMES = 2     # frames: a piece that begins this soon after the other ends can be judged by its box in the picture
HANDOVER_IOU = 0.3      # ... which must overlap the last box this much: covered feet put the ground position metres off, the box hardly moves
SPREAD = 2.0            # m/s: this fast the uncertainty of the expected position grows with the gap
HEADING_S = 0.5         # s: running direction from the end of the piece
PREDICT_S = 2.0         # s: the running direction is extrapolated for at most this long (after that everyone slows down)
BASE_COST = 0.5         # base cost of every connection: costs near zero made the ratio test arbitrary
MAX_COST = 2.5          # nothing more expensive is ever connected, even without competition
MIN_MARGIN = 1.5        # the second-best candidate must be at least this much more expensive (tuned on 705, checked on 722)
LOOK_WEIGHT = 5.0       # weight of 1 − cosine of the image features
HEIGHT_WEIGHT = 3.0     # weight of the relative size difference
NUMBER_FACTOR = 0.1     # same sure number: cost times this factor
MIN_LOOK = 8            # detections from which the appearance of a piece counts
NO_LINK_TEAMS = ("referee",)
CONTACT_M = 1.5         # m: this close two tracks of the same team come in a contact
CONTACT_JOIN_S = 0.5    # s: contacts with a shorter pause between them are one
COLOUR_SMOOTH_S = 0.2   # s: colour per detection smoothed over ± this long (majority)
MIN_FOREIGN_S = 1.0     # s: this long a track must wear foreign shirts before it is split
SWAP_NEAR_M = 3.0       # m: another track must be this close when the foreign colour begins, otherwise it is no mix-up
SWAP_WINDOW_S = 0.5     # s: around the start of the foreign colour the second person is searched for this long
COVERED = 0.5           # share of frames in which a track of the other team already runs there


@dataclass
class Piece:
    """A track piece: frames -> row as from track_players (position r[:2], lens r[3], box r[4:8], box number r[8])."""
    id: str
    team: str
    keeper: bool
    frames: Mapping[int, Sequence[float]]

    @property
    def start(self) -> int:
        return min(self.frames)

    @property
    def end(self) -> int:
        return max(self.frames)

    def at(self, f: int) -> np.ndarray:
        return np.asarray(self.frames[f][:2], float)


@dataclass
class Look:
    """Appearance of a piece: averaged image features (length 1), number of detections, shoulder–ankle size in m."""
    mean: np.ndarray | None
    count: int
    height_m: float

    @property
    def sure(self) -> bool:
        return self.mean is not None and self.count >= MIN_LOOK


@dataclass
class Contact:
    """Two pieces of the same team closer than CONTACT_M; frame: frame of the smallest distance."""
    a: str
    b: str
    frame: int
    distance: float


@dataclass
class Link:
    """Connection from the end of one player to the start of another."""
    end: str
    start: str
    cost: float
    margin: float


def _cut(p: Piece, at: Sequence[int], teams: Sequence[str] | None = None) -> list[Piece]:
    """Splits p before the frames at; names {id}/{k}; teams: team per part (otherwise that of p)."""
    edges = [p.start] + sorted(at) + [p.end + 1]
    out = []
    for k, (lo, hi) in enumerate(zip(edges, edges[1:])):
        frames = {f: r for f, r in p.frames.items() if lo <= f < hi}
        if frames:
            out.append(Piece(f"{p.id}/{len(out)}", teams[k] if teams else p.team, p.keeper, frames))
    return out


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    """Stretches (first, last index) where mask is true."""
    return [(a, b - 1) for a, b in segments(mask, 1)]


def contacts(pieces: Sequence[Piece], fps: float) -> list[Contact]:
    """Contacts between pieces of the same team (referees excluded)."""
    out = []
    for i, a in enumerate(pieces):
        for b in pieces[i + 1:]:
            if a.team != b.team or a.team in NO_LINK_TEAMS:
                continue
            common = sorted(set(a.frames) & set(b.frames))
            if not common:
                continue
            d = np.array([np.linalg.norm(a.at(f) - b.at(f)) for f in common])
            merged: list[list[int]] = []
            for lo, hi in _runs(d < CONTACT_M):
                if merged and common[lo] - common[merged[-1][1]] < CONTACT_JOIN_S * fps:
                    merged[-1][1] = hi
                else:
                    merged.append([lo, hi])
            for lo, hi in merged:
                k = lo + int(np.argmin(d[lo:hi + 1]))
                out.append(Contact(a.id, b.id, common[k], float(d[k])))
    return sorted(out, key=lambda c: c.frame)


def has_company(p: Piece, pieces: Sequence[Piece], frame: int, fps: float) -> bool:
    """Is another track closer than SWAP_NEAR_M to p around the frame (± SWAP_WINDOW_S)? A switch of the track
    to another person needs a second person nearby."""
    w = int(SWAP_WINDOW_S * fps)
    for o in pieces:
        if o is p:
            continue
        for g in range(frame - w, frame + w + 1):
            if g in p.frames and g in o.frames and np.linalg.norm(o.at(g) - p.at(g)) < SWAP_NEAR_M:
                return True
    return False


def split_by_colour(pieces: Sequence[Piece], colours: Mapping[str, int], fps: float) -> list[Piece]:
    """Splits pieces at stretches of foreign shirt colour (colour per detection in row r[2]); colours: colour class
    per team. Goalkeepers (own colour) stay whole. Foreign colour without another track nearby (has_company)
    is an error of the colour detection and does not split."""
    team_of = {c: t for t, c in colours.items()}
    half = max(1, int(COLOUR_SMOOTH_S * fps))
    kept, foreign = [], []
    for p in pieces:
        want = colours.get(p.team)
        if p.keeper or want is None:
            kept.append(p)
            continue
        fs = sorted(p.frames)
        col = np.array([int(p.frames[f][2]) for f in fs])
        smooth = np.array([np.bincount(col[max(0, i - half):i + half + 1] + 1).argmax() - 1 for i in range(len(col))])
        stretches = [(lo, hi) for lo, hi in _runs((smooth != want) & np.isin(smooth, list(team_of)))
                     if (fs[hi] - fs[lo]) / fps >= MIN_FOREIGN_S and has_company(p, pieces, fs[lo], fps)]
        if not stretches:
            kept.append(p)
            continue
        at, teams = [], [p.team]
        for lo, hi in stretches:
            if fs[lo] > p.start:
                at.append(fs[lo])
            else:
                teams.pop()
            teams.append(team_of[int(np.bincount(smooth[lo:hi + 1] + 1).argmax() - 1)])
            if hi + 1 < len(fs):
                at.append(fs[hi + 1])
                teams.append(p.team)
        for part in _cut(p, at, teams):
            (kept if part.team == p.team else foreign).append(part)
    out = list(kept)
    for q in foreign:   # already covered by a track of the other team? Then it is a duplicate.
        others = [o for o in kept if o.team == q.team]
        near = sum(1 for f in q.frames
                   if any(f in o.frames and np.linalg.norm(o.at(f) - q.at(f)) < CONTACT_M for o in others))
        if near < COVERED * len(q.frames):
            out.append(q)
    return out


def split_by_numbers(pieces: Sequence[Piece], found: Sequence[Contact], readings: Sequence[jersey_identity.Reading],
                     fps: float, squad: Mapping[str, frozenset[int]] | None = None) -> list[Piece]:
    """Splits a piece at a contact if the readings before and after (up to the previous and next
    contact) yield different sure numbers (jersey_identity.vote)."""
    by_piece: dict[str, list[jersey_identity.Reading]] = {}
    for r in readings:
        by_piece.setdefault(r.track, []).append(r)
    at: dict[str, list[int]] = {}
    for c in found:
        at.setdefault(c.a, []).append(c.frame)
        at.setdefault(c.b, []).append(c.frame)
    out = []
    for p in pieces:
        frames = sorted(set(at.get(p.id, [])))
        mine = by_piece.get(p.id, [])
        cuts, lo = [], p.start
        for i, f in enumerate(frames):
            hi = frames[i + 1] if i + 1 < len(frames) else p.end + 1

            def number(a: int, b: int) -> int | None:
                part = [r for r in mine if a <= r.frame < b]
                v = jersey_identity.vote(part, {p.id: p.team}, fps, squad).get(p.id) if part else None
                return v.number if v is not None else None
            before, after = number(lo, f), number(f, hi)
            if before is not None and after is not None and before != after:
                cuts.append(f)
                lo = f
        out.extend(_cut(p, cuts) if cuts else [p])
    return out


def heading(p: Piece, fps: float) -> np.ndarray:
    """Velocity (m/s) at the end of the piece, from the last HEADING_S."""
    end = p.end
    first = min((f for f in p.frames if f >= end - HEADING_S * fps), default=end)
    if first == end:
        return np.zeros(2)
    return (p.at(end) - p.at(first)) / ((end - first) / fps)


def box_overlap(a: Piece, b: Piece) -> float:
    """Intersection over union of the last box of a and the first of b; 0 in different lenses or without boxes."""
    ra, rb = a.frames[a.end], b.frames[b.start]
    if min(len(ra), len(rb)) < 8 or ra[3] != rb[3]:
        return 0.0
    (ax1, ay1, ax2, ay2), (bx1, by1, bx2, by2) = ra[4:8], rb[4:8]
    inter = max(0.0, min(ax2, bx2) - max(ax1, bx1)) * max(0.0, min(ay2, by2) - max(ay1, by1))
    union = (ax2 - ax1) * (ay2 - ay1) + (bx2 - bx1) * (by2 - by1) - inter
    return float(inter / union) if union > 0 else 0.0


def reachable(a: Piece, b: Piece, fps: float) -> bool:
    """Could the player get from the end of a to the start of b in time, judged by the ground positions?"""
    gap = (b.start - a.end) / fps
    return float(np.linalg.norm(b.at(b.start) - a.at(a.end))) <= MERGE_SPEED * gap + POSITION_NOISE


def covered_feet(a: Piece, b: Piece, fps: float) -> bool:
    """b follows a at once in the same place of the picture, but its ground position jumps: the feet are covered there."""
    return 0 < b.start - a.end <= HANDOVER_FRAMES and not reachable(a, b, fps) and box_overlap(a, b) >= HANDOVER_IOU


def path_cost(a: Piece, b: Piece, fps: float) -> float:
    """Distance of the start of b from the expected position in units of uncertainty; inf if unreachable."""
    gap = (b.start - a.end) / fps
    if gap <= 0:   # short handover: compare the positions of both at the same time
        f = min(a.frames, key=lambda f: abs(f - b.start))
        return float(np.linalg.norm(a.at(f) - b.at(b.start))) / POSITION_NOISE
    if not reachable(a, b, fps):
        return 1.0 - box_overlap(a, b) if covered_feet(a, b, fps) else math.inf
    expected = a.at(a.end) + heading(a, fps) * min(gap, PREDICT_S)
    sigma = POSITION_NOISE + SPREAD * gap
    # The logarithm is the price of uncertainty: the longer the gap, the wider the expected position and the less
    # weight each individual start carries in it. Without it every late, distant start was "reachable" and
    # cheaper than one that begins a frame later at the same place, and via the ratio test blocked the right
    # connection (scene 705, frame 122/123).
    return float(np.linalg.norm(b.at(b.start) - expected)) / sigma + math.log(sigma / POSITION_NOISE)


def look_cost(look_a: Look | None, look_b: Look | None, size: bool = True) -> float:
    """size: compare the body size too (it is measured on the ground, so not when the feet are covered)."""
    if look_a is None or look_b is None:
        return 0.0
    cost = 0.0
    if look_a.sure and look_b.sure:
        cost += LOOK_WEIGHT * (1.0 - float(np.dot(look_a.mean, look_b.mean)))
    if size and math.isfinite(look_a.height_m) and math.isfinite(look_b.height_m):
        cost += HEIGHT_WEIGHT * abs(look_a.height_m - look_b.height_m) / ((look_a.height_m + look_b.height_m) / 2)
    return cost


def link_cost(a: Piece, b: Piece, look_a: Look | None, look_b: Look | None, fps: float) -> float:
    """Cost of connecting the end of a to the start of b (without numbers); inf in case of a prohibition."""
    if a.team != b.team or a.keeper != b.keeper or a.team in NO_LINK_TEAMS:
        return math.inf
    if len(set(a.frames) & set(b.frames)) > OVERLAP_S * fps or b.start < a.end - OVERLAP_S * fps:
        return math.inf   # visible at the same time, or b begins in the middle of a (also in a gap of a)
    return BASE_COST + path_cost(a, b, fps) + look_cost(look_a, look_b, size=not covered_feet(a, b, fps))


def _chain_number(chain: Sequence[str], numbers: Mapping[str, int | None]) -> int | None:
    found = {numbers[p] for p in chain if numbers.get(p) is not None}
    return found.pop() if len(found) == 1 else None


def link(pieces: Sequence[Piece], looks: Mapping[str, Look], numbers: Mapping[str, int | None],
         fps: float, log: list[Link] | None = None) -> list[list[str]]:
    """Players as lists of piece names (ordered in time). numbers: sure number per piece (or None).

    Greedy by cost: an end is connected to a start if the cost is below MAX_COST and the
    second-best candidate for this end as well as for this start is at least MIN_MARGIN times as expensive.
    ponytail: greedy instead of global assignment (min-cost network flow); enough for 5–8 gaps per
    scene, with many simultaneous gaps the global solution would be better."""
    by_id = {p.id: p for p in pieces}
    chains = {p.id: [p.id] for p in pieces}   # player, named after its first piece

    def cost(x: str, y: str) -> float:
        first, last = chains[y][0], chains[x][-1]
        c = link_cost(by_id[last], by_id[first], looks.get(last), looks.get(first), fps)
        nx, ny = _chain_number(chains[x], numbers), _chain_number(chains[y], numbers)
        if nx is not None and ny is not None:
            c = c * NUMBER_FACTOR if nx == ny else math.inf
        return c

    while True:
        names = list(chains)
        table = {(x, y): cost(x, y) for x in names for y in names if x != y}
        table = {k: v for k, v in table.items() if math.isfinite(v)}
        best = None
        for (x, y), c in sorted(table.items(), key=lambda kv: kv[1]):
            if c > MAX_COST:
                break
            rivals = [v for (x2, y2), v in table.items() if (x2 == x) != (y2 == y)]
            second = min(rivals, default=math.inf)
            if second >= MIN_MARGIN * c:
                best = Link(chains[x][-1], chains[y][0], c, second / c)
                break
        if best is None:
            break
        x = next(k for k, v in chains.items() if v[-1] == best.end)
        y = next(k for k, v in chains.items() if v[0] == best.start)
        chains[x] = chains[x] + chains.pop(y)
        if log is not None:
            log.append(best)
    return list(chains.values())


def open_ends(chains: Sequence[Sequence[str]], pieces: Sequence[Piece], looks: Mapping[str, Look],
              numbers: Mapping[str, int | None], fps: float) -> list[tuple[str, list[tuple[float, str]]]]:
    """For checking: per player end the two cheapest starts of other players (cost, piece)."""
    by_id = {p.id: p for p in pieces}
    out = []
    for x in chains:
        last = by_id[x[-1]]
        found = []
        for y in chains:
            if y is x:
                continue
            first = by_id[y[0]]
            c = link_cost(last, first, looks.get(last.id), looks.get(first.id), fps)
            nx, ny = _chain_number(x, numbers), _chain_number(y, numbers)
            if nx is not None and ny is not None:
                c = c * NUMBER_FACTOR if nx == ny else math.inf
            if math.isfinite(c):
                found.append((c, first.id))
        if found:
            out.append((last.id, sorted(found)[:2]))
    return out


def main(argv: list[str] | None = None) -> None:
    """Check output: contacts, split pieces and connections of a scene (flow as in tools/own_scene.py)."""
    import argparse
    import json
    import jersey_reader
    import own_scene
    import veo_camera
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("video")
    ap.add_argument("detections")
    ap.add_argument("camera")
    args = ap.parse_args(argv)
    det = json.loads(Path(args.detections).read_text())
    cam = veo_camera.load(args.camera)
    identities = own_scene.own_identities(det, cam, len(det["frames"]), args.video)
    scene = jersey_reader.read_scene(args.video, args.detections) if jersey_reader.MODEL.exists() else None
    report: list[str] = []
    players = own_scene.split_and_link(identities, args.video, args.detections, cam, det["fps"], scene, report=report)
    print("\n".join(report))
    print(f"-> {len(players)} players")


if __name__ == "__main__":
    main()
