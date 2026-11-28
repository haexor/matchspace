"""Shirt numbers per track and player from individual readings (tools/jersey_reader.py), without third-party data.

Pure logic without file, video or network access (except load_squad):
  1. vote: per track the readings vote on the number. A number only counts if it clearly prevails,
     is backed by several time windows over at least one second and most windows read it;
     otherwise the track stays "unknown" (better unknown than wrong).
  2. assign: per team a number is worn by at most one player at the same time.
  3. merge_by_number: track pieces of a team with the same number that do not overlap in time and
     whose gap is physically feasible are one player. A piece with weaker but clear readings
     joins an already confidently identified player with that number.
"""
import json
from collections.abc import Mapping, Sequence, Set
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

CLASSES = 100            # class 0 = no number legible, class n = number n (1–99)
NO_NUMBER = 0
TEAMS = ("own", "opponent")
NO_NUMBER_TEAMS = ("referee",)
MAX_NO_NUMBER = 0.5      # readings that rather say "no number" do not count
WINDOW_S = 0.4           # neighbouring frames are hardly independent: only the best reading counts per window
EPS = 0.01               # lower bound of the probability: a single reading cannot rule out a number
MIN_CONFIDENCE = 0.9     # normalised confidence from which a number is assigned
MIN_WINDOWS = 5          # this many windows must read the number as best (tuned on scene 705)
MIN_SPAN_S = 1.0         # and this much time must lie between the first and last of them
MIN_AGREEMENT = 0.7      # share of the counted windows that read the number as best (15 against 1); tuned on scene 705
MERGE_SPEED = 8.0        # m/s: a player cannot bridge a gap between two pieces faster than this
POSITION_NOISE = 1.5     # m: this imprecise is the ground position along the viewing direction (switch between two pieces)
OVERLAP_S = 0.5          # s: two pieces may be visible at the same time for this long and still be one person
                         # (the tracking often hands a player over with a few frames of overlap)
SURE = 0.7               # window in which the best number is read with at least this probability (reading "sure")
CONTRADICT_LEAD = 0.2    # a window contradicts if the best number lies below CONTRADICT_LEAD ...
CONTRADICT_OTHER = 0.6   # ... and another number is read at least this confidently
EVIDENCE_WINDOWS = 5     # second way to the number: this many sure windows (spread over MIN_SPAN_S) ...
EVIDENCE_CONTRA = 0.4    # ... with at most this share (of the sure ones) of contradicting windows. Unsure windows (e.g. 15 against 75 with a half
                         # covered back) count neither for nor against; the majority of windows does not decide alone.
JOIN_CONFIDENCE = 0.9    # A piece joins an already confidently identified player with the same number
JOIN_AGREEMENT = 0.5     # if its own readings support this number this clearly (less than for a new number:
JOIN_WINDOWS = 2         # that the number exists in the scene is already established)


class SquadError(ValueError):
    """The squad file is not a valid squad (see specs/001-shirt-numbers/contracts/squad-list.md)."""


@dataclass(frozen=True)
class Reading:
    """One reading of a back: probabilities over CLASSES classes (sum 1), weight 0.3 to 1."""
    track: str
    frame: int
    probs: np.ndarray
    weight: float


@dataclass(frozen=True)
class TrackNumber:
    """Result of the vote of one track."""
    track: str
    team: str
    ranked: list[tuple[int, float]]   # numbers with normalised confidence, descending
    windows: int                      # windows whose best reading is the best number
    span_s: float                     # time between the first and last of these windows
    agreement: float                  # share of these windows among all counted windows
    sure: int = 0                     # windows that read the best number surely (>= SURE)
    sure_span_s: float = 0.0          # time between the first and last of these windows
    contradicted: int = 0             # windows that read another number surely and the best one hardly

    @property
    def by_majority(self) -> bool:
        return (bool(self.ranked) and self.ranked[0][1] >= MIN_CONFIDENCE and self.windows >= MIN_WINDOWS
                and self.span_s >= MIN_SPAN_S and self.agreement >= MIN_AGREEMENT)

    @property
    def by_evidence(self) -> bool:
        """Many sure readings over a longer time, hardly any sure dissenting ones: even if many unsure windows lie in between."""
        return (bool(self.ranked) and self.ranked[0][1] >= MIN_CONFIDENCE and self.sure >= EVIDENCE_WINDOWS
                and self.sure_span_s >= MIN_SPAN_S and self.contradicted <= EVIDENCE_CONTRA * self.sure)

    @property
    def supported(self) -> bool:
        return self.by_majority or self.by_evidence

    @property
    def number(self) -> int | None:
        return self.ranked[0][0] if self.supported else None

    @property
    def confidence(self) -> float:
        return self.ranked[0][1] if self.supported else 0.0


