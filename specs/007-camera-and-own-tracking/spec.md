# Feature Specification: Camera Calibration and Own Player Tracking from the Video

**Status**: implemented; specification written retroactively on 2026-11-28 from the code. Partly: the colour layer is tied to
one match's colours (FR-008) and own tracking exists only per scene (FR-020).

**Scope**: The coach films a match with one panorama camera made of two stacked lens images; everything MatchSpace knows
about where players stand must come from that video. This group yields a calibrated camera with the measured pitch size,
person boxes with a coarse shirt colour, player tracks on the ground in metres, a first decision on teams, goalkeepers and
non-players, physically possible paths, and the means to prove that no third-party position data was used. The vendor's
position data stays only as a second opinion and as the old path for whole-match viewer data.

**Related**: [ADR 0001](../../docs/adr/0001-shirt-numbers-without-third-party-data.md),
[ADR 0002](../../docs/adr/0002-identity-without-third-party-data.md), [ADR 0003](../../docs/adr/0003-own-reference.md),
[001](../001-shirt-numbers/spec.md), [002](../002-player-identity/spec.md), [003](../003-own-reference/spec.md) (its FR-011,
FR-013, FR-014 are realised by files named here), [match description](../003-own-reference/contracts/match-description.md).

**Boundary**: Shirt numbers (001), identity linking (002) and the own reference (003) are specified there. This one covers
what they start from (camera, detections, raw tracks, first team decision in `tools/own_scene.py`) and the independence checks.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Calibrate the camera on the pitch lines (Priority: P1)

From the video and a short list of hand-read points, the system finds where the camera stands, where it looks, and how
long and wide the pitch is. Nothing is carried over from another match.

**Why this priority**: Every ground position, distance and speed depends on it; a wrong pitch length scales every metre.

**Independent Test**: Calibrate a recording; open the check image (standard pitch over the video) and read the statistics.

**Acceptance Scenarios**:

1. **Given** a recording, about 19 hand-read points per lens and the lens data, **When** the calibration runs, **Then** a
   camera file with pitch size, camera position and orientation and lens mapping is written, with the number of standard
   lines found and how far traced line points lie from them.
2. **Given** a standard line is found in neither lens, or 90 % of line points deviate by more than 2 px, **When** it
   finishes, **Then** a warning names the missing lines and the deviation; the file is still written.

### User Story 2 - Track players on the ground and decide who is a player (Priority: P1)

For a short scene, people are detected in every frame of both lens images, given a shirt colour and followed as tracks on
the pitch in metres. Substitutes, coaches, spectators and non-team bibs are dropped, goalkeepers (no team colour) are
found, and named tracks go to the identity stages of 002. A player hidden for a moment keeps his track.

**Why this priority**: Tracks are the raw material of identity, numbers, poses and ball contacts.

**Independent Test**: Run detection, colour and tracking on a scene video; list tracks per team and length; spot-check.

**Acceptance Scenarios**:

1. **Given** a person in the overlap of both lenses, **When** detections become ground points, **Then** he counts once.
2. **Given** a player hidden for under 1 s, **When** tracking runs, **Then** the track continues; after more than 1 s it
   ends, and a later piece may be stitched on (FR-011). A path faster than 12 m/s is interrupted, not flown across.
3. **Given** a track of unknown colour at least 1.5 m inside the lines for at least 5 s, **Then** it is a goalkeeper of
   the team whose outfield players stand on average closer to his goal; a track of known colour outside the lines is
   dropped.

### User Story 3 - Prove independence from third-party data; measure position accuracy (Priority: P2)

The operator wants evidence that a scene was computed without the vendor's position files, and a number for how far the
computed ground position is from the truth.

**Why this priority**: Without proof and measurement, "everything comes from the video" is only a claim.

**Independent Test**: Run a tool in the check run with the vendor's folder forbidden; run the position check on a scene.

**Acceptance Scenarios**:

1. **Given** a tool that opens a file under the forbidden folder, **When** it runs in the check run, **Then** it aborts with
   an error naming the file.
2. **Given** a finished scene, **When** the position check runs, **Then** it reports per source the line spots, the median
   depth error with spread and the median across error.

### Edge Cases

