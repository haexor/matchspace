# Data Model: Shirt Numbers from the Video

**Feature**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md)

Data shapes in Python are small `dataclass` types; across file boundaries they go as `.npz` or JSON
(see [contracts/](contracts/)).

## Player track (existing)

A track comes from `tools/track_players.py` and is filtered in `own_identities` (as of today).

| Field | Type | Meaning |
|------|-----|-----------|
| `id` | str | `own-1003`, `opponent-1012`, `referee-1001` |
| `team` | `own` \| `opponent` \| `referee` | from the shirt colour |
| `frames` | int range | first and last frame of the scene |
| `pos` | float[T, 2] | ground position in metres per frame, NaN if not seen |
| `kp`, `lens` | float[T, 17, 3], float[T] | joint keypoints and lens per frame (sidecar `players_own.npz`) |

## Crop (`BackCrop`, in memory only)

| Field | Type | Rule |
|------|-----|-------|
| `track` | str | track ID |
| `frame` | int | frame of the scene |
| `height_px` | float | distance from shoulder midpoint to hip midpoint; ≥ 18 px, otherwise no crop |
| `pixels` | uint8[40, 32] | rectified grayscale crop (height × width) |

Crops are never stored. The exception is an explicit check switch: then they go to
`data/work/…/crops_numbers/`, so not checked in and not in `web/data` (FR-009, SC-006).

## Number reading (`Reading`)

| Field | Type | Rule |
|------|-----|-------|
| `track` | str | track ID |
| `frame` | int | frame of the scene |
| `probs` | float[100] | index 0 = no number, index n = number n; sum 1 |
| `weight` | float | 0.3 to 1, from `height_px` (R4) |

The readings are stored per detection (frame, lens, box) in `{det}.numbers.npz` (see
[contracts/numbers-cache.md](contracts/numbers-cache.md)); only when voting are they assigned to the tracks.
This way the cache does not depend on track formation.

## Track number (`TrackNumber`, intermediate result of voting)

| Field | Type | Rule |
|------|-----|-------|
| `track` | str | track ID |
| `ranked` | list[(int, float)] | numbers with normalised confidence, descending, after the squad filter |
| `windows` | int | time windows (0.4 s) whose best reading is the best number |
| `agreement` | float | share of these windows among all counting windows |
| `span_s` | float | distance from the first to the last counting window |

A number counts as **supported** when all four conditions hold:
- confidence ≥ 0.9;
- `windows` ≥ 5 (`MIN_WINDOWS`);
- `span_s` ≥ 1;
- `agreement` ≥ 0.7 (`MIN_AGREEMENT`).

A second way leads to a supported number (`by_evidence` in `tools/jersey_identity.py`), for tracks with many uncertain windows between sure ones:
confidence ≥ 0.9, at least 5 windows that read the best number with a probability ≥ 0.7, spread over ≥ 1 s, and at most 40 % as many windows
that read another number just as surely.

## Player (`Player`)

| Field | Type | Rule |
|------|-----|-------|
| `id` | str | ID of the player's first track (stable if only numbers change) |
| `team` | str | like the tracks |
| `tracks` | list[str] | track pieces, without overlap in time |
| `number` | int \| None | 1–99 or unknown |
| `confidence` | float | confidence of the number, 0 if unknown |

**Invariants** (checked in tests):
- Within a team, two players who are visible at the same time never wear the same number (FR-004, SC-004).
- A player with several track pieces has a number. Without a number, nothing is merged (FR-005).
- `referee` always has `number = None` (FR-006).
- If a number is not in the given squad, it is never assigned (FR-012).

**Transitions**:

```text
track ──readings──▶ TrackNumber ──supported?──▶ candidate ──assignment without duplicates──▶ Player(number)
                                   └─no──▶ Player(number=None)
Player of the same team + number, without overlap, gap ≤ 8 m/s ──▶ one player
```

## Squad (optional)

`{"own": [int], "opponent": [int]}`, numbers 1–99, see [contracts/squad-list.md](contracts/squad-list.md).

## Reference list and measurement report (measurement only)

The reference is formed at runtime from Veo data and never stored: Veo players with number and positions. The
report is in [contracts/eval-report.md](contracts/eval-report.md).
