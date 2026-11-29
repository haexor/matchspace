# Feature Specification: Scene Pipeline (video scene to positions and body poses)

**Status**: implemented; specification written retroactively on 2026-11-28 from the code

**Scope**: A coach has chosen a short scene (about 10 to 30 seconds, see feature 005) from the panorama video. This
feature turns it into what the viewer plays: per player a ground path and a complete, physically possible skeleton in
every frame, plus the ball path, as a scene folder (`tracks.bin`, `poses/`, `meta.json`). One entry point
(`tools/veo_scene.py`) runs the stages in two modes: without third-party position data (the primary mode: everything is
derived from the video) and with the camera vendor's position data (shirt numbers and gap filler, never the truth). A last
stage closes every gap so that nothing vanishes and reappears. Internals of pose estimation, ball, tracking and
appearance belong to other features; only how the pipeline calls them and what it expects back is specified here.

**Related**: [004-split-large-files](../004-split-large-files/spec.md) (how the former 900-line script was cut into
stages), [005-best-scenes](../005-best-scenes/spec.md) (scene selection, `tools/scene_finder.py` and
`tools/scene_quality.py`: not re-specified), [001-shirt-numbers](../001-shirt-numbers/spec.md) and
[ADR 0001](../../docs/adr/0001-shirt-numbers-without-third-party-data.md) (no third-party code or data in the own mode),
[002-player-identity](../002-player-identity/spec.md), [README](../../README.md),
[Experiment 36](../../docs/texture-alignment/README.md) (gap filling).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Compute a scene from the video alone (Priority: P1)

The coach has a scene video, its detections, the camera model and a base match folder (pitch images, teams, clock). He
computes the scene without third-party position data and gets a scene folder the viewer can open. Players are tracked
and their shirt numbers read from the video; unreadable numbers stay unknown.

**Why this priority**: The project derives everything from the video; third-party data is a second opinion at most.

**Independent Test**: Run the entry point in this mode under `tools/no_veo_check.py` (which audits file opens) and check
that the output folder holds `tracks.bin`, `poses/` and `meta.json`, and that no third-party file was opened.

**Acceptance Scenarios**:

1. **Given** video, detections and camera, **When** computed in this mode, **Then** the players are the own tracks, the
   entity list is rebuilt from them plus one ball entity, and of the base match only pitch, backdrop, teams, periods and
   clock are taken over (movement data is not read).
2. **Given** this mode, **When** the module is imported, **Then** no third-party track code is loaded
   (`tests/test_no_veo_check.py`).
3. **Given** a finished run, **When** `meta.json` is read, **Then** it gives the share of player frames read from the
   video (`poses.estimatedShare`).

### User Story 2 - Compute the same scene with third-party position data (Priority: P2)

For comparison, the coach passes the vendor export and its alignment. The vendor tracks supply shirt numbers and fill
gaps; positions are still measured from the video.

**Why this priority**: the original mode, still useful as a second opinion.

**Independent Test**: Compute one scene in both modes; the printed statistics give the distance between vendor position
and our foot point (median and 90th percentile).

**Acceptance Scenarios**:

1. **Given** vendor data, **When** boxes are assigned, **Then** a chain gets a number only when a majority of the single
   assignments in a time window agree (FR-005); with no assignable box at all the run stops with a message.
2. **Given** a player without a box in some frames, **When** positions are measured, **Then** the vendor path fills the
   gap, shifted by the last measured difference, so that the path does not jump.

### User Story 3 - Nothing may vanish and reappear (Priority: P1)

A viewer must never see a player or the ball disappear and pop back in. Own tracking loses figures (occlusion, lens
edge, broken tracks), so the finished scene is closed afterwards: fragments joined, noise removed, gaps interpolated,
every filled stretch listed as an assumption. **Why this priority**: an exclusion criterion (Experiment 36: ball found
in 49 % of the frames, players vanishing).

**Independent Test**: Run `tools/scene_fill.py` on a scene with a hand-made gap and fragment pair (`tests/test_scene_fill.py`).

**Acceptance Scenarios**:

1. **Given** two tracks of one team that follow each other and meet at the transition, **When** closed, **Then** they are
   one track and the shorter one is removed from the scene.
2. **Given** a gap inside a track, **When** closed, **Then** the path is a smooth connection and the frames are listed
   under `filled`; a gap at start or end runs out with decaying speed to a standstill.