def _best_per_window(readings: Sequence[Reading], fps: float) -> list[Reading]:
    best: dict[int, Reading] = {}
    for r in readings:
        if r.probs[NO_NUMBER] >= MAX_NO_NUMBER:
            continue
        w = int(r.frame // (WINDOW_S * fps))
        if w not in best or r.weight * r.probs[1:].max() > best[w].weight * best[w].probs[1:].max():
            best[w] = r
    return [best[w] for w in sorted(best)]


def _vote_track(track: str, team: str, readings: Sequence[Reading], fps: float,
                allowed: frozenset[int] | None) -> TrackNumber:
    counted = _best_per_window(readings, fps)
    numbers = np.array(sorted(allowed) if allowed else range(1, CLASSES))
    if not counted:
        return TrackNumber(track, team, [], 0, 0.0, 0.0)
    p = np.stack([r.probs[numbers] for r in counted])
    total = p.sum(axis=1, keepdims=True)                 # only allowed numbers, renormalised per reading
    p = np.where(total > 0, p / np.maximum(total, EPS), 1.0 / len(numbers))   # a reading with no weight on any allowed number says nothing (not 0/0)
    w = np.array([r.weight for r in counted])
    score = (w[:, None] * np.log(p + EPS)).sum(axis=0)
    post = np.exp(score - score.max())
    post /= post.sum()
    order = np.argsort(-post)[:5]
    ranked = [(int(numbers[k]), float(post[k])) for k in order]
    top = order[0]
    agree = [r.frame for r, row in zip(counted, p) if int(np.argmax(row)) == top]
    span = (agree[-1] - agree[0]) / fps if agree else 0.0
    lead = p[:, top]
    other = np.where(np.arange(p.shape[1]) == top, 0.0, p).max(axis=1)
    sure = [r.frame for r, v in zip(counted, lead) if v >= SURE]
    contradicted = int(((lead < CONTRADICT_LEAD) & (other >= CONTRADICT_OTHER)).sum())
    sure_span = (sure[-1] - sure[0]) / fps if sure else 0.0
    return TrackNumber(track, team, ranked, len(agree), float(span), len(agree) / len(counted), len(sure), float(sure_span), contradicted)


def vote(readings: Sequence[Reading], teams: Mapping[str, str], fps: float,
         squad: Mapping[str, frozenset[int]] | None = None) -> dict[str, TrackNumber]:
    """Number per track. teams: track -> team; tracks of referees get no result.
    squad: allowed numbers per team (if a team is missing, all of 1–99 are allowed)."""
    by_track: dict[str, list[Reading]] = {}
    for r in readings:
        by_track.setdefault(r.track, []).append(r)
    out = {}
    for track, team in teams.items():
        if team in NO_NUMBER_TEAMS:
            continue
        allowed = (squad or {}).get(team)
        out[track] = _vote_track(track, team, by_track.get(track, []), fps, allowed)
    return out


def load_squad(path: str | Path) -> dict[str, frozenset[int]]:
    """Reads a squad {"own": [...], "opponent": [...]}; empty or missing lists allow all numbers."""
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, json.JSONDecodeError) as err:
        raise SquadError(f"Squad {path} not readable: {err}") from err
    if not isinstance(data, dict):
        raise SquadError("Squad must be an object with the keys own and opponent")
    unknown = set(data) - set(TEAMS)
    if unknown:
        raise SquadError(f"Squad: unknown keys {sorted(unknown)} (allowed: own, opponent)")
    out = {}
    for team, numbers in data.items():
        if not isinstance(numbers, list) or not all(isinstance(n, int) and not isinstance(n, bool) for n in numbers):
            raise SquadError(f"Squad {team}: only a list of integers, no names")
        if any(not 1 <= n <= 99 for n in numbers):
            raise SquadError(f"Squad {team}: numbers must lie between 1 and 99")
        if len(set(numbers)) != len(numbers):
            raise SquadError(f"Squad {team}: number duplicated")
        if numbers:
            out[team] = frozenset(numbers)
    return out


@dataclass
class Player:
    """A player: one or more track pieces of the same person, without overlap in time."""
    id: str
    team: str
    tracks: list[str] = field(default_factory=list)
    number: int | None = None
    confidence: float = 0.0


