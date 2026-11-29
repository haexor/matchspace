# Feature Specification: The Ball (Detection, Path with Height, Events, Analysis)

**Status**: implemented; specification written retroactively on 2026-11-28 from the code. Missing against
[feature 005](../005-best-scenes/spec.md): the ball mode of the review tool (so no measurement against a human
reference has run) and the marking of inferred sections in data and viewer.

**Scope**: The ball is the most important object in a scene, and in the panorama it is only about 5 to 8 pixels
large. This group finds the match ball in the video itself, turns its pixel positions into a physically plausible
path with height (rolling, flight, bounce, held in hands), derives contacts, passes, shots and throw-ins, calculates
where a flight would have gone on, and offers two analyses (offside line, free shooting lane). The viewer draws a
trail behind the ball and refuses a scene whose ball jumps. Ball data comes from the video only; the vendor's ball
track is at most a second opinion.

**Related**: [005-best-scenes](../005-best-scenes/spec.md) (user story 3, FR-009 to FR-015, FR-022),
[003-own-reference](../003-own-reference/spec.md) and [ADR 0003](../../docs/adr/0003-own-reference.md) (reference
without names and images), [004-split-large-files](../004-split-large-files/spec.md) (`tools/ball_motion.py` is over
the line limit), [docs/play](../../docs/play/README.md) (player rating reads the ball contacts).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Find the match ball in the video itself (Priority: P1)

The coach wants every frame of a scene to say where the match ball is, from the video alone: no vendor track, and
no spare ball, marker cone, hand or boot mistaken for the ball. Everything else is built on these positions.

**Independent Test**: Run the detection on a scene video: every frame gets a ground position (or none) and an origin.

**Acceptance Scenarios**:

1. **Given** a spare ball or cone seen at the same pixel over more than 2 s, **When** candidates are filtered,
   **Then** that spot is excluded; a hit with a white share below 0.06 is dropped as well.
2. **Given** frames with no find next to a frame with one, **When** a local search runs in a crop around the
   expected spot, **Then** the gap is filled where a candidate lies within the search radius and those frames carry
   their own origin; frames without a candidate stay empty.

### User Story 2 - A path with height that obeys physics (Priority: P1)