- **Panorama fold**: below a sensor row the image is compressed about two-fold vertically; the lens mapping carries a kink
  row and a compression. **Kerb behind an outer line**: only the first line from the inside counts. **Behind the lens or
  above the horizon**: projection gives NaN. **Unknown colour (-1)**: never stitches; only way to become a goalkeeper.

## Requirements *(mandatory)*

### Functional Requirements

**Camera calibration** (`tools/veo_camera.py`)

- **FR-001**: Per recording the system MUST determine camera position, orientation, pitch length and width from the video
  and write `pitch`, `position`, `rotation`, `lensSize`, per lens `R`, `t`, `K`, `dist`, `map`, and a `fit` block. World
  coordinates: metres, origin at the centre spot, x along the pitch, y away from the camera, z up.
- **FR-002**: Inputs MUST be the video (or a finished background image), hand-picked points per lens and the lens data
  (focal length, distortion, lens alignment) from the vendor's alignment file. The vendor's camera position and clicked
  corners MUST NOT be used (ADR 0003 items 6, 7). The background is the median of 41 frames spread evenly.
- **FR-003**: The start MUST be a grid of 48 camera positions (heights 4, 6, 9, 13 m; 3, 8, 14, 20 m behind the touchline;
  along it -15, 0, 15 m) with an assumed pitch of `START_LENGTH` 92 × `START_WIDTH` 55 m, each fitted to the hand points
  only; the lowest median error wins.
- **FR-004**: The system MUST estimate per lens the mapping from sensor image to image half (offset, scale per axis, kink
  row, compression) and refine it with camera and pitch size in five passes of line-search width 12, 8, 5, 4, 4 px.
- **FR-005**: Each standard line MUST stay assigned to its own standard line while traced; a point counts only with contrast
  of at least `PEAK` 10 against both sides (counted at most `CLIP` 25), a sideways jump costs `JUMP` 100 per grid step. The
  scale comes from the standardised sizes (goal 7.32 × 2.44 m, centre circle 9.15 m, penalty area 16.5 × 40.32 m, goal area
  5.5 × 18.32 m); only pitch length and width are fitted.
- **FR-006**: The report MUST give lines found against expected, median and 90th-percentile deviation in pixels, hand-point
  error, and per lens median and 90th percentile on the ground in cm. It MUST warn if a line is missing or the 90th
  percentile exceeds 2.0 px, and still write the result. A check image MAY be written.

**Detection and colour** (`tools/veo_detect.py`, `tools/veo_colors.py`)

- **FR-007**: Detection MUST run on both lens images of each processed frame (YOLO11m, class person, confidence from 0.2,
  image size 2048, default one frame per second) and write boxes in lens pixels with confidence, frame rate and lens size.
- **FR-008**: Each box MUST get a sixth value, the shirt colour: 0 red, 1 green, 2 yellow, -1 other, from the hue of the
  upper body (18–50 % of box height, middle half of the width; vivid pixels, saturation above 110 and value above 70, must
  be at least 20 % of the region, the winning class share above 20 %).
  *Partly met: the three hue ranges are fixed in code (`RANGES`); other shirt colours become -1.*

**Tracking** (`tools/track_players.py`)

- **FR-009**: Ground points MUST be the bottom centre of each box projected onto the grass. People above the horizon or more
  than `MARGIN` 2 m outside the pitch, and boxes with at least `INSIDE` 70 % of their area inside a larger box of the same
  lens, MUST be dropped. The same person in both lenses (closer than `SAME_PERSON` 1.3 m, same or unknown colour) MUST
  count once, with the taller box.
- **FR-010**: Tracks MUST be predicted by a constant-velocity Kalman filter (`ACCEL` 6 m/s²) with measurement noise
  `SIGMA_ACROSS` 0.12 m across and `SIGMA_DEPTH` 0.35 m along the viewing direction. Per frame, detections and tracks are
  matched at smallest total cost (distance in units of uncertainty, gate `GATE` 3.5); a different known shirt colour adds
  `COLOUR_COST` 4.
- **FR-011**: A track MUST count only after `CONFIRM` 5 hits within `CONFIRM_WITHIN` 8 frames (otherwise dropped, and ended
  after 2 missed frames); a confirmed track coasts at most `MAX_COAST` 1.0 s. Tracks closer than `DUPLICATE` 0.6 m for
  `DUPLICATE_S` 0.5 s with compatible colour are one person. Pieces of the same known colour are stitched if the gap is at
  most `STITCH_GAP` 3 s and the distance at most `STITCH_SPEED` 5 m/s times the gap plus 1 m, best pair first. Tracks
  shorter than `MIN_TRACK` 1 s MUST be discarded.