3. **Given** a player track present in under 20 % of the frames, **When** closed, **Then** it is removed (noise, not
   filled); the ball is not affected, it is filled in every frame (FR-023).

### User Story 4 - Players on the ground and players the detector misses (Priority: P2)

Fouled, fallen or sitting players must be shown falling, lying and getting up, also where the person detector found no
box (flat-lying players are often missed). **Why this priority**: duels and fouls are part of the scenes the coach wants.

**Independent Test**: Take a scene with a fall; the run prints one ground-phase line per player and the figure lies in
the frames where the box was very low or wider than tall.

**Acceptance Scenarios**:

1. **Given** a box under 0.4 of the body height (or wider than tall and under 0.6), **When** judged, **Then** the player
   counts as lying (`tests/test_scene_boxes.py`).
2. **Given** a player without a box whose position is carried on, **When** keypoints are gathered, **Then** an enlarged
   crop is searched for a person in his own shirt colour and the result is cached next to the detections.

### Edge Cases

- Detection rate differs from the output rate: output is always 25 frames per second, resampled linearly.
- A player changes between the two lens images: outliers are judged per lens; a lens with under 5 boxes for him is dropped.
- A player with under 24 assigned frames (`MIN_SEGMENT`) is not read from the video; a figure present for under 0.5 s
  (`MIN_APPEARANCE`) gets no figure, and this happens before gap closing, so such a piece is not filled.
- An unreadable video stops a tool with an error naming the file (FR-026).

## Requirements *(mandatory)*

### Functional Requirements

**Entry point, order, modes**

- **FR-001**: One entry point MUST take eight inputs (third-party export folder, camera file, alignment file, scene video,
  scene start second, detections file, base match folder, output folder) plus an optional squad file (allowed numbers per
  team, honoured only without third-party data), and write the scene folder.
- **FR-002**: Stages MUST run in this order: load inputs (`scene_context`), `observe`, `smooth_boxes`, `gather_joints`,
  `fill_gaps`, `floor_poses`, `load_game`, `measure_positions`, `fit_poses`, keep players apart, `write_scene`, gap
  closing (`scene_fill.fill_scene`), `finish_scene`. The stages share one `Run` record (camera, mode, detections, video, start, squad,
  timer); main stages print a timed progress line.
- **FR-003**: The mode MUST be chosen by the alignment input being absent. Third-party track code MUST NOT be imported
  before a scene is computed with third-party data (`tests/test_no_veo_check.py`).
- **FR-004**: *Not met for whole matches.* The pipeline is built for short scenes (about 25 s); a whole half would have to
  be computed in sections, which does not exist (README).

**Boxes to players (`tools/scene_boxes.py`)**

- **FR-005**: With third-party data, boxes of a lens MUST be chained over time (distance to prediction at most `LINK`
  0.35 box heights, a chain survives `MAX_MISS` 10 frames, a height change beyond a factor of about 1.5 breaks it). A chain
  gets the number winning a vote of the single ground assignments within `VOTE_WINDOW` 45 frames either side, with at
  least `MIN_VOTES` 3 votes and at least 60 % of them; single assignments use `GATE` 1.5 m, a chained box may lie at most
  `WIDE_GATE` 4.0 m from the vendor position.
- **FR-006**: Without third-party data, assignment MUST come from the own tracking and self-read numbers (`tools/own_scene.py`):
  tracks with under 2 boxes on the pitch are dropped, gaps up to `OWN_GAP` 1.0 s are joined straight for the track's
  position, two tracks of one team closer than `OWN_SAME` 0.6 m in a frame are one person: in that frame the merely
  bridged track yields, if both are measured the shorter one.
- **FR-007**: Per lens, a box further from the running median centre (21 frames) than 0.6 median box heights (31 frames)
  MUST be dropped; box height itself is no outlier criterion (a falling player becomes low within a few frames).
- **FR-008**: Body height MUST be the 60th percentile of box height times `BOX_TO_BODY` 0.93 (estimated, not measured),
  clipped to 1.45 to 1.95 m; from keypoints a second estimate (60th percentile of the leg-plus-trunk chain, at least 40
  frames with all joints at confidence 0.5) clipped to 1.40 to 1.95 m.
- **FR-009**: A player MUST count as lying when the box is under `DOWN_HEIGHT` 0.4 of body height, or wider than tall
  (over 1.1) and under `DOWN_WIDE` 0.6; as low under `LOW_HEIGHT` 0.8; steadied by a 7-frame median.

**Keypoints and ground poses (`tools/scene_keypoints.py`)**