The viewer user wants the ball to roll, slow down, fly in an arc and bounce like a real ball, with a height that
matches the video, and no invented path where nothing can be known (the owner's most important rendering topic).

**Independent Test**: Rays to a known flight or roll, no camera needed: compare kind and apex
(`tests/test_ball_physics.py`).

**Acceptance Scenarios**:

1. **Given** rays through a lofted ball for at least 8 frames, **When** the piece is fitted, **Then** it is a flight
   with the height recovered and its uncertainty reported; if the uncertainty exceeds 0.6 m (ball flying straight
   towards or away from the camera) no flight and no height is claimed.
2. **Given** a gap of at most 0.8 s at a credible speed, **When** the path is bridged, **Then** it is joined in a
   straight line; a longer gap only by a computed flight that the seen parts explain (it may end at a player it
   hits: header, control), else it stays empty.

### User Story 3 - Contacts, passes, shots, throw-ins, ball in hands (Priority: P2)

The coach wants a list of ball events (who touched it when; touch, pass or shot; throw-in) that feeds player
ratings and later analysis, and a ball that sits in the hands of a thrower or goalkeeper.

**Independent Test**: Synthetic tracks with known contacts (`tests/test_ball_events.py`, `tests/test_ball_carry.py`).

**Acceptance Scenarios**:

1. **Given** a velocity change of at least 1.5 m/s (and 4 times its uncertainty) with track on both sides, **When**
   contacts are searched, **Then** a contact is reported at the peak, at least 0.25 s from the next one; a "contact"
   that one parabola explains to within 0.02 m on both sides is dropped.
2. **Given** a flight starting at the touchline at hand height after standing still, **When** flights are listed,
   **Then** a throw-in event with time, position and height is produced.
3. **Given** the viewing ray passes a player's hands (above 0.9 m) for at least 6 frames, **When** the carry is
   computed, **Then** the ball follows the midpoint of the wrists for that run.

### User Story 4 - What would the ball have done, and what does it mean (Priority: P3)

The coach wants to ask "would it have gone on target without the deflection?", "was the pass played into offside?"
and "was the shooting lane free?" on a finished scene.

**Independent Test**: `tests/test_ball_outlook.py` and `tests/test_game_analysis.py` on synthetic scenes.

**Acceptance Scenarios**:

1. **Given** a flight that ended in the air at a contact, **When** the outlook runs, **Then** landing place and, if
   the goal line is crossed, goal, high or wide are reported as a calculation.
2. **Given** a pass or shot with a known attacking direction, **When** the scene is analysed, **Then** the offside
   line, teammates' margins and the free share of the goal are given; without a direction it stops. The free share is
   assessed only for shots within 30 m of the goal, and with fewer than two opponents there is no offside verdict.

### User Story 5 - See the ball, and be told when a scene cannot be trusted (Priority: P3)

The viewer user wants to see where the ball came from and is going, and no scene with a jumping ball shown as right.

**Independent Test**: Open a scene whose quality block says not ok: the viewer shows why and loads nothing.

**Acceptance Scenarios**:

1. **Given** the ball is known over the last 1.6 s, **When** a frame is shown, **Then** a semi-transparent band
   trails it (yellow and stronger in the air, white and paler on the ground), breaking off at the first unknown
   frame and invisible below 1.5 m/s.
2. **Given** a player at the ball under 80 px tall or any ball jump, **When** the viewer loads, **Then** it stops
   with the reason unless the override is given.

### Edge Cases

- Ball held above the head (throw-in, keeper): the ray meets the ground far behind the player, so the ball is put at
  the wrists instead (a run extends up to 25 frames into frames without a ball).
- Start and end of a scene: the ball holds its nearest known place for at most 1.0 s, then it is unknown. A ball a
  player carries out of sight (open for more than 0.2 s) also stays unknown.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST search the ball in every frame of both lenses from the video alone (class "sports
  ball", confidence from 0.08) and drop hits with a white share below `MIN_WHITE` = 0.06 (12 x 12 px window).
- **FR-002**: Hits in the same 3 px cell (at least 6 hits spread over at least 2 s) MUST be excluded as fixed spots,
  except a resting match ball (at least 4 fixed hits, track within 1.2 m, pauses up to 0.8 s).
- **FR-003**: The path MUST be the one chain of pieces with the highest summed confidence (piece cost 0.35) in which
  every stretch is covered at no more than `MAX_SPEED` = 35 m/s and pieces link across at most 0.25 s; only
  positions on the pitch (up to 2 m beside it) count. The ground position uses the ball centre at 0.11 m, so it is
  distorted for a high ball (tool comment).
- **FR-004**: Gaps MUST be searched again locally (260 x 260 px crop, confidence from 0.05, radius 30 px plus 10 px
  per frame up to 120, 8 rounds); the origin per frame (none, chain, rest, local) MUST be stored. Where only one find
  is near a gap frame, the expected spot moves on with the velocity from the nearest find at most `VEL_FRAMES` = 3
  frames further back (`tests/test_ball_gapfill_velocity.py`).

- **FR-005**: Between contacts, at least 8 observations MUST be fitted to the viewing rays as rolling or as a
  projectile parabola (9.81 m/s²). Flight is chosen only if its residual error is below 0.7 times the rolling one,
  the apex is above 0.35 m, the path stays above ground (tolerance 0.12 m), at least 3 m in front of the camera,
  below 15 m and inside 65 x 45 m.
- **FR-006**: A flight with a height uncertainty above `MAX_Z_SIGMA` = 0.6 m MUST NOT be reported. The residual
  variance behind the uncertainty MUST be divided by 2n − 6 (two independent equations per observation, six
  unknowns), checked against a known noise (`tests/test_ball_physics_sigma.py`).
- **FR-007**: A piece that two models explain at least twice as well after a cut (only above 0.05 m residual,
  depth 2, 8 observations per part) MUST be split (bounce, missed contact). *Partly met for 005 FR-009 ("bouncing
  with loss"): a bounce is two fitted pieces, there is no loss factor.*
- **FR-008**: Neighbouring pieces MUST agree at their contact within `JUMP_M` = 1.5 m, else the more uncertain piece
  is dropped. A join that stays must also not make the viewer refuse the scene: the ground step across it is at most
  `scene_quality.BALL_JUMP_MS` / source fps per frame (times the number of frames in a hole at the join); the excess
  is taken out of the following piece over `SOFTEN_FRAMES` = 8 frames (`soften_joins`, tied to the gate constant by
  `tests/test_ball_join_gate.py`). A fitted path reaches at most 6 frames past the last observation; a flight reaches
  as far as the track stays within 0.10 m of the parabola.
- **FR-009**: Gaps in the 25 fps output MUST be closed: up to 0.8 s and 22 m/s in a straight line (short fast gaps
  between ground positions get an arc); longer ones (up to 3.5 s) only by a computed flight with residual error up to
  0.30 m and landing within 2.5 m of the seen place; otherwise empty. Raw detections outside fitted pieces are taken
  only if they follow the last place at no more than 15 m/s within 0.6 s. Kind, residual error, height uncertainty
  and inferred flag are stored per frame in the path file. *Partly met: they stay in that file.*

- **FR-010**: Contacts MUST be searched in the angular track (azimuth and elevation times range, so the lens seam makes
  no jump): straight fits over 0.25 s each side (at least 4 positions), jump at least 1.5 m/s and 4 times its
  uncertainty, spacing 0.25 s. Kind: touch up to 6 m/s, pass above, shot from 16 m/s.
- **FR-011**: Exported contacts MUST carry time, kind, speeds from the spatial track, confidence and the nearest
  player within 1.5 m (hip to ball), or none. *Partly met for 005 FR-011: no body part or foot is reported.*
- **FR-012**: A ball in hands MUST be recognised when the ray passes within 0.45 m of a wrist above 0.9 m for at least
  6 frames (gaps up to 8); at most one player holds the ball in a frame: where runs of two players overlap, more
  hits win (a tie: the nearer hand on average, then the lower index) and the other keeps what is left if it still has
  6 hits; extensions into unknown frames are shared by distance to the nearer run
  (`tests/test_ball_carry_holder.py`). Its position is the wrist midpoint plus 0.05 m, shifted towards the ray where
  the ball was seen. Contacts inside such a run are dropped, the release stays.
- **FR-013**: A reliable flight starting within 1.5 m of the touchline, at least 1.3 m high, at most 25 m/s, without
  rolling in the 3 frames before MUST be a throw-in event; the thrower is the nearest player within 2.5 m.
- **FR-014**: A flight's continuation (parabola from the last 12 frames, at most 4 s, landing, verdict at the goal line
  for 7.32 x 2.44 m) MUST be labelled a calculation, and not made for a flight that ended below 0.5 m or is
  unreliable (above 35 m/s or outside the pitch by more than 3 m).

- **FR-015**: Offside MUST use only `tracks.bin` and `meta.json`, an attacking direction given per team (never
  guessed), the hip, `close` below 0.5 m, involvement only within 4 s, no verdict with fewer than two opponents, and
  skip contacts within 2 frames of a throw-in. The shooting lane MUST be the free share of the goal's angular range
  from the ball (opponents block a disc of 0.4 m), only within 30 m, "unused" only if a goalkeeper was seen.
- **FR-016**: The reference MUST be bound to video frames, hold no names or images (kinds touch, pass, shot, header,
  loss, win; parts right-foot, left-foot, head, body, other; unseen sections) and reject unknown keys. The
  measurement MUST pair detected and reference contacts within 4 frames, ignore unseen sections and report found
  share, invented share, mean time error and kind agreement against the 005 targets (80 %, 15 %, 3 frames).
  *Partly met: player and body part are not measured; it never ran on a real scene.*
- **FR-017**: The viewer MUST draw a trail (1.6 s, 56 sample points) from the track data alone, break it at the first
  unknown frame, fade it with speed (none below 1.5 m/s, full from 4 m/s) and colour flight differently.
- **FR-018**: The viewer MUST refuse a scene whose quality block is not ok: player at the ball under `NEAR_PX` = 80 px
  (median over frames with a player within 3 m of the ball), or any pair of consecutive output frames in which the
  ball's ground position moves faster than `BALL_JUMP_MS` = 25 m/s (1.0 m per frame at 25 fps, zero tolerance); a URL
  parameter overrides it. A scene without a quality block loads. *Met: the block is written by `tools/scene_output.py` (`finish_scene`) after
  `tools/scene_fill.py` closed the gaps, from the paths as stored in `tracks.bin`, so filled stretches count; a scene that still steps over the limit fails the
  gate.*

**Against feature 005**: *Met*: FR-009 (bounce caveat), FR-010 (uncertainty caveat), FR-005, FR-021. *Partly met*:
FR-011, FR-013 (the ball is pulled to the toe only within 3 frames of a contact; not measured), FR-015 (no real
measurement). *Not met*: FR-006 to FR-008 (no ball mode), FR-012 (README: figures do not kick towards the ball yet),
FR-014 and FR-022 (inferred marking).

### Key Entities *(include if feature involves data)*

- **Ball track** (`<detections>.ball.npz`): `pos` (ground x, y in m, NaN = none), `pixel`, `fps`, `source`
  (0 none, 1 chain, 2 rest, 3 local search). **Path with height** (`<detections>.ball3d.npz`): `xyz` (m, centre above
  grass), `kind` (0 unknown, 1 ground, 2 flight), `inferred`, `z_sigma` (m), `contacts`.
- **Outlook** (`<detections>.outlook.json`): flights with apex, speed, `reliable`, continuation; throw-ins; contacts.
- **Scene data**: in `tracks.bin` the ball's third value is the height of its underside; `meta.json` holds `events`,
  `ballContacts`, `ballFlights`, `ballHeld`, `quality` (`leadHeightPx`, `near`, `ballJumps`, `ok`), `filled`.
  `analysis.json`: per pass or shot offside and lane. **Reference**: `contacts`, `unseen`, `flights`.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Ball found by the own search in 29 % (scene 722) and 60 % (scene 705) of the frames, at a median of
  0.24 to 0.35 m from the vendor track, a second opinion only ([README](../../README.md), ball paragraph). Detector
  comparison: 64 % and 33 % (YOLO11m) against 71 % and 47 % (YOLO26m) (README). 005 SC-001 (80 % in the best ten
  scenes): *not measured.*
- **SC-002**: Local follow-up search: 91 % of hidden frames found again, median error 0.3 px (005 `tasks.md`, T035).
- **SC-003**: Contact accuracy against a human reference (005 SC-003) and flight height within 1.0 m (005 SC-004):
  *Not measured.* No reference exists (005 T015, T024 open); only synthetic data is tested. The contact limits are
  initial values for youth football (comment in `tools/ball_events.py`).
- **SC-004**: No unseen section labelled as measured (005 SC-005): *Not met*; the flag stays in the path file.
- **SC-005**: The unit tests of the twelve test files named in the map below pass (176 tests, run on 2026-11-28; a
  static count of the test methods gives 182, not re-run since).

## Implementation map

| File | Responsibility | Tests |
|------|----------------|-------|
| `tools/veo_ball.py` | Video search, fixed spots, resting ball, chain, local follow-up | `tests/test_veo_ball.py` (selection logic), `tests/test_veo_ball_cache.py` (candidate cache, white-ball annotation errors) |
| `tools/ball_look.py` | White share of a hit | `tests/test_ball_look.py` |
| `tools/ball_gapfill.py` | Local crop search, expected spot, rounds | `tests/test_ball_gapfill.py`, `tests/test_ball_gapfill_velocity.py` |
| `tools/ball_physics.py` | Rolling and flight fit on rays, uncertainty, model choice, split | `tests/test_ball_physics.py`, `tests/test_ball_physics_sigma.py` |
| `tools/ball_motion.py` | Pieces between contacts, continuity, join softening, fit to viewing rays | `tests/test_ball_motion.py`, `tests/test_ball_join_gate.py` |
| `tools/ball_output.py` | Output track at the output rate, gap closing (bridging, computed flights, raw rescue) | `tests/test_ball_output.py` |
| `tools/ball_events.py` | Contact search, kind, nearest foot (`assign`) | `tests/test_ball_events.py` |
| `tools/ball_carry.py` | Ball in hands from ray and wrists, one holder per frame | `tests/test_ball_carry.py`, `tests/test_ball_carry_holder.py` |
| `tools/ball_outlook.py` | Parabola per flight, continuation, goal verdict, throw-ins | `tests/test_ball_outlook.py` |
| `tools/game_analysis.py` | Offside line, shooting lane | `tests/test_game_analysis.py` |
| `tools/ball_reference.py` | Contact reference format and validation | `tests/test_ball_reference.py` |
| `tools/ball_eval.py` | Measurement against the reference | `tests/test_ball_eval.py` |
| `tools/scene_quality.py` | Quality block: player height at the ball, ball jumps | `tests/test_scene_quality.py` |
| `web/ball-trail.js` | Trail behind the ball | none |
| `web/track.js` (quality gate) | Refuses a scene that is not ok | none |

Wired in by `tools/scene_positions.py` (bridges the path), `tools/scene_output.py` (events, carry, quality into
`meta.json`) and `tools/own_scene.py` (`attach_ball`, pull to the toe).

## Known gaps and deviations

- **Jump tolerance against the viewer gate.** *Fixed.* `JUMP_M` = 1.5 m (3-D distance between two pieces at a contact,
  pieces up to 4 source frames apart) stays the ceiling for dropping a piece, but a join below it was a single-frame step
  of up to 1.5 m, above the gate of `tools/scene_quality.py` (25 m/s, 1.0 m per frame at 25 fps). Measured on nine real
  ball paths: 68 accepted joins, 2 above 0.83 m (one produced an output step of 26.5 m/s). `soften_joins` now
  removes the excess from the piece behind a join, so a join never adds a step over the gate (the 25 fps output steps
  at most fps / 25 times a source step); it reads the gate constant from `scene_quality`. Not covered: steps over the
  gate inside one fitted piece (fast "rolling" fits of poor residual error, 26 output steps in two scenes) and
  35 m/s in search and physics, 22 m/s for gaps, 15 m/s for raw detections.
- **Gate before the gap filling.** *Fixed*: `write_scene` no longer writes `quality`. `tools/veo_scene.py` runs
  `scene_fill.fill_scene` first and then `scene_output.finish_scene`, which recomputes `quality` from the closed paths
  (as stored in `tracks.bin`, `final_paths`) and runs the motion check. A straight gap connection (`MAX_SPEED` 9.0 m/s
  in `fill_xy`) that still exceeds 25 m/s over one or two frames is therefore counted in `quality.ballJumps`, and the
  gate in the viewer refuses the scene. Covered by `tests/test_scene_finish.py`.
- **Degrees of freedom of the height uncertainty.** *Fixed*: the residual variance is divided by 2n − 6. With the
  corrected sigma and the unchanged `MAX_Z_SIGMA` = 0.6 m, no accepted flight changed on nine real ball paths (10 of
  about 3,970 flight candidates crossed the limit, all of them rejected anyway for other reasons). The largest
  accepted flight now has 0.54 m (it had 0.41 m), close to the limit. The rolling fit has the same count but its
  uncertainty is not used.
- **`inferred` never reaches the data or the viewer.** `tools/ball_motion.py` stores it in the path file;
  `OutputTrack.inferred` is read by nobody, `meta.json` has no such block, `web/` reads none (005 T023 says so). So 005
  FR-014, FR-022 (ball) and SC-005 are not met. `filled` from `tools/scene_fill.py` marks what that stage filled, not
  what the physics inferred, and the viewer ignores it. `z_sigma` fares alike: no visible uncertainty anywhere.
- **Hard-coded lens geometry.** `tools/veo_ball.py` assumes two lenses stacked in each frame (half the frame height
  each), named "left" and "right", and a detector image size of 2048. `tools/ball_gapfill.py` defaults the lens
  image to 2048 x 1024 and `veo_ball.py` never passes the real size; `tools/scene_quality.py` repeats it. All pixel
  limits (3 px cell, 6 px window, 4 px rest radius, crop 130, avoid 6, search radii) are tuned for a ball of about
  8 px; the model path is relative.
- **No measurement against a human reference.** `tools/ball_reference.py` and `tools/ball_eval.py` are used only by
  their tests: nothing reads a reference, there is no ball mode (005 US2), no reference file exists. The evaluation
  hard-codes the 005 limits, does not check player or body part (005 FR-015) and returns German result keys.
  `ball_events.assign` (nearest foot, 1.1 m) is also called by nobody: `tools/scene_output.py` assigns the nearest
  player by hip within 1.5 m, so contacts carry no body part or foot (005 FR-011, FR-012 not met).
- **The analysis has no producer for its main input.** `tools/game_analysis.py` needs `periods[].attack`, but no tool
  writes it (its comment points to `tools/own_scene.py`, which does not); the direction is given by hand. Nothing
  reads `analysis.json`. The goal is fixed at 7.32 x 2.44 m in `ball_outlook.py` and `game_analysis.py` although
  comments call the dimensions parameters and youth goals are often smaller.
- **Viewer and vanishing ball.** `events`, `ballContacts`, `ballFlights` and `ballHeld` are read only by
  `tools/player_rating.py`; trail and gate have no test. Gaps over 0.8 s without a computable flight, a ball carried
  out of sight and the ends of a scene after 1.0 s stay unknown, so the ball vanishes unless the fill stage runs.
- **Smaller points.** The speed columns of the path file come from the angular track (too high in flight) and are
  used by nobody. `tools/ball_motion.py` has 555 lines, over the limit of [004](../004-split-large-files/spec.md)
  (recorded there). README still says "ball height from real data" is not included and that gaps up to 2 s are
  bridged in a straight line. Detector calls, video reading and entry points have no tests.

## Assumptions

- One panorama camera with two lenses, a camera model with viewing rays; the match ball is the only moving white
  round object; no air resistance, no spin.

## Open questions

- Should `inferred` and the height uncertainty go into `meta.json` and the viewer, or does `filled` replace them?
- Is the ball mode of the review tool still wanted, or should the reference be built another way?
