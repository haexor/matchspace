# Research: Own Reference Instead of Veo

**Feature**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) | **As of**: 2026-11-23

The basis is the state after feature 002 (scenes 705 and 722 of the home match of 2026-11-01).

## R0 What still depends on Veo today

| Place | Veo share | Consequence |
|---|---|---|
| `jersey_eval.py` | Veo tracks are the truth, only players with a Veo number count; the depth offset to Veo is subtracted | becomes the second opinion (R4) |
| `veo_scene.py` without Veo | reads the base match `web/data/veo-2026-11-01`: match periods and kick-off in the video, clock, team names and colours, source, plus the movement data of all Veo players (discarded again right away in operation without Veo) | own match description (R7) |
| `veo_camera.py` | without hand points: Veo's clicked corners; **even with hand points** the fit starts at Veo's estimated camera position | own start (R6) |
| `veo_camera.read_veo` | lens data of the camera (focal length, distortion, position of the lenses) | stays: property of the camera (spec, assumptions) |
| Aerial image and backdrop | computed from the video, but stored in the folder of the Veo base match | move to the own match folder (R7) |

## R1 Finding disputed spots

**Measurement** on the raw tracks (boxes of the same lens overlap, spots with shared players merged):

| Scene | Occlusion spots (overlap > 0.1 / 0.3 / 0.5) | Tracks begin/end in the middle of the pitch |
|---|---|---|
| 705 | 23 / 31 / 20 | 33 of 76 ends |
| 722 | 12 / 15 / 30 | 44 of 88 ends |

- **Decision**: Reasons for a disputed spot:
  1. **Occlusion**: Boxes of two players of the same lens overlap by more than 30% of the smaller box;
  2. **Track end or start** in the middle of the pitch (more than 1 m inside the lines, not at the start or end of
     the scene);
  3. **Split or merge** from feature 002;
  4. **Check number**: every player with an assigned number, once, at the spot with the best back reading;
  5. **Number uncertain**: best number with confidence between 0.5 and 0.9 from at least 2 windows;
  6. **Veo sees differently** (only if Veo data is available): According to Veo, a player changes person for at
     least 1 s.

  Spots with shared players that are less than 1 s apart become one spot. A clip runs from 1.5 s before to 1.5 s
  after the spot.
- **Expectation**: 30–50 spots per scene. At 10 minutes that leaves 12–20 s per spot. That suffices if a
  confirmation is a single keypress. If SC-001 is missed, the spots are sorted by risk, and the measurement states
  what remains open.