- **FR-012**: Tracking MUST NOT use shirt numbers or appearance. Within one colour class, if the mean hue of tracks falls
  into two groups (Otsu split; at least 4 tracks; means more than 3.5 hue apart; split explains over 60 % of variance), the
  group with fewer measured frames MUST be treated as not a team (substitutes' bibs).

**Team and goalkeeper decision, handover** (`tools/own_scene.py`)

- **FR-013**: A track whose median position is outside the lines MUST NOT count; a track of unknown colour must lie
  `KEEPER_INSIDE` 1.5 m inside. An unknown-colour track on the pitch for at least `KEEPER_MIN` 5 s MUST become a goalkeeper
  of the team (colour 0 own, 1 opponent; 2 is referee) whose outfield players' mean x is closer to his goal; with no
  outfield players he becomes "own".
- **FR-014**: Players without a number MUST be named from `OWN_ID` 1000 upward per team (viewer label `TW` for the keeper,
  `S<n>` otherwise, no number), so names never collide with numbers 1–99. Two tracks of one team closer than `OWN_SAME`
  0.6 m in a frame MUST be reduced to one: the merely bridged one yields, if both are measured the one with fewer frames.
- **FR-015**: `{det}.identity.json` MUST hold per player team, keeper flag, number and detections (frame, lens, box), plus
  split and link events, numbers and a 16-hex stamp, and MUST NOT hold positions or image data. Splitting, linking and
  voting that fill it are 001 and 002.

**Physical paths** (`tools/track_limits.py`)

- **FR-016**: A path MUST be interrupted where it would be faster than `TELEPORT` 12 m/s (2 frames either side cleared;
  remainders under `MIN_PIECE` 0.5 s dropped). Each piece of at least 6 frames MUST be smoothed only as far as needed so that
  speed stays at most `V_MAX` 8.7 m/s and acceleration (over ±`A_SPAN` 0.2 s) at most `A_MAX` 8 m/s². Gaps created are closed
  by `tools/scene_fill.py` in the scene pipeline, not here. *Partly met: the loop stops after 80 passes regardless.*

**Independence and checks** (`tools/own_match.py`, `tools/no_veo_check.py`, `tools/line_check.py`)

- **FR-017**: The match description MUST hold exactly name, teams (own, opponent, referee, each with name and `#rrggbb`
  colour) and ascending periods (id, kick-off second in the video, clock at kick-off), else be refused. The match folder MUST
  hold format `matchspace-track` v1, 25 fps, 0 frames, only the ball and the camera's pitch size, and keep an existing aerial
  image and backdrop on re-run. A scene's clock comes from the last kick-off before it; earlier than the first is refused.
- **FR-018**: The check run MUST abort when the tool opens, lists or scans a file or folder under `data/raw/veo/` or another
  forbidden folder (unless allowed) and MUST refuse forbidden paths given as arguments up front; folders that merely have
  "veo" in their name are not blocked. *Partly met: the guarantee covers the accesses the hook sees (Python `open`,
  `os.listdir`, `os.scandir`); files opened in native code (e.g. OpenCV reading a video) are not recognisable.*
- **FR-019**: A line spot MUST need the lower ankle (keypoint confidence at least 0.5) within `NEAR_PX` 1.5 px of a standard
  line projected at `ANKLE_HEIGHT` 0.07 m, moved at most `STILL_PX` 2 px against the frames before and after, the line at
  least `BRIGHT` 12 brighter than its surroundings in the background image, and at most `PER_SECOND` 3 spots per player and
  second. The report MUST give per source (finished scene, box bottom edge, feet from keypoints, optionally the vendor's
  data) spots, median depth error (positive = farther) with spread, and median across error, in a private report file.

**Third-party path, detector comparison, body colour** (`veo_align`, `veo_tracks`, `convert_veo`, `detector_bench`,
`detector_fusion`, `body_colour`)

- **FR-020**: Own tracking MUST be able to replace the vendor path for whole-match viewer data.
  *Not met: own tracking runs per scene; whole-match data still comes from `tools/convert_veo.py` (README step 4).*
- **FR-021**: The vendor's position shares MUST convert to metres via a homography fitted to our detections (gates 3.0, 2.0,
  1.5, 1.5 m; time offset searched within ±1.2 s in 0.2 s steps). `tools/convert_veo.py` upsamples to 25 Hz (Catmull-Rom) and
  leaves gaps over `MAX_GAP_S` 1.3 s open. These modules MUST NOT be loaded when a scene runs without Veo
  (`tests/test_no_veo_check.py`).
