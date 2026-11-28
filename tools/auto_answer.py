"""Answer clear spots by the evaluation itself, so that the user only has to see the unclear ones.

At a spot with at least two participants before it: if each box after looks at least MARGIN more similar to one
box from before than to all the others (cosine of the learned image features, appearance.learn_fingerprint), the
assignment is unambiguous and is entered as an answer with origin "auto". This changes nothing at manually answered spots.
Remaining open: spots with one participant before, control spots, number spots and all with too small a margin.
Measured on the first 29 answers by hand, the appearance was right at a margin of 0.3 or more in 32 of 32 cases
(specs/003-own-reference/research.md R13). Note: the same feature also contributes to connecting; the reference
at these spots is therefore not an independent check of the appearance.

Pure logic without file or network access.
"""
import datetime
from collections.abc import Mapping, Sequence

import numpy as np

import reference as ref

MARGIN = 0.3                       # margin between the best and second-best box from before (cosine)
MIN_IMAGES = 2                     # detections with features from which one side of a spot counts
SKIP = ("control", "number", "number-unsure")   # independent check or number only: never automatic


def _mean(rows: Sequence[int], embedding: np.ndarray) -> np.ndarray | None:
    if len(rows) < MIN_IMAGES:
        return None
    v = embedding[list(rows)].astype(np.float32).mean(0)
    n = float(np.linalg.norm(v))
    return v / n if n > 0 else None


def decide(spot: ref.Spot, rows: Mapping[str, Mapping[int, int]], embedding: np.ndarray, margin: float = MARGIN):
    """Assignment letter after -> letter before, or None if not unambiguous. rows: player -> frame -> row
    in the feature array."""
    if any(k in SKIP for k in spot.kinds) or len(spot.before) < 2 or not spot.after:
        return None
    mine = lambda name, lo, hi: [i for f, i in rows.get(name, {}).items() if lo <= f < hi]   # noqa: E731
    before = {p.letter: _mean(mine(p.player, spot.start, spot.frame), embedding) for p in spot.before}
    before = {k: v for k, v in before.items() if v is not None}
    if len(before) < 2:
        return None
    mapping = {}
    for p in spot.after:
        v = _mean(mine(p.player, spot.frame, spot.end + 1), embedding)
        if v is None:
            return None
        sims = sorted(((float(v @ b), k) for k, b in before.items()), reverse=True)
        if sims[0][0] - sims[1][0] < margin:
            return None
        mapping[p.letter] = sims[0][1]
    if len(set(mapping.values())) != len(mapping):   # two boxes on the same person: not unambiguous
        return None
    return mapping


def answers(spots: Sequence[ref.Spot], rows: Mapping[str, Mapping[int, int]], embedding: np.ndarray,
            decided: set[str] = frozenset(), margin: float = MARGIN) -> list[ref.Answer]:
    """Automatic answers for all clear spots, except those already decided by hand (decided)."""
    at = datetime.datetime.now().isoformat(timespec="seconds")
    out = []
    for s in spots:
        if s.id in decided:
            continue
        m = decide(s, rows, embedding, margin)
        if m is not None:
            out.append(ref.Answer(s.id, "mapped", m, {}, {}, at, False, "auto"))
    return out