- **FR-010**: Keypoints per box MUST come from the keypoint tool's per-scene result (computed on demand if missing or
  older than the detections); those on a person in a foreign shirt colour MUST be discarded; foot points are merged in when
  their file is present and not older.
- **FR-011**: For frames without a box where the position is carried on, an enlarged crop (`CROP_HEIGHT` 384 px, confidence
  0.15) MUST be searched for a person in the player's own shirt colour within 0.6 standing heights of the expected foot
  point and not closer to a teammate expected there. The result is cached and reused only if the stamp matches (modification
  times of detections, camera, alignment; assigned-box count; `CACHE_VERSION` 7.0; mode; checksum of player names).
- **FR-012**: A frame without any box MUST count as lying when the player lay within 20 frames before or after, was low
  within 45 frames on both sides and moved under 2.0 m/s across the gap; otherwise he is occluded.
- **FR-013**: A ground phase MUST be a low stretch holding at least `MIN_DOWN` 8 lying frames, extended by `AROUND` 45
  frames either side. In it the keypoints are read as a side view (joints under `DOWN_CONF` 0.3 or bones over 1.25 times
  their length count as not detected), steadied by a 5-frame median, held at most `HOLD` 60 frames; a pose reaching above
  1.35 times its box height plus 0.15 m is discarded (a standing neighbour).

**Positions (`tools/scene_positions.py`)**

- **FR-014**: Positions MUST be measured from the video: the foot point, refined by keypoints (hip centre laterally,
  nearer ankle for the distance; only within 3.0 m of the box foot point), and the pelvis in ground phases. The vendor path
  (own mode: the own track) only carries the measurement: the difference is taken, values over 1.5 m from the 9-frame
  median dropped, the rest interpolated; with under 5 usable differences the path stays unmeasured (only cleaned).
  With vendor data the scene start MUST be mapped to the vendor's clock with the alignment's `timeOffsetS` (time in the
  video = vendor time minus offset; the base match periods are in vendor time) when choosing the period, the clock and the
  first vendor frame (`tests/test_scene_positions_offset.py`).
- **FR-015**: Paths MUST be smoothed far more along the viewing direction than across (`DEPTH_CALM` 36000; a pixel is a few
  centimetres across, about 0.3 m in depth) and limited to physical motion (`tools/track_limits.py`) in stretches of 9
  frames or more.
- **FR-016**: If ball files from the video (and its physics) exist next to the detections, the own ball MUST be used (gaps up
  to `BALL_GAP` 2.0 s bridged straight, flight height from the physics, bridged again with the refined player positions).
  The ball source is reported as "Video" with such a file, "Veo" with vendor data and none, and "none" in the own mode
  without one (no ball path); the label MUST NOT claim vendor data there (`tests/test_scene_ball_source.py`).

**Poses (`tools/scene_poses.py`)**

- **FR-017**: Every present figure MUST get a complete 20-joint skeleton in every present frame: players with a box series
  are fitted to the 2D keypoints (`pose_fit`), limited (`pose_limits`), put into ground-pose sequences when on the ground
  (`ground_motion`), taken from the body model where its result exists (bridged up to `GAP_SECONDS` 1.5 s when occluded),
  then smoothed, limited again, depth-balanced, feet pinned (`foot_planting`), hands kept out of the trunk, heel and toe
  from the image if available; others get the natural-motion template along their path.
- **FR-018**: A frame counts as read from the video when at least `SEEN_SHARE` 0.6 of the joints are detected or the figure
  is on the ground; the share is reported (with a motion check, `tools/check_motion.py`) and stored. After the poses,
  players MUST be kept at least `MIN_DISTANCE` 0.30 m apart (`tools/body_contact.py`).

**Output (`tools/scene_output.py`)**

- **FR-019**: The scene folder MUST hold `tracks.bin` (little-endian int16, frame by entity by x, y, z; scale and missing
  marker from `meta.json`; ball height in z), `poses/NNN.bin` (int16, scale 0.001 m, missing -32768, chunks of
  `CHUNK_FRAMES` 1500, layout frame, player, joint, xyz relative to the track), the pitch images copied from the base match
  and `meta.json` (frame count, one period from frame 0, source note, pose description with skeleton, ball events,
  contacts and flights if an outlook file exists, held-ball runs, existing `looks`, `quality` of feature 005). The 2D
  keypoints per player at output rate MUST be saved next to the detections and stay local.