- **FR-022**: The detector comparison MUST measure methods by the resulting tracking and offer a confidence filter, tiles with
  a flush last tile, suppression at IoU 0.5, merging of two detections (IoU at least `SAME_BOX_IOU` 0.55 averaged;
  single-model boxes from `SINGLE_CONF` 0.5) and filling ball gaps only where reachable (`MAX_SPEED` 35 m/s + 0.7 m).
- **FR-023**: Body readings MUST get a shirt colour for team assignment: chromaticity of the trunk quadrilateral shrunk to
  `SHRINK` 0.6, ignoring pixels with R+G+B below `MIN_BRIGHT` 120. The team reference is the median over readings with no
  other player within `ISOLATION_M` 3 m, needing `MIN_ROWS` 10; the referee is no reference.

### Key Entities

- **Camera file** (`camera.json`): pitch size, camera position and rotation, lens size, per lens rotation, offset, intrinsics,
  distortion, sensor-to-half map, `fit`; **hand points** (`landmarks.json`). **Detections** (`*.det.json`): fps, lens size,
  per frame and lens boxes (x1, y1, x2, y2, confidence, colour class); sidecars `*.keypoints.npz`, `*.identity.json`.
  **Track**; **match description** (`spiel.json`); **own match folder**; **line spot**; **scene tracks** (`tracks.bin`).

## Success Criteria *(mandatory)*

- **SC-001**: Standard lines lie on average about 0.2 px from the model, 3–4 cm on the ground (README). The grid start gave
  the same camera as the vendor start: 0.000 m and 0.000° difference, line error median 0.30 px, 90 % under 0.97 px, 17 s
  (`specs/003-own-reference/research.md` R8). The reference pitch measures 90.0 × 55.0 m; one vendor corner lay 7 m off (README).
- **SC-002**: Tracking against the vendor's data as second opinion, scenes 705 and 722, YOLO11m: coverage 94 % and 91 %,
  purity 93 % and 90 %, 7 and 7 identity switches (README); about 2.2 identities per player before linking (ADR 0002).
- **SC-003**: Ground position, scenes 705 and 722: the finished scene is accurate to 0.1–0.4 m at the central lines; the box
  bottom edge (median −0.81 m and −0.91 m, 218 and 176 line spots) and the vendor's data lie about 1 m too close to the
  camera; at the far touchline 1 px is about 0.5 m in depth (ADR 0003, research R5).
- **SC-004**: Without Veo, `tracks.bin` of both reference scenes was bit-identical to the run with the vendor base match;
  with the newly calibrated camera positions differ by at most 3 cm (research R8).
- **SC-005**: Vendor path speeds reached 166 m/s before limiting (README). Speeds after `track_limits.py` and the accuracy
  of colour classes, goalkeeper and bib decisions: *not measured.*

## Implementation map

| File | Responsibility | Tests |
|---|---|---|
| `tools/veo_camera.py` | Camera model, line tracing, calibration, pitch size, projection API | none for the fit; `test_line_check`, `test_scene_reference` use `project` |
| `tools/veo_detect.py`, `tools/veo_colors.py` | Person boxes per lens (YOLO11m); shirt colour class per box | none |
| `tools/body_colour.py` | Trunk chromaticity per body reading, team reference colours | `tests/test_body_pose.py` |
| `tools/track_players.py` | Ground points, Kalman tracking, stitching, bib split, vendor comparison | `tests/test_jersey_eval.py` (`match_reference` only) |
| `tools/track_limits.py` | Splitting jumps, speed and acceleration limits | none |
| `tools/own_scene.py` | Team, goalkeeper, non-player decision, naming, identity file; ball helpers (ball group) | `tests/test_own_scene.py` |
| `tools/own_match.py`, `tools/no_veo_check.py` | Match description check, own match folder, scene clock; audit-hook run proving no vendor file is opened | `tests/test_own_match.py`, `tests/test_no_veo_check.py` |
| `tools/line_check.py` | Ground position check at foot-on-line spots | `tests/test_line_check.py` (helpers only) |
| `tools/veo_align.py`, `tools/veo_tracks.py` | Vendor shares to real pitch, time offset; vendor tracks in metres | `tests/test_veo_tracks.py` (number vote only) |
| `tools/convert_veo.py` | Vendor export to viewer track format (third-party path) | none |
| `tools/detector_bench.py`, `tools/detector_fusion.py` | Tiled and RF-DETR detection, measuring; confidence filter, tiles, suppression, merging | `tests/test_detector_fusion.py` (fusion only) |

