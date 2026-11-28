# Data Model: One Identity per Player

**Feature**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md)

## Track piece (`Piece`)

A part of a track between two split points. Without a split it is the whole track.

| Field | Type | Rule |
|------|-----|-------|
| `id` | str | `{track}` or `{track}/{k}` after a split |
| `team` | str | `own`, `opponent`, `referee` |
| `keeper` | bool | goalkeeper (own group, FR-006) |
| `frames` | {frame: row} | row as from `track_players` (position x, y; lens; box) |

## Features per detection (cache, `{det}.appearance.npz`)

| Field | Type | Rule |
|------|-----|-------|
| `frame`, `lens`, `box` | int | keys as in the number cache |
| `embedding` | float16[R, 768] | image features of the box, length 1; no images |
| `height` | float32[R] | shoulder to ankle in pixels, NaN if uncertain |
| `stamp` | float64[4] | mtime of video, detections, model; format version |

## Appearance per piece (`Look`, in memory)

| Field | Type | Rule |
|------|-----|-------|
| `mean` | float[768] | averaged features, length 1 |
| `count` | int | number of detections; below 8 the appearance counts as uncertain and is not used |
| `height_m` | float | body height at the ground (median) |

## Contact and switch (`Contact`)

| Field | Type | Rule |
|------|-----|-------|
| `a`, `b` | str | two pieces of the same team |
| `frame` | int | frame of the smallest distance (< 1.5 m) |
| `motion`, `number`, `look` | float | evidence for a swap (> 0) or against it (< 0) |
| `swap` | bool | true only if the evidence together is clear |

On `swap`, both pieces are split at `frame`. If only one track runs into a foreign person (the other
ends), only that one is split.

## Link (`Link`)

| Field | Type | Rule |
|------|-----|-------|
| `end`, `start` | str | end of one piece and start of the other |
| `cost` | float | base cost 0.5 + path (distance to the expected position in units of uncertainty) + appearance + height; times 0.1 when both pieces carry the same sure number; never linked above 2.5 |
| `margin` | float | cost of the second-best candidate ÷ own cost; linked only from 1.5 (`MIN_MARGIN` in `tools/identity_link.py`) |

**Prohibitions** (FR-003, FR-006):
- visible at the same time for longer than 0.5 s;
- different team;
- goalkeeper with outfield player;
- different reliable numbers;
- unreachable.

## Player (`Player`, as in feature 001)

One or more linked pieces. The number is voted over the readings of all pieces. The invariants from 001
remain: no number twice at the same time, and referees without a number.