- **FR-020**: The ball MUST be pulled to a toe only within `BALL_REACH` 0.9 m and, when contacts were detected, only within 3
  frames of one; it MUST follow the hands where its viewing ray passes through them (`tools/ball_carry.py`); contacts in
  the middle of a held run are dropped, the release stays; thrower and contact player are the nearest non-referee within
  2.5 m (throw) or 1.5 m (contact).
- **FR-020a**: Everything that depends on the final paths MUST be computed after the gaps are closed (`finish_scene`, run
  by the entry point after `scene_fill.fill_scene`): ball events, contacts, held-ball runs (a run of a track that closing
  joined into another is renamed to the target), `quality` (from the paths as stored in `tracks.bin`) and the report with
  the motion check (which reads the closed scene). `write_scene` writes the data and returns the held-ball runs; the keys
  `filled` and `filledNote` stay at the end of `meta.json` (`tests/test_scene_finish.py`).

**Gap closing (`tools/scene_fill.py`, at the end of the entry point and standalone)**

- **FR-021**: The finished scene MUST be closed in this order: (1) join fragments of one team that follow each other (transition
  within `JOIN_REACH` 1.5 m plus `JOIN_SPEED` 6.0 m/s times the gap, gap at most `JOIN_GAP` 3.0 s) or overlap briefly while
  standing together (mean distance at most `DUPLICATE_DIST` 2.0 m, overlap at most `DUPLICATE_SHARE` 0.4 of the shorter
  track), blending in the overlap and spreading the offset; the shorter track is absorbed; (2) remove players present in
  under `MIN_SHARE` 0.2 of the frames; (3) connect inner gaps with a Hermite curve, straight above `MAX_SPEED` 9.0 m/s; (4)
  run out start and end gaps with decaying speed (`TAU_PLAYER` 1.5 s, `TAU_BALL` 0.5 s, speed from `VEL_FRAMES` 5) to a
  standstill, ball height connected or held; (5) create poses for frames with a path but no real pose by natural motion,
  blended into real poses over `BLEND` 6 frames in bone directions with the bone lengths of the figure's real poses.
- **FR-022**: Every filled stretch MUST be listed in `meta.json` under `filled` (id to inclusive frame ranges) with a note that
  it is an assumption; filled player frames stand on the ground (height 0).
- **FR-023**: Afterwards no player with a track has a gap and the ball exists in every frame (if at least one ball frame
  exists). *Measured: SC-002.*
- **FR-024**: Run by the entry point, closing MUST overwrite the scene in place without backup; run standalone it MUST keep
  the original once (`tracks.bin.vor-fill`, `poses.vor-fill/`) unless another output folder is given.
- **FR-025**: *Not met: filled stretches are not recognisable as inferred in the viewer.* The data carries them; nothing in
  `web/` reads `filled` (open as FR-014 of feature 005).

**Input safety**

- **FR-026**: Opening a video MUST raise an error naming the file when it cannot be read (`tools/video_io.py`; OpenCV would
  silently return no frames); every tool that reads frames uses it. The array helpers of `tools/scene_util.py` MUST be pure.
- **FR-027**: *Partly met:* if no box can be assigned in the third-party mode the run stops with a message; the own mode has no
  such check.

### Key Entities *(include if feature involves data)*

- **Run**: camera, mode, third-party tracks and alignment (only with them), detections (per frame time and per lens
  boxes with x1, y1, x2, y2, confidence, colour class), video, scene start, squad.
- **Per player** (team, number): array frames by 9 (lens, box, ground x and y, body height, box index), smoothed series
  (`down`, `low`, `virtual` expected position without a box, ground-phase flag), 2D keypoints (frames by 17 by x, y, confidence).
- **Scene folder** (output): `tracks.bin`, `poses/NNN.bin`, `meta.json` (with `filled`, `quality`, `looks`, ball events).
  Optional inputs next to the detections (keypoints, foot points, body model, ball track, physics, outlook) are made by other features.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The split keeps the result bit-identical in both modes (feature 004). *Achieved then; not re-verifiable now,
  because later stages were added and no reference output is kept.* Computing time: about 80 s for a 25 s scene on an
  RTX A2000, plus about 2 minutes for keypoints (README). *Not re-measured.*
- **SC-002**: Gap closing on the motivating scene: before, 8 figures with gaps and the ball in 49 % of the frames; afterwards
  no figure with a gap and the ball in every frame; motion check 0.97 % of player frames conspicuous, before 0.77 %
  (Experiment 36).