def _overlap(a: Set[int], b: Set[int], fps: float) -> bool:
    """Visible at the same time, for longer than OVERLAP_S?"""
    return len(a & b) > OVERLAP_S * fps


def assign(votes: Mapping[str, TrackNumber], present: Mapping[str, Set[int]], fps: float) -> dict[str, int | None]:
    """Number per track, without two time-overlapping tracks of a team wearing the same one.

    Per team in descending order of confidence: a track gets its number if no overlapping track
    has it already; otherwise it stays unknown (a second number can never reach the threshold after vote, because the
    confidences sum to 1). Tracks without a result (referees) stay unknown.
    ponytail: greedy instead of an optimal assignment over all tracks; enough at around 20 tracks per team, otherwise
    integer optimisation."""
    out: dict[str, int | None] = {track: None for track in present}
    taken: dict[tuple[str, int], list[str]] = {}
    for track, v in sorted(votes.items(), key=lambda kv: -kv[1].confidence):
        if v.number is None or track not in present:
            continue
        holders = taken.setdefault((v.team, v.number), [])
        if any(_overlap(present[track], present[h], fps) for h in holders):
            continue
        holders.append(track)
        out[track] = v.number
    return out


def merge_by_number(numbers: Mapping[str, int | None], votes: Mapping[str, TrackNumber],
                    positions: Mapping[str, Mapping[int, np.ndarray]], teams: Mapping[str, str],
                    fps: float) -> list[Player]:
    """Players from tracks: pieces of a team with the same number become one if the player would not have to run
    faster than MERGE_SPEED at any switch between them (positions: track -> {frame: ground position
    in m}). If a piece does not fit, it loses the number and stays a separate, unknown player."""
    present = {t: set(f) for t, f in positions.items()}
    spans = {t: (min(f), max(f)) for t, f in present.items()}

    def feasible(a: str, b: str) -> bool:
        if _overlap(present[a], present[b], fps):
            return False
        seq = sorted([(f, a) for f in present[a] - present[b]] + [(f, b) for f in present[b] - present[a]])
        for (f0, t0), (f1, t1) in zip(seq, seq[1:]):
            if t0 != t1:   # switch: as far as he gets in the time, plus measurement noise
                d = float(np.linalg.norm(np.asarray(positions[t1][f1], float) - np.asarray(positions[t0][f0], float)))
                if d > MERGE_SPEED * (f1 - f0) / fps + POSITION_NOISE:
                    return False
        return True

    groups: dict[tuple[str, int], list[str]] = {}
    players: list[Player] = []
    for track, number in numbers.items():
        if number is None:
            players.append(Player(track, teams[track], [track]))
        else:
            groups.setdefault((teams[track], number), []).append(track)
    for (team, number), tracks in groups.items():
        chain: list[str] = []
        for track in sorted(tracks, key=lambda t: -votes[t].confidence):
            if all(feasible(track, other) for other in chain):
                chain.append(track)
            else:
                players.append(Player(track, team, [track]))
        chain.sort(key=lambda t: spans[t][0])
        players.append(Player(chain[0], team, chain, number, max(votes[t].confidence for t in chain)))
    _join_fragments(players, votes, spans, feasible)
    return sorted(players, key=lambda p: spans[p.tracks[0]][0])


def _join_fragments(players: list[Player], votes: Mapping[str, TrackNumber], spans: Mapping[str, tuple[int, int]],
                    feasible) -> None:
    """Attach unknown pieces to confidently identified players (modifies players): the piece's best number must
    meet JOIN_*, a player of this team with the number must exist, and the piece must not overlap any of his
    pieces in time and must be reachable from each."""
    known = {(p.team, p.number): p for p in players if p.number is not None}
    for p in [p for p in players if p.number is None and len(p.tracks) == 1]:
        v = votes.get(p.tracks[0])
        if v is None or not v.ranked:
            continue
        number, confidence = v.ranked[0]
        target = known.get((p.team, number))
        if target is None or confidence < JOIN_CONFIDENCE or v.agreement < JOIN_AGREEMENT or v.windows < JOIN_WINDOWS:
            continue
        track = p.tracks[0]
        if not all(feasible(track, t) for t in target.tracks):
            continue
        target.tracks = sorted(target.tracks + [track], key=lambda t: spans[t][0])
        target.id = target.tracks[0]
        players.remove(p)
