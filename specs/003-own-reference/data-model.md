# Data Model: Own Reference Instead of Veo

**Feature**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md)

All files live locally under `data/work/<recording>/` next to the detections and are not checked in. None of them
contains images or names.

## Assignment of the evaluation (`{det}.identity.json`)

Written by `own_scene.with_numbers` on every scene run. It records which detection belongs to which player of the
scene.

| Field | Type | Rule |
|------|-----|-------|
| `fps` | float | frame rate of the detections |
| `players` | {name: player} | name as in the viewer (`own-7`, `opponent-1003`) |
| player.`team`, `keeper`, `number` | str, bool, int\|null | as in the scene |
| player.`detections` | [[frame, lens, box]] | ordered by time |
| `events` | [event] | splits and merges from feature 002: `{kind: "split"\|"link", frame, players, reason}` |
| `numbers` | {name: [[number, confidence]]} | best numbers per player from the vote, including uncertain ones |
| `stamp` | str | checksum over detections and players, for recognising a new evaluation |

## Disputed spot and check spot (`Spot`)

| Field | Type | Rule |
|------|-----|-------|
| `id` | str | stable, from frame and the detections involved (stays the same if the evaluation is unchanged) |
| `kind` | str | `occlusion`, `end`, `start`, `split`, `link`, `number`, `number-unsure`, `veo`, `control` |
| `frame` | int | middle of the spot |
| `from`, `to` | int | clip, 1.5 s before to 1.5 s after the spot |
| `lens`, `crop` | int, [x, y, w, h] | image region of the lens for display |
| `before`, `after` | [participant] | players of the evaluation shortly before and after the spot |
| participant.`player`, `letter` | str, str | name in the evaluation, letter in the display |
| participant.`anchor` | [frame, lens, box] | first or last detection at the edge of the spot |
| participant.`boxes` | {frame: [x1, y1, x2, y2]} | boxes in the clip, for drawing |
| `proposal` | {letter after: letter before\|null} | proposal of the evaluation |
| `priority` | float | risk; higher first |

## Answer (`Answer`)

| Field | Type | Rule |
|------|-----|-------|
| `spot` | str | `id` of the spot |
| `choice` | str | `proposed`, `swapped`, `mapped` (own assignment), `unclear` |
| `mapping` | {letter after: letter before \| `other` \| `unclear`} | for `mapped`; derived for `proposed` and `swapped` |
| `numbers` | {letter: number} | optional, legible numbers |
| `anchors` | {letter: [frame, lens, box, x1, y1, x2, y2]} | copy of the participants' anchors with their box, for re-finding |
| `at` | str | time of the answer (ISO), for the repetition check |
| `repeat` | bool | second answer for the repetition check (SC-004), does not count for the reference |
| `source` | str | `hand` (the user) or `auto` (answered by `tools/auto_answer.py`; determined anew on every run of `review_spots.py`) |

## Reference of a scene (`{det}.reference.json`)

| Field | Type | Rule |
|------|-----|-------|
| `scene` | str | scene |
| `identityStamp` | str | state of the assignment at which the spots were generated |
| `spots` | [Spot] | all spots, including decided ones |
| `answers` | [Answer] | in order of answering; the last answer to a spot applies |
| `seed` | int | seed of the check spots |

**States of a spot**: open → decided (`proposed`, `swapped`, `mapped`) or unclear. After a new evaluation: re-found
(answer remains valid) or orphaned (reported, counts as open).

## Person (in memory, measurement)

A connected group of segments of the players, linked by answers (union-find). A person has a team and a number (from
the user, otherwise unknown) and, per detection, a membership. Segments after "unclear" belong to no person and do
not count.

## Line spot (`LineSpot`, in the report)

| Field | Type | Rule |
|------|-----|-------|
| `frame`, `lens`, `box` | int | detection |
| `line` | str | line of the standard pitch (`touch+`, `goalL`, `circle`, …) |
| `truth` | [x, y] | point of the line under the foot (m) |
| `errors` | {source: [depth, across]} | m; sources `scene`, `box`, `feet`, `veo` |

## Match description (`match.json`)

| Field | Type | Rule |
|------|-----|-------|
| `name` | str | display, without personal names |
| `teams` | {own, opponent, referee: {name, color}} | colours as `#rrggbb` |
| `periods` | [{id, videoStartS, clockStartS}] | kick-off per half in seconds of the video |