## Known gaps and deviations

- **Colour layer fixed to one match.** `veo_colors.RANGES` knows red, green, yellow only, and `own_scene.TEAM_OF_COLOUR` maps
  0 to own, 1 to opponent, 2 to referee ("red = us"). Features 001 and 002 require independence from particular shirt
  colours (FR-010 of both); that holds for number reading and linking, not for this first stage. Colours in `spiel.json`
  are display only.
- **No own tracking for whole matches.** FR-020: whole-match viewer data still comes from `convert_veo.py` with the vendor's
  positions, numbers and teams, against the decision that everything comes from the video; `veo_scene.py` is for short scenes.
- **Raw track bias.** `track_players` uses the box bottom edge, about 1 m too close to the camera (research R5); the
  correction (position from keypoints) lives in `scene_positions.py`, so code on raw tracks (matching, `drop_same_place`,
  the 1.3 m and 0.6 m gates) carries it. `veo_align` fits the vendor's data to the same biased points, so both agree by
  construction (README "0.2 m") while both are too close.
- **Calibration depends on manual and vendor inputs.** Hand-picked points are mandatory; `read_veo` still reads the vendor's
  alignment file for lens data and refuses unknown distortion terms; own cameras need their own lens calibration (ADR 0003
  item 7), not built. `MAP_START` was measured on one recording, the pitch is assumed standard, a poor fit only warns and
  nothing downstream reads the `fit` block. The fit, line tracing and start grid have no unit test; only the explained
  stops (unreadable video or image, missing or too few hand-picked points, no line found, failed least squares) are tested
  (`tests/test_veo_camera_failures.py`).
- **Detector.** `veo_detect.py` loads `models/yolo11m.pt` and cannot switch without editing. The README comparison found
  YOLO26m with fewer identity switches (1 and 5 against 7 and 7), yet nothing was switched; weights are AGPL-3.0. The
  comparison (`detector_bench`, `track_players.compare_veo`) scores against vendor positions, which ADR 0003 calls biased by
  about 1 m, on two scenes where 1–2 points are noise; SAHI and RF-DETR need an outside environment. No tests for either.
- **`track_limits.physical` is best effort.** It stops after 80 passes even if the limits still fail, leaves pieces under 6
  frames unchanged, and `main` rewrites `tracks.bin` in place without backup. No test. The figure vanishes at jumps until
  `scene_fill` closes the gap; the docstring says "disappears briefly".
- **Dead or duplicated code.** `body_colour.COLOUR_W` is unused (the weight is a default in `body_pose.assign_rows`); the
  25 Hz-index-to-video-frame conversion is repeated in four modules; `veo_colors` rewrites the detection file in place.
- **Untested logic.** Kalman tracking, stitching, bib splitting, the team and goalkeeper decision (`own_identities`,
  `split_and_link`, `with_numbers`). `no_veo_check` sees Python opens only, not videos opened by C code.
- **Language and tuning.** The camera file's explanatory text, the match folder note and the labels in `convert_veo` are
  German (planned rename). The reasons for `ACCEL`, `GATE`, `SIGMA_*` and the stitch limits are recorded nowhere.

## Assumptions

- One panorama of two stacked lens images; a standard full-size pitch with white lines; a fixed camera, one calibration per
  match; the coach supplies hand-read points and kick-off seconds once per recording.
- Players are 55 to 125 px tall; colour classes work at this size, shirt colour separation between teammates does not
  (ADR 0002), which is why identity belongs to 002. Frames, images and crops stay local.

## Open questions

1. Should colour classes be learned from the video instead of fixed hue ranges, so a new match needs no code change?
2. Should production use the detector with fewer identity switches, or keep the current one for licence reasons?