- **SC-003**: Motion check of finished scenes: 0.5 % and 0.9 % of player frames with a violation (almost only balance at the
  scene start), whole match 1.2 % (README). Vendor positions lie 0.2 m on average from our foot points (README). The
  motion check now runs after the gap closing (`finish_scene`), so the filled stretches are covered; the figures above
  were measured before that change (own mode, closed scenes: scene 705 0.97 % before and 1.83 % with the filled stretches
  covered; scene 722 1.59 % and 2.27 %).
- **SC-004**: Every present figure has a skeleton in every present frame by design; the share read from the video is
  reported in `poses.estimatedShare`. *No threshold was ever set and no test checks it.*

## Implementation map

| File | Responsibility | Tests |
|---|---|---|
| `tools/veo_scene.py` | Entry point: calls the stages in order, keeps players apart, closes gaps | `tests/test_no_veo_check.py` (import loads no third-party code) |
| `tools/scene_context.py` | `Run` record, loading camera, detections and (only with them) vendor tracks, clock | none |
| `tools/scene_boxes.py` | Chaining, assignment (both modes), outliers, smoothing, lying and low posture | `tests/test_scene_boxes.py` (chaining, posture) |
| `tools/scene_keypoints.py` | Keypoints per box, search without a box, boxless frames, ground poses | none |
| `tools/scene_positions.py` | Match state at 25 Hz, own position measurement, depth-calm smoothing, ball loading | `tests/test_scene_positions_offset.py`, `tests/test_scene_ball_source.py` |
| `tools/scene_poses.py` | Pose per figure through the pose modules, body model, feet, buffers, counters | none (pose modules elsewhere) |
| `tools/scene_output.py` | Writes `tracks.bin`, `poses/`, `meta.json`, ball pull and carry; after gap closing ball events, held runs, quality and the report | `tests/test_scene_events.py`, `tests/test_scene_finish.py` |
| `tools/scene_fill.py` | Gap closing: join, noise, bridge, run out, fill poses; standalone use | `tests/test_scene_fill.py` (paths, not poses) |
| `tools/scene_util.py` | Pure array helpers | `tests/test_scene_util.py` |
| `tools/video_io.py` | Opening a video, error on failure | `tests/test_video_io.py` |

## Known gaps and deviations

- **Stage numbering**: docstrings number five stages with "position" as stage 2 (`scene_boxes.py`: "1 and 2",
  `scene_keypoints.py`: "3 and 4a/4b"); the call order is FR-002 (positions come after ground poses).
- **Feature 004 promise has drifted**: bit-identical output was demanded, but gap closing and body-model, foot and ball
  stages were added later, and no reference output exists to compare with.
- **Filled stretches invisible to the viewer** (FR-025).
- **Long absences are extended into the whole scene**: a player present in only 20 to 30 % of the frames runs out and then
  stands at the edge position for the rest; no limit on such a stretch exists (Experiment 36 names it). Filled ball
  stretches are a smooth assumption, no physics.
- **No backup when closing from the entry point** (FR-024): a bad closing cannot be undone.
- **Third-party data still drives unseen figures**: in that mode base entities without any box keep the cleaned vendor path
  and a template pose; they are in the scene though not read from the video (not in the own mode).
- **`estimatedShare` follows FR-018, not its name**: it counts frames with at least 60 % joints detected or on the ground
  (ground sequences count as read) and ignores body-model frames, which the viewer words as "frames with joints detected in
  the video". Matches the requirement as written; whether body-model and ground frames should count is an owner decision.
- **Relative model path**: the boxless search loads `models/yolo11x-pose.pt` relative to the working directory (run from the
  repository root); its cache stamp ignores the video and the models.
- **German strings in output**: the `meta.json` source note and pose description are German; code and comments are English.
- **Untested**: all stage modules except box helpers and utilities; pose filling in `scene_fill`; ground-phase logic; the
  output writing and file format; no end-to-end test.

## Assumptions

- Detections, camera and base match folder come from the earlier steps in the README; optional files (keypoints, foot points,
  ball, body model) are prepared beforehand, otherwise the template is used.
- A scene is short (pose buffer in memory); the squad file contains numbers only (ADR 0001).
- That the own mode never touches third-party data is verified by `tools/no_veo_check.py`, not enforced by the pipeline.

## Open questions

- Should a filled stretch have a maximum length, should the viewer mark it, and should closing from the entry point keep
  a backup?
