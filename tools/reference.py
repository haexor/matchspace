"""Own reference of a scene: persons from the analysis's assignment and the answers at disputed spots.

Pure logic with no video or network access and, except for `save`, no file access (specs/003-own-reference/data-model.md, research.md R2):
  - Each disputed spot cuts its participants into segments (before, after). Spots about the number do not
    cut.
  - An answer links segments: the segment after the spot belongs to the person of a segment before it, is
    another person, or is unclear. Persons are connected groups of linked segments.
  - Segments without an answer count as correctly assigned (the deliberate assumption "unremarkable means correct"); after
    an open or unclear spot the following segment does not count.
  - Answers are attached to the frame, lens and box of their participants and are found again through them after a new
    analysis.
"""
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path

from scene_util import box_iou

NO_CUT = ("number", "number-unsure")   # spots only about the number: no cut
REFIND_IOU = 0.5                       # overlap of the anchor boxes when finding again
REFIND_FRAMES = 15                     # refound spots may be this far apart in time


@dataclass
class Participant:
    """A player of the analysis at a spot; anchor: [frame, lens, box, x1, y1, x2, y2] at the edge of the spot."""
    player: str
    letter: str
    anchor: list
    boxes: dict = field(default_factory=dict)


@dataclass
class Spot:
    id: str
    kinds: list
    frame: int
    start: int
    end: int
    lens: int
    crop: list
    before: list
    after: list
    proposal: dict
    priority: float
    number: int | None = None


@dataclass
class Answer:
    spot: str
    choice: str          # proposed, swapped, mapped, unclear
    mapping: dict
    numbers: dict
    anchors: dict
    at: str
    repeat: bool = False
    source: str = "hand"   # hand: by the user; auto: answered by the analysis (tools/auto_answer.py)


@dataclass
class Persons:
    of: dict             # (frame, lens, box) -> person
    number: dict         # person -> number (from the user)
    team: dict           # person -> team (majority of the detections)
    open: int            # open spots
    unclear: int         # spots with at least one unclear assignment
    number_clash: dict = field(default_factory=dict)   # person -> every different number given to it, if more than one (see conflicts)


def mapping_of(spot: Spot, answer: Answer | None) -> dict:
    """Assignment letter after -> letter before, "other" or "unclear"."""
    if answer is None or answer.choice == "unclear":
        return {p.letter: "unclear" for p in spot.after}
    if answer.choice == "proposed":
        return {k: (v if v is not None else "other") for k, v in spot.proposal.items()}
    if answer.choice == "swapped":
        letters = [p.letter for p in spot.before]
        if len(letters) != 2:
            raise ValueError("“swapped” only works with two participants")
        flip = {letters[0]: letters[1], letters[1]: letters[0]}
        return {k: flip.get(v, "other") if v is not None else "other" for k, v in spot.proposal.items()}
    return dict(answer.mapping)


def _latest(answers: Sequence[Answer]) -> dict[str, Answer]:
    out = {}
    for a in answers:
        if not a.repeat:
            out[a.spot] = a
    return out


class _Union:
    def __init__(self):
        self.parent = {}

    def find(self, x):
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def join(self, a, b):
        self.parent[self.find(a)] = self.find(b)


def persons(identity: Mapping, spots: Sequence[Spot], answers: Sequence[Answer]) -> Persons:
    """Persons per detection from assignment, spots and answers."""
    cuts: dict[str, set[int]] = {}
    for s in spots:
        if any(k in NO_CUT for k in s.kinds):
            continue
        for p in s.before + s.after:
            cuts.setdefault(p.player, set()).add(s.frame)
    segment, team_of = {}, {}
    for name, p in identity["players"].items():
        edges = sorted(cuts.get(name, ()))
        for f, lens, box in p["detections"]:
            k = sum(1 for e in edges if f >= e)
            segment[(f, lens, box)] = (name, k)
            team_of[(f, lens, box)] = p["team"]
    union, excluded, numbers, given = _Union(), set(), {}, []
    latest = _latest(answers)
    open_, unclear = 0, 0

    def seg(p: Participant):
        return segment.get(tuple(p.anchor[:3]))
    for s in spots:
        a = latest.get(s.id)
        if any(k in NO_CUT for k in s.kinds):
            pass
        else:
            open_ += a is None
            m = mapping_of(s, a)
            unclear += a is not None and "unclear" in m.values()
            before = {p.letter: p for p in s.before}
            for p in s.after:
                target = m.get(p.letter, "unclear")
                after_seg = seg(p)
                if after_seg is None:
                    continue
                if target == "unclear":
                    excluded.add(after_seg)
                elif target in before and seg(before[target]) is not None:
                    union.join(after_seg, seg(before[target]))
        if a is not None:
            by_letter = {p.letter: p for p in s.before}
            by_letter.update({p.letter: p for p in s.after})
            for letter, number in a.numbers.items():
                if letter in by_letter and seg(by_letter[letter]) is not None:
                    numbers[seg(by_letter[letter])] = int(number)
                    given.append((seg(by_letter[letter]), int(number)))
    of, votes = {}, {}
    for det, sg in segment.items():
        if sg in excluded:
            continue
        person = union.find(sg)
        of[det] = person
        votes.setdefault(person, Counter())[team_of[det]] += 1
    number = {union.find(sg): n for sg, n in numbers.items()}
    distinct: dict = {}
    for sg, n in given:
        distinct.setdefault(union.find(sg), set()).add(n)
    number_clash = {person: sorted(ns) for person, ns in distinct.items() if len(ns) > 1}   # the last answer stays the person's number
    team = {person: c.most_common(1)[0][0] for person, c in votes.items()}
    return Persons(of, number, team, open_, unclear, number_clash)


