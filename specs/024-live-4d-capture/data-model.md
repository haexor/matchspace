# Data Model: Live 4D Match Capture

Names are English; times are UTC nanoseconds unless said otherwise; pitch coordinates are those of feature 006 (origin at the pitch
centre, `x` along the length, `y` along the width, `z` up, metres).

## Unit

| Field | Meaning |
|---|---|
| `id` | short name, e.g. `U1`; unique in a match |
| `position` | one of `side-near-a`, `side-far-a`, `side-near-b`, `side-far-b`, `goal-a`, `goal-b` (informational) |
| `board` | label of the edge board, for the evaluation and the logs |
| `softwareVersion` | version of the unit programs |
| `clock` | offset and drift to the fusion clock, measured at start and end, refined during the match |
| `calibrationId` | the Calibration in use |
| `state` | `idle` → `ready` → `recording` → `live` → `stopped`; `degraded` is a flag next to the state, with reasons |

State changes: `ready` needs a Calibration with verdict `ok`; `live` needs `recording`. A unit that loses the link stays in its state
and keeps recording (FR-003, FR-006).

## Health record (every second, from each unit)

`batteryPercent`, `batteryMinutesLeft`, `storageFreeGB`, `temperatureC`, `analysisFps`, `droppedFrames`, `outboxSeconds`, `linkRttMs`.
Display rules (FR-022): warn at battery below 20 %, storage below 10 GB, temperature above the board's throttle point minus 5 °C,
`analysisFps` below 10, `outboxSeconds` above 60. A unit missing for 10 s is shown as lost (SC-008).

## Intrinsics (per camera and lens)

`cameraSerial`, `imageSize`, `matrix` (3×3), `distortion` (radial and tangential), `rmsPixels`, `date`. Valid until the lens or focus
changes. Stored with the unit's configuration.

## Calibration (per unit and match)

| Field | Meaning |
|---|---|
| `unitId`, `matchId` | |
| `rotation`, `translation` | camera in pitch coordinates |
| `pitch` | length and width in metres, measured from the lines (feature 007 rule) |
| `report` | lines found against expected, median and 90th-percentile deviation in pixels, verdict `ok` / `weak` / `failed` |
| `validFrom`, `validTo` | time range; a drift flag closes the range and opens a new one |
| `drift` | list of `{from, to, pixels}` flagged ranges (FR-010); while a range is open the unit is not used for positions and its extrinsics are re-estimated; it is used again when the verdict is `ok` |

Rules: the verdict is `ok` when the median deviation is at most 3 px and the 90th percentile at most 8 px at 3840 px width *(starting
values, tuned by Phase A)*; a `failed` unit is not published as a source.

## UnitResult (message, see contracts/unit-protocol.md)

`unitId`, `seq`, `frame`, `captureTime`, `late`, `persons[]` (`box`, `confidence`, `keypoints[17]` with `x`, `y`, `confidence`, `colourClass`),
`ballCandidates[]` (`x`, `y`, `radius`, `confidence`), `exposureMs`, `gain`.

## Crop (message, local network only)

`unitId`, `track` (the unit-local track number), `time`, `frame`, `box`, `facing` (`front`, `back`, `side`), `purpose` (`identity`, `number`),
`jpeg` (at most 60 kB). Per local track at most one crop per 2 s; a back crop only when the person faces away and is at least 120 px tall.
The average of results plus crops per unit stays at or below 4 Mbit/s (FR-005). The laptop processes a crop and discards it; nothing is stored.

## FusedFrame (inside fusion)

`time`, `entities[]`: `slot`, `team` (`a`, `b`, `referee`, `ball`), `position` (x, y, z), `skeleton` (20 joints, mm relative to the position),
`flags` (`inferred`, `late`, `notTracked`), `confidence`, `seenBy` (unit ids), `assignment` (an IdentityAssignment or none).

Rules: every skeleton passes the joint limits and the speed limit (FR-012); an entity that is briefly unseen keeps its slot and gets
`inferred` (FR-014); a ball without evidence is `notTracked`, never at an impossible position.

## LiveScene

A match folder as in feature 006 plus:

- `meta.live`: `{ version, segmentFrames: 5, fps: 25, startedAt, status: "live" | "ended", units: [id…], slots: { a: n, b: n, referee: n } }`;
- `live/seg-<index>.bin`: the segments of `contracts/live-scene.md`;
- after the match, consolidated `tracks.bin` and pose chunks (R10).

## Status flags (in the `status` message)

`coverage`: pitch areas of 5 m by 5 m seen by fewer than two units for more than 2 s. `lightPoor`: the detection confidence stays below
one half for 10 s. Both are starting values (FR-019), tuned by the pilot.

## EnrolmentRecord

| Field | Meaning |
|---|---|
| `id` | random, not derived from a name |
| `team`, `shirtNumber` | the identity key (feature 002); names are not required |
| `createdAt`, `rawImagesDeleteBy` | creation time; `createdAt` + 7 days (FR-028) |
| `rawImages` | paths of front and back images; empty once deleted |
| `identification` | the appearance vector and a version; derived data, no images |
| `consent` | `{ state: "recorded" \| "withdrawn", recordedAt, givenBy: "player" \| "guardian", withdrawnAt }` |
| `avatar` | `{ id, state, builtAt, acceptedAt, publishedAt, assets }`; `assets` = an atlas of 512 px (at most 100 kB, level low) and one of 1024 px (at most 300 kB, level standard) plus a small parameter file; the mesh comes from the template figure preset already in the viewer |

Avatar states: `captured` → `building` → `built` → `accepted` → `published`; a failed build returns to `captured`; withdrawn consent
moves everything to `deleted`. Rules: only `accepted` avatars are published; publishing needs `consent.state = recorded`; a player with
a newer record uses the newest valid one (FR-032); raw images are removed as soon as the operator accepts the avatar and no later than 7 days after
`createdAt`; a daily retention job removes unaccepted raw images once they are 6 days old so none reaches the seven-day limit; withdrawal removes avatar and identification from the working folder and from the relay within 24 hours (SC-014).

## IdentityAssignment

`track` (the entity slot), `enrolmentId` or none, `confidence` (0 to 100), `source` (`auto` | `operator`), `sinceFrame`, `flagged`.
Rules: below the confidence threshold *(starting value 70)* the assignment is none, the synthetic avatar is shown and the entity is
flagged; an operator assignment holds until the operator changes it and is written to the match so the refined scene uses it (FR-030).

## MatchAccess (on the relay)

`matchId`, `passwordHash` (scrypt, salt, parameters), `createdAt`, `rotatedAt`, `status` (`open`, `ended`), `accessEndedAt` (nullable), `failures` per address
(count, next allowed time). The password itself is never stored or logged.

## EvaluationReport (Phase A)

Per unit and candidate board: `detectionRate` by distance band, `ballRate`, `keypointRate`, `error3d` (median, 90th percentile) against the
references, `timeOffsetMs`, `analysisFps`, `powerWatts`, `temperatureC`, `verdict` against SC-005 and SC-006.