- **Measured (T008)** after building `review_spots.py`:

  | Scene | Spots | of which occlusion / track end or start / split or merge / number / Veo / check | Involved per spot | Clips together |
  |---|---|---|---|---|
  | 705 | 77 | 56 / 24 / 6 / 10 / 4 / 5 | 1: 16, 2: 30, 3: 31 | 257 s |
  | 722 | 103 | 73 / 59 / 7 / 8 / – / 5 | 1: 13, 2: 25, 3: 65 | 367 s |

  Several reasons can fall on one spot. Sharpened compared with the first draft:
  - Merging happens only up to 6 s length and 3 involved; otherwise scrums grew into spots with over 20 players.
    First version: 6 involved (57 and 62 spots). After the feedback while marking ("more than 3 players is
    unfavourable") it is at most 3; larger scrums become several questions, at track ends per pair. That makes more
    but more manageable spots (77 and 103).
  - At track ends only tracks that themselves begin or end nearby count. Anyone who keeps running would have an
    occlusion in the case of a swap.
  - Spots without involved players before or after are dropped, because there is nothing to assign there.

  With 77 and 103 spots SC-001 (10 minutes) is missed as long as a question takes longer than 8 s. The occlusion
  threshold is adjustable (`OCCLUDE`); at 0.5 there would be about a third fewer occlusion spots.
- **Check spots**: 5 per scene, random across time and players from segments without a reason, with a fixed seed
  (repeatable). The question is: Is this the same person as 1.5 s earlier?
- **Alternatives considered**:
  - Mark every sample: rejected by the user (too much manual work).
  - Only contacts under 1.5 m (as in 002): about 100 per scene, too many.

## R2 Reference from answers

- **Decision**: The reference is the evaluation's assignment, corrected at the decided spots.
  - Each spot cuts the players involved into **segments** (before, after).
  - An answer links segments: "as proposed" means each player remains the same person. "Swapped" means the segments
    after the spot belong crosswise to the persons before. "Other person" means the segment after is nobody from
    before. At a track start, the user can assign the segment of an ending track of the same spot.
  - **Persons** are connected groups of linked segments (union-find). Segments without an answer remain their own
    person; that is the assumption "inconspicuous means correct".
  - "Unclear" takes the segments after the spot out of the measurement until a later answer links them again.
  - Numbers of a person: entered by the user, otherwise unknown.
- **Durability (FR-006)**: Answers store per segment the frame, lens and box of the first and last detection, plus
  the position in the frame. After a new evaluation, a segment is re-found via the boxes (same frame, overlap >
  50%). What cannot be re-found is reported and counts as open.
- **Rationale**: The measurement needs persons per detection. From a few answers at break points they can be derived
  completely, without marking every detection.

## R3 Review tool

- **Decision**: A small local web server from the Python standard library (`http.server`), bound only to
  `127.0.0.1`, and the review page (`/review` of the web app, built into `web/.output/public`) without foreign scripts:
  - **Server** (`tools/review_server.py`): serves the page, the scene video from `data/work/` with range requests
    (needed for seeking in the video), the spots as JSON, accepts answers and writes them immediately and
    atomically into the reference file.
  - **Page**: plays the clip of each spot in an endless loop (lens cropped and enlarged), draws the boxes of the
    people involved with letters (A, B, …) before and after. Answer by key: `Enter` as proposed, `V` swapped,
    `N`/`U` other person or unclear per track (first planned as `A`), digits for the number; `←`/`→` to browse.
  - **Video**: The scene videos are H.264, 2048 × 2048, 29.97 frames/s. Chromium and Firefox play that natively.
- **Rationale**: No new dependency (Ponytail guideline). Images stay on the computer, and the page loads nothing
  from the network. Answers do not have to be exported by hand.
- **Alternatives considered**:
  - **Plain page with file selection** (without a server): answers only via download, error-prone.
  - **Desktop interface** (OpenCV window): no convenient playback and zooming.
  - **Ready-made labelling tools** (CVAT, Label Studio): large, own data storage, image load; oversized for 30–50
    questions per scene.

## R4 Measuring against the own reference, Veo as a second opinion

- **Decision**:
  - Identity metrics are measured **per detection** (player of the evaluation → person of the reference), not via
    the position of the finished scene. Position accuracy thus plays no role for identity, and the blanket depth
    offset is dropped (FR-012).
  - Metrics as in feature 002: identities per person, wrongly assigned time, person switches ≥ 1 s, numbers
    (correct, wrong, unknown).
  - In addition come coverage (share of decided spots, "unclear") and the estimate from the check spots.
  - **Veo as a second column**: matching of the detections via their ground position (the raw ground points lie a
    median 0.3 m from Veo, without an offset). From this come the same metrics "according to Veo" and a list of the
    spots where Veo sees a different person than the reference.
- **Rationale**: Identity hangs on detections, not on metres. The offset of the finished scene is a separate
  question (R5).

## R5 Position check at pitch lines

**Feasibility** (ankle in the frame less than 1.5 pixels from a projected pitch line, confidence ≥ 0.5): 705 with
3454 hits in about 1100 events, 722 with 2598 hits in about 900 events. Most lie at the goal line, touchline, centre
circle and goal area.

- **Decision**:
  - **Line spot**: The lower ankle (the standing one) lies in the frame less than 1.5 pixels from a pitch line, is
    still over 3 frames (under 2 pixels of movement), and the line point is bright in the background image (the line
    is really visible there).
  - **True position**: the point of the line under the foot.
  - **Error per source**: distance of the position from this point, split into depth (viewing direction of the
    camera) and across it. Sources are the finished scene, the raw ground point (box bottom edge), the foot point
    from the joint points, and Veo (if available).
  - **Result**: median and spread per source. From this follows whether the offset of 0.9 m is an error of the
    scene. Per scene at most 3 spots per player and second are used, so that a few players do not dominate the
    result.
  - **Limit**: Body centre and standing foot lie up to about 0.3 m apart. On average over many spots this evens
    out; a fixed offset remains visible.
- **Consequence for the scene**: If the check shows a fixed depth error of the finished scene, it is fixed in the
  same feature (cause in `veo_scene.feet_on_ground`). Afterwards the check is repeated.
- **Control image**: Excerpts of some line spots in the scratchpad for viewing, never checked in.

### Result of the position check (T019)

`line_check.py` with 218 (705) and 176 (722) line spots. Error relative to the foot on the line, depth positive =
farther from the camera, median (spread 25th–75th percentile):

| Source | 705 | 722 |
|---|---|---|
| finished scene | +0.78 m (0.65) | +0.21 m (1.20) |
| foot point from joint points | +0.54 m (0.57) | +0.13 m (0.71) |
| box bottom edge (raw tracks) | −0.81 m (0.66) | −0.91 m (0.94) |
| Veo | −1.01 m (0.67) | −1.33 m (1.82) |

Per line (the far lines have coarser pixels in depth):

| Line | Distance | Box bottom edge | finished scene |
|---|---|---|---|
| centre circle | 43–45 m | −0.83 to −1.04 m (4.6–5.0 px below the foot) | +0.15 m (1.5–1.8 px) |
| penalty area, halfway line, arc | 42–51 m | −0.62 to −1.18 m | −0.06 to +0.41 m |
| far touchline | 66 m | −0.59 to −0.68 m | +0.87 to +0.95 m (1.8 px; 1 px ≈ 0.5 m) |
| goal area right (722, mostly goalkeeper) | 55 m | −1.76 m | −1.85 m |

- **Finding**: The finished scene is accurate to 0.1–0.4 m at the middle lines. Box bottom edge and Veo place the
  players about 1 m too close to the camera; the box reaches 4–5 pixels below the foot. The offset of about 0.9 m
  between scene and Veo from feature 002 is thus predominantly an error of Veo, not of the scene.
- **Control image**: 16 random line spots from 705 viewed. The boots stand on the line, the ankle lies 2–3 pixels
  above the sole, the box bottom edge 2–5 pixels below.
- **Limits**:
  - The spots are found via the ankle. If it itself lies one to two pixels off, that shifts the truth by about
    0.3–0.5 m. The control image speaks against this, a remainder stays.
  - On the far touchline many coaches and substitutes also stand.
  - The goal area on the right in 722 hangs almost only on the goalkeeper.
- **Consequence**: No correction of the scene (T020 is dropped). The measurement against Veo needs no blanket
  offset, because it matches via the raw ground points, which like Veo are based on the box bottom edge (R4).

## R6 Camera calibration without a Veo start

- **Decision**: The fit to the hand points starts without Veo's camera position. A coarse grid of possible camera
  positions is tried: height 4–15 m, distance behind the touchline 2–20 m, position along the line, view toward the
  pitch centre. For each start position only the hand points are fitted; the best position is the start for the
  existing refinement at the lines. Veo's clicked corners are dropped; without hand points the tool aborts with a
  clear message.
- **Acceptance criterion**: For the home match of 2026-11-01 the new camera lies at most 0.1 m and 0.1° from the
  current one, and the line error is the same.
- **Alternatives considered**: Compute the position directly from the lens geometry (PnP per lens). That requires
  converting the own distortion model; the grid is simpler and robust.

## R7 Own match description

- **Decision**: `match.json` per recording, local under `data/work/<recording>/`:

  ```json
  {"name": "U15, 2026-11-01",
   "teams": {"own": {"name": "Own", "color": "#d7263d"}, "opponent": {"name": "Opponent", "color": "#1f9d55"},
             "referee": {"name": "Referee", "color": "#f2c200"}},
   "periods": [{"id": 1, "videoStartS": 126, "clockStartS": 0}, {"id": 2, "videoStartS": 3434, "clockStartS": 2400}]}
  ```

  - `tools/own_match.py` creates from it and from `camera.json` (pitch dimensions) an own match folder,
    `web/data/<spiel>/meta.json`, without movement data.
  - `veo_ground.py` and `veo_backdrop.py` write the aerial image and backdrop there as before.
  - `veo_scene.py` in operation without Veo reads only this description, no Veo movement data.
- **Kick-off times**: The user enters the video second of the kick-off for each half once. For the home match of
  2026-11-01 the values are confirmed against the video, not taken over from Veo.

## R8 Proof "without Veo"

- **Decision**: A check run starts the evaluation with a Python audit hook (`sys.addaudithook`). It aborts as soon
  as a file under `data/raw/veo/` or in the Veo base match is opened. The folder is named explicitly, not via a name
  pattern, because scene folders also begin with `veo-`. This proves that nothing is read from Veo, without moving
  raw data. For the evaluation of a scene nothing is needed from `data/raw/veo/`; calibration, aerial image and
  backdrop read the recording itself (panorama video, lens data) with explicit permission.
- **Comparison**: Position, players and numbers of the scene match the run with the Veo base match (checksum of
  `tracks.bin`); the clock in `meta.json` shows the same match time.

### Result (T026, T027)

- **Calibration without a Veo start**: The start from the grid (48 positions) yields for the home match of
  2026-11-01 the same camera as before: 0.000 m position, 0.000° rotation, line error the same (median 0.30 px, 90%
  under 0.97 px), 17 s computing time.
- **Own match folder** `web/data/match-2026-11-01`: created from `match.json` and the camera. Aerial image and
  backdrop were computed in the check run; only the panorama video was released. Duration 13 s.
- **Scenes without Veo** (check run with the Veo base match and `data/raw/veo/` blocked): Both scenes run through
  without opening a Veo file.
  - With the same camera, `tracks.bin` is bit-identical to the run with the Veo base match (705 `ea41a118…`,
    722 `640d9142…`). Clock, teams, players and numbers are the same.
  - With the newly calibrated camera (differences around 1e-10), positions deviate by at most 3 cm, only 0.2% of
    the player frames by more than 1 cm. Players and numbers are the same.
- **Confirmed** (user, 2026-11-23): The kick-off times in `match.json` (126 s and 3434 s) came from Veo and are
  correct. The panorama in the raw data only starts at second 600, so I could not check them myself.

## R9 Tests

- `unittest` as before:
  - **Finding spots**: with artificial players (overlap, track end in the middle of the pitch, not at the edge,
    merging, check spots repeatable).
  - **Reference**: "as proposed", "swapped", "other person", "unclear", assigning the track start to an ending
    track, re-finding after a new evaluation.
  - **Measurement**: metrics from the reference, without and with an artificial Veo column.
  - **Position check**: artificial camera, foot on a line with a known offset.
  - **Match description**: clock and periods; no reading of Veo files (audit hook).
  - **Server**: range request, saving an answer, only `127.0.0.1`, no paths outside allowed folders.
- The page is checked by hand and with a screenshot in the scratchpad.

## R10 Privacy

- The reference file contains only frame, lens, box, position, role, neutral label, number and answer. It lies under
  `data/work/` (not checked in).
- The server serves video only from `data/work/` and only to `127.0.0.1`. The page loads no foreign scripts, fonts
  or images.
- Screenshots for checking only in the scratchpad.

## R11 Learned match feature and merge costs

- **Question**: Can the appearance be improved so that teammates in the same shirt are told apart better?
- **Measurement** (8 detections each as a piece, pairs of the same person against pairs of different teammates,
  discriminative power AUC; 0.5 chance, 1.0 perfect):

  | Scene | Image features as before | Team share subtracted | learned in the match (half 1 → half 2) |
  |---|---|---|---|
  | 705 | 0.78–0.86 | 0.81 | 0.96 |
  | 722 | 0.78–0.82 | 0.81 | 0.94 |

  Learning is done with a linear discriminant analysis (`appearance.learn_fingerprint`) on the chains of the first
  merge pass with at least 40 detections. The cosine of the same person stays at about 0.88, that of a different
  teammate falls from 0.74–0.78 to 0.22–0.38. The weight `LOOK_WEIGHT` therefore stays unchanged.
- **Limits of the measurement**: The labelling comes from our own tracks, and the pieces lie close together in time.
  That fits merging across short gaps, but overestimates the discriminative power somewhat.
- **Effect on the merges** (second pass in `own_scene.split_and_link`): In both scenes the same merges arise as
  without the learned feature (705: 4, 722: 2; 38 and 49 players). Wrong candidates become more expensive: In 722
  the open ends with a candidate below the maximum price fall from 13 to 10. More tracks are not merged as a result.
  What remains of the scenes are tracks that switch between the teams (merges across teams are forbidden) and real
  ambiguities.
- **Decision**: The learned feature stays as protection against wrong merges. Whether it prevents errors will only
  be shown by the measurement against the own reference.

## R12 Known limit: switch between the teams (not pursued further)

- At a contact of two opponents (722, frame 151 to 547) the evaluation's track swaps the person twice. The correct
  merges (end at frame 151 to start at frame 159, gap 0.27 s, 1.2 m) cost 3.4 to 4.4 instead of at most 2.5: path
  1.2 to 1.5, plus 1.4 to 2.7 for appearance and size. At the contact both boxes overlap, the image excerpts then
  contain both people, and the appearance is unreliable there.
- Obvious remedies: average appearance only from unoccluded detections, or at contacts leave out appearance and size
  and merge only by path and shirt colour.
- **Decision**: This is not pursued further. The pitch and the perspective are a single one; with cameras from other
  angles, occlusions and contacts disappear or can be resolved via the second view. What remains is decided by the
  own reference (marking).

## R13 Appearance against the answers by hand; automatic swap step rejected

- **Measurement**: On 57 assignments from the first 29 answers (scene 705, occlusions with at least two involved
  before) it was checked which box from before is most similar to the appearance of a box afterwards. The match
  feature (R11) hit the answer in 51 cases (89%), with learning and testing on separate scene halves in 52 (91%),
  with a gap between best and second-best candidate of 0.3 or more in 32 of 32. The image features as before hit
  in 47 (82%).
- **Attempt**: `split_by_look`, a step that separates two teammates at a contact or a frame occlusion if both look
  more similar to the other's before afterwards. In 705 it found not a single swap in 39 encounters and did not
  change the agreement with the answers (55 agree, 14 do not). Rejected, the code was not adopted.
- **What remains unclear**: Some of the 14 deviations lie where a player has no box at all for over a second; others
  stem from the time of the ambiguous wording of the question (boxes instead of persons).
- **Caution**: The match feature supplies the merges at the same time and could pre-fill the reference. Then the
  reference no longer independently checks what the feature achieves.

## R14 Answering clear spots automatically (decision of the user)

- **Decision** (2026-11-23): The user wants to decide only unclear things, preferably nothing by hand. The
  evaluation therefore answers spots with at least two involved before by itself if each box afterwards looks at
  least 0.3 (cosine of the learned image features) more similar to one box from before than to all the others
  (`tools/auto_answer.py`). The answer carries the origin `auto`; answers by hand always take precedence and are
  never overwritten. Automatic answers are re-determined with every new evaluation.
- **Never automatic**: check spots (they are meant to check independently), number spots, spots with only one
  involved before, and all with too small a gap. They stay open and are excluded from the measurement. The report
  states count and share (`reference.auto`, `byHand`, `open`).
- **Price**: The same feature takes part in deciding when merging. At these spots the reference no longer checks the
  appearance independently, everything else it still does. Without hand answers the estimate from the check spots
  is not possible.

## R15 Measurement against the own reference (T016)

Coverage of the reference (scene 705: regenerated after the changes to merging and colour separation):

| Scene | Spots | automatic | by hand | open |
|---|---|---|---|---|
| 705 | 71 | 17 | 27 | 27 |
| 722 | 99 | 26 | 0 | 73 |

Metrics (`jersey_eval.py`, same values under `own` with and without `--veo`):

| Scene | Identities per person | wrongly assigned time | Switches | Players with number, of which wrong |
|---|---|---|---|---|
| 705, according to own reference | 1.14 | 5.2% | 6 | 6, of which 0 |
| 705, according to Veo (second opinion) | 2.0 | 5.4% | 5 | (13 contradictions with the reference) |
| 722, according to own reference | 1.0 | 11.2% | 11 | 7, of which 0 |
| 722, according to Veo (second opinion) | 2.0 | 3.9% | 3 | (13 contradictions with the reference) |

**Assessment, honestly:**
- The figures are only weakly reliable. In 722 only 26 of 99 spots are decided so far, none by hand. The 11.2% go
  back to a single automatic answer (18.5 s, end and start). In 705 all 9 answers that change the evaluation's
  proposal date from the time of the ambiguous wording of the question (boxes instead of persons).
- "Identities per person" against the own reference is not comparable with the 2.2 from feature 002: The earlier
  figure was against Veo, which itself carries every person under two numbers (here 2.0).
- The comparison values from feature 002 against Veo (705: 5.8%, 722: 2.9% wrong time) and the current ones against
  Veo (5.4% and 3.9%) are close together. The own reference confirms the order of magnitude in 705 and does not yet
  deliver a reliable figure for 722.
- Open: Check spots (5 per scene) and number spots are never automatic; without hand answers there is therefore no
  estimate for errors outside the spots and no repeat test (SC-004).

## R16 Quickstart walked through (T031)

| Step | Result |
|---|---|
| 0 Tests | 176 green |
| 1 Camera and match folder without Veo | achieved: camera 0.000 m and 0.000° from `camera.json` (17 s), match folder without movement data |
| 2 Scenes without Veo | achieved: check run without Veo access, result bit-identical with the same camera |
| 3 Decide spots | **solved differently**: clear spots are answered by the evaluation (R14); manual work voluntary |
| 4 Measure | achieved (R15); `reference.open` is **not** 0: 27 (705) and 73 (722) |
| 5 Position at pitch lines | achieved: 218 and 176 line spots, the scene is accurate to 0.1–0.4 m at the middle lines (R5) |
| 6 Privacy | achieved: nothing under `data/` checked in; the reference contains only `scene`, `identityStamp`, `spots`, `answers`, `seed` |

**Missed goals:**
- SC-001 (at most 10 minutes of marking per scene): not measured. 77 and 103 spots were too many, hence the switch
  to automatic answers; the user did not want to assign.
- SC-004 (repeatability of the answers by hand): not measured, there are no repetitions.
- Estimate of the errors outside the spots from the check spots: not possible, the 5 check spots per scene are open.
- Kick-off times (T023): Confirmed by the user after completing the quickstart (126 s and 3434 s); before that they
  were unconfirmed values from Veo, and the panorama video in the raw data only starts at second 600.