def conflicts(identity: Mapping, p: Persons) -> list[str]:
    """Contradictions of the reference (FR-015) as warnings."""
    out = []
    at: dict[tuple, int] = Counter((person, det[0]) for det, person in p.of.items())
    twice = sorted({person for (person, _), n in at.items() if n > 1}, key=str)
    out += [f"Person {person} is in two places at the same time" for person in twice]
    out += [f"Person {person} was given different numbers: {', '.join(map(str, ns))}"
            for person, ns in sorted(p.number_clash.items(), key=lambda kv: str(kv[0]))]
    holders: dict[tuple, list] = {}
    for person, number in p.number.items():
        holders.setdefault((p.team.get(person), number), []).append(person)
    out += [f"Number {number} is worn by more than one person in {team}" for (team, number), ps in holders.items() if len(ps) > 1]
    team_of = {tuple(d): q["team"] for q in identity["players"].values() for d in q["detections"]}
    teams: dict = {}
    for det, person in p.of.items():
        teams.setdefault(person, set()).add(team_of.get(det, "?"))
    out += [f"Person {person} belongs to two teams" for person, ts in teams.items() if len(ts) > 1]
    return out


def _same(a: Sequence, b: Sequence) -> bool:
    return a[0] == b[0] and a[1] == b[1] and box_iou(a[3:7], b[3:7]) > REFIND_IOU


def _match(s: Spot, t: Spot) -> tuple[dict[str, str], dict[str, str]] | None:
    """Letters of s -> letters of t, before and after the spot, if every participant of s can be found again in t. One letter stands for one player of
    its analysis on both sides, so the same letter can lead to different ones when the new analysis continues somebody else after the spot."""
    found = []
    for side in ("before", "after"):
        letters = {}
        for p in getattr(s, side):
            q = max((q for q in getattr(t, side) if _same(p.anchor, q.anchor)), key=lambda q: box_iou(p.anchor[3:7], q.anchor[3:7]), default=None)
            if q is None:
                return None
            letters[p.letter] = q.letter
        if len(set(letters.values())) != len(letters):   # two participants found in the same box (they overlap): the answer cannot be carried over
            return None
        found.append(letters)
    return found[0], found[1]


def refind(old: Sequence[Spot], answers: Sequence[Answer], new: Sequence[Spot]) -> tuple[list[Answer], list[Answer]]:
    """Answers for the spots of a new analysis: via the participants' anchors. Returns (kept, orphaned)."""
    by_id = {s.id: s for s in old}
    kept, orphaned = [], []
    for a in answers:
        s = by_id.get(a.spot)
        found = None
        if s is not None:
            found = next(((t, m) for t in new if abs(t.frame - s.frame) <= REFIND_FRAMES
                          for m in [_match(s, t)] if m is not None), None)
        if found is None:
            orphaned.append(a)
            continue
        t, (before, after) = found
        if a.choice == "unclear":
            mapping = {}
        else:
            mapping = {after[k]: before.get(v, v) for k, v in mapping_of(s, a).items()}
        letters = {k: v for k, v in before.items() if v not in after.values()} | after   # a number belongs to the player after the spot (persons)
        kept.append(Answer(t.id, "unclear" if a.choice == "unclear" else "mapped", mapping,
                           {letters[k]: v for k, v in a.numbers.items() if k in letters}, a.anchors, a.at, a.repeat,
                           a.source))
    return kept, orphaned


def to_json(scene: str, stamp: str, spots: Sequence[Spot], answers: Sequence[Answer], seed: int) -> dict:
    def spot(s: Spot) -> dict:
        d = asdict(s)
        d["from"], d["to"] = d.pop("start"), d.pop("end")
        return d
    return {"scene": scene, "identityStamp": stamp, "spots": [spot(s) for s in spots],
            "answers": [asdict(a) for a in answers], "seed": seed}


def from_json(data: Mapping) -> tuple[list[Spot], list[Answer], int]:
    spots = []
    for d in data["spots"]:
        d = dict(d)
        d["start"], d["end"] = d.pop("from"), d.pop("to")
        for side in ("before", "after"):
            d[side] = [Participant(p["player"], p["letter"], list(p["anchor"]), {int(k): v for k, v in p.get("boxes", {}).items()})
                       for p in d[side]]
        spots.append(Spot(**d))
    answers = [Answer(**a) for a in data["answers"]]
    return spots, answers, int(data.get("seed", 0))


def save(path: Path | str, data: Mapping) -> None:
    """Writes the reference file (the result of to_json) atomically: a temporary file next to it, then renamed over it."""
    path = Path(path)
    tmp = Path(f"{path}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False) + "\n")
    tmp.replace(path)
