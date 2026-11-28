# Feature Specification: Play Preview and Player Rating

**Status**: implemented; specification written retroactively on 2026-11-28 from the code

**Scope**: Two parts that meet in one data structure. Part A is the *play preview*: a page where a viewer steers one
player figure (with its video-derived look) over the pitch of a scene, with a simple ball, sprint stamina and a
calculated running animation. It is the first small step towards "what if" variants with body physics and
AI-controlled players, a stated long-term goal that is **not built** (see Non-goals). Part B is the *player rating*:
match values and a rating per player, computed only from the measured paths and stored in the scene so the preview
can let a figure move like its player. Both share the profile of a player (nine values from 0 to 99,
`web/profile.js`) but otherwise work without each other.

**Related**: [docs/play/README.md](../../docs/play/README.md) (the feature's own documentation),
[005-best-scenes](../005-best-scenes/spec.md) (produces the ball contacts that the rating counts),
[ADR 0002](../../docs/adr/0002-identity-without-third-party-data.md) (everything is derived from the video).
Not covered here: the match viewer (`web/main.js`), the avatar look, the scene pipeline.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Steer a player figure through a scene (Priority: P1)

A coach or developer opens the preview for a scene, picks a player and runs that player's figure around the pitch
with W A S D, sprints, jumps and shoots a ball. The figure wears the kit and face from the video; a display shows
speed, stamina and the player's values.

**Why this priority**: It is the only interactive thing in the project and the base for every "what if" idea.
**Independent Test**: Open a scene with poses, hold W, then Shift, Space and E; watch figure, ball and display.

**Acceptance Scenarios**:

1. **Given** a scene with players, **When** the page opens, **Then** the selection lists every player entity (id,
   shirt number if known, team name), the player named in the address is preselected (otherwise the first), and the
   figure stands at the pitch centre facing +x.
2. **Given** the figure stands still, **When** W is held, **Then** it accelerates away from the viewer (movement is
   relative to the camera heading) up to jog speed, and up to sprint speed while Shift is also held.
3. **Given** Shift is held, **When** stamina reaches about 2 %, **Then** the figure falls back to jog speed; the bar
   turns amber below 25 %. Space jumps once per key press; E kicks a ball within 1.1 m along the heading.
4. **Given** the figure runs with the ball ahead, **Then** the ball is carried in front of the foot, closer for a high
   dribbling value than for a low one.
5. **Given** another player is chosen, **Then** the old figure is removed, the new one is built with its own kit and
   look, and figure, ball and camera are reset.

### User Story 2 - Let a figure move like its real player (Priority: P2)

Speed, acceleration, jump and stamina of the figure follow the values of that player. Where the scene holds
measured values, a fast player's figure is faster; where it holds none, every figure uses the same defaults.

**Why this priority**: It is the start of replaying real matches; it works without stored values.

**Independent Test**: Open a scene without stored values (all values read 70), store values for one player, reopen.

**Acceptance Scenarios**:

1. **Given** an entity without stored values, **When** the preview opens, **Then** all nine values read 70.
2. **Given** stored values for only some keys, **Then** those are used and the others stay at 70; a higher pace
   never gives a lower top speed.

### User Story 3 - Measure match values and a rating per player (Priority: P2)

An analyst runs the rating tool on a scene or match and gets, per player, distance, top speed, sprints, greatest
acceleration and ball contacts, plus (with enough data) profile values and a match rating from 1 to 10 where 6 is the
base value of a player at the mean of his comparison players (FR-022). Everything comes from measured paths and ball
contacts, nothing is typed in.

**Why this priority**: It supplies real numbers for the profile, but is only meaningful for whole matches.

**Independent Test**: Run `tests/test_player_rating.py`, or run the tool on a scene and compare the printed distance
and top speed of one player with a manual measurement on the path.

**Acceptance Scenarios**:

1. **Given** a player running 6 m/s straight for 60 s, **Then** distance is about 360 m and top speed about 6 m/s.
2. **Given** one frame in which the path jumps by 8 m, **Then** top speed stays below 7 m/s (98th percentile).
3. **Given** unseen frames, **Then** they add neither time nor distance.
4. **Given** seven players with growing speed over 120 s, **Then** the fastest has a higher rating than the
   slowest, the middle one is about 6, and all ratings lie in 1 to 10. (Scenarios 1 to 4 are unit-tested.)
5. **Given** a scene with all data and the store option, **Then** each non-referee player entity in `meta.json` gets
   `profile` with `ratings` and `match`, and the preview reads the ratings from there.

### User Story 4 - No values from too little data (Priority: P3)

A coach opens a 10 to 25 s scene. The tool reports raw measurements but does not invent stamina, rating or any value
that needs time and comparison players (project rule: what cannot be read stays empty).

**Why this priority**: A wrong-looking number is worse than none.
**Independent Test**: Run the tool on a 20 s scene: distance, top speed and sprints only, no rating.

**Acceptance Scenarios**:

1. **Given** under 30 s seen, **Then** no pace, acceleration, stamina or rating is produced (tested).
2. **Given** fewer than four comparison players, **Then** the rating is empty (tested).
3. **Given** a player seen under 1 s, **Then** distance is 0 and top speed and acceleration are empty (tested).

### Edge Cases

- An unknown player id in the address: the first player of the list is chosen.
- Keys pressed while the selection has focus are ignored; losing window focus releases all keys.
- Edge of the walkable area (half pitch length and width plus 4 m): the figure stops, the ball is put back on the
  edge and bounces back with 40 % of its speed.
- A scene flagged unreliable by the shared loader (`web/track.js`: distant player or bouncing ball): the preview
  refuses to load, like every viewer page, unless the override in the address is given.
- Identical values of all players in a quantity: skipped (spread 0).
  A referee gets no profile but is still selectable in the preview with default values.

## Requirements *(mandatory)*

### Functional Requirements: play preview (part A)

- **FR-001**: The preview MUST list all player entities of the scene and preselect the one named in the address, else
  the first. *Partly met: the list is not limited to entities with poses; see Known gaps.*
- **FR-002**: The figure MUST wear the kit, hair and look of the entity as in the other pages, show the number unless
  the entity is only a label, and fall back to the standard body without a video look.
- **FR-003**: Pitch, stadium, backdrop and light MUST be those of the scene (`meta.pitch`, `web/stadium.js`), with the
  same overcast or sunny light choice as the match viewer.
- **FR-004**: Keys: W A S D and arrows, relative to the camera heading; Shift sprints, Space jumps, E shoots. Jump and
  shot MUST trigger once per key press.
- **FR-005**: Velocity MUST approach the desired velocity with the player's acceleration (braking when slowing
  down), with one third of that control in the air. Desired speed is the jog speed (0.62 of sprint speed) or sprint
  speed with Shift, scaled by input length (0 to 1).
- **FR-006**: The heading MUST turn towards the direction of motion at most at the player's turn rate, only above
  0.4 m/s. Sprinting MUST need stamina above 0.02 and input above 0.1, drain stamina by `dt / sprintSeconds` and
  recover it by `dt / recoverSeconds` (0.4 times as fast while faster than 1.1 times jog speed).
- **FR-007**: A jump MUST start only on the ground, with the take-off speed that gives the player's jump height under
  9.81 m/s²; landing sets a bend (up to 1, decaying in about 0.25 s) proportional to impact speed divided by 4 m/s.
- **FR-008**: The ball MUST roll with drag (0.55 per second on the ground, 0.05 in the air), fall, bounce (half the
  vertical speed if faster than 1 m/s) and start 2 m in front of the figure, again after each reset.
- **FR-009**: The ball MUST be carried while the figure is within 0.75 m, the ball lies ahead (cosine above 0.2),
  speed is above 0.5 m/s and height below 0.4 m; target distance is 0.45 m plus `(1 - touch) * 0.5` m.
- **FR-010**: A shot MUST need the ball within 1.1 m and the figure below 0.5 m height, send the ball along the heading
  with the player's shot speed and a vertical speed of 0.12 times that. A standing figure within 0.42 m pushes the
  ball away gently.
- **FR-011**: The running animation MUST be computed from step phase, speed relative to top speed (up to 1.15), air
  fraction and landing bend, with the pelvis placed so that the lowest foot point touches the ground. Trunk lean
  (0.06 to 0.32 rad), arm swing against the same-side leg, elbow and knee flexion grow with speed. Output is the
  same joint set the scene's body poses use, so the avatar needs no special case.
- **FR-012**: The camera MUST follow the figure (distance 2.5 to 30 m, no panning, never below the ground); sun and
  shadow follow the figure.
- **FR-013**: The display MUST show speed in km/h, the stamina bar and all nine values; a link MUST lead to the T-pose
  page of the same player, which links back.

### Functional Requirements: values and profile (shared)

- **FR-014**: A profile MUST hold the nine values pace, acceleration, agility, jumping, stamina, dribbling, tackling,
  shooting, passing (0 to 99), default 70 for every key not stored. The range is not enforced on load: `ratingsOf`
  passes stored values through unchanged, `physicsOf` clamps the conversion to 0 to 99 (`lerp`), and the display shows
  the stored value.
- **FR-015**: The conversion to physics MUST be continuous and monotonic: sprint speed 4.6 to 8.8 m/s, jump height
  0.3 to 0.9 m, acceleration 4.0 to 9.5 m/s², braking 7 to 13 m/s², turn rate 6 to 15 rad/s, sprint duration 5 to
  22 s, full recovery 14 down to 6 s, shot speed 11 to 26 m/s, ball control 0.35 to 0.95.
- **FR-016**: Stored values MUST be read from `entities[].profile.ratings` of `meta.json` and override the defaults
  key by key.

### Functional Requirements: match values and rating (part B)

- **FR-017**: The tool MUST measure per player, from the path alone, time seen, distance (only between consecutive
  seen frames), top speed, greatest acceleration and sprints, plus ball contacts from `ballContacts` (entries with
  a player). Referees MUST be left out of measurement and comparison.
- **FR-018**: Speed MUST be smoothed over `SMOOTH_S` = 0.5 s (missing frames ignored); top speed is its 98th
  percentile; greatest acceleration is the 98th percentile of the speed change over `ACCEL_WINDOW_S` = 1.0 s.
- **FR-019**: A sprint MUST be smoothed speed above `SPRINT_MS` = 5.5 m/s for at least `SPRINT_MIN_S` = 1.0 s.
- **FR-020**: Pace and acceleration values MUST need at least `MIN_SECONDS` = 30 s seen and be the linear scale of top
  speed over `PACE_RANGE` = 4.6 to 8.8 m/s and of greatest acceleration over `ACCEL_RANGE` = 2.0 to 5.5 m/s² to
  0 to 99.
- **FR-021**: A stamina value MUST need 30 s seen and at least `MIN_PEERS` = 4 comparison players: `STAMINA_AROUND` =
  70 at the mean distance per minute plus 15 per standard deviation, limited to 1..99; nothing for zero spread.
- **FR-022**: The match rating MUST be `6 + 1.2 * weighted mean z-score`, limited to 1.0..10.0, rounded to one
  decimal, over distance per minute (weight 1.0), top speed (1.0), sprints per minute (0.7) and contacts per minute
  (0.8), against the other players (the player himself excluded). A quantity needs at least `MIN_PEERS` comparison
  values with a spread. With no usable quantity, under 30 s seen or fewer than four peers the rating MUST be empty.
- **FR-023**: Dribbling, tackling, shooting, passing, jumping and agility MUST stay at the default: not measured, not
  guessed.
- **FR-024**: With the store option the tool MUST write, per measured player, `profile.ratings` (measured keys only)
  and `profile.match` (rating, seconds seen, distance in m, top speed in m/s, sprints, contacts), leaving the rest of
  `meta.json` untouched; without it the tool only prints a table.
- **FR-025**: The match rating MUST be available to the viewer. *Not met: `profile.match` is written but no web page
  reads it.*
- **FR-026**: The stored profile MUST survive a rebuild of the scene. *Not met: the scene output keeps only the video
  looks of an old `meta.json`.*

## Key Entities / Data

- **Scene folder** (read): `meta.json` (`frames`, `fps`, `entities[]` with `id`, `kind`, `team`, `number`, `label`,
  `tracks` with `file`, `scale`, `missing`; `ballContacts[]`, `pitch`, `teams`, `poses`, `looks`) and `tracks.bin`
  (little-endian 16-bit integers per frame and entity; x and y times `scale` give metres; `missing` marks absence).
- **Profile** (written by the tool, read by `web/profile.js`): `entities[].profile.ratings` (any of the nine keys,
  0..99) and `entities[].profile.match` (`rating` 1.0..10.0 or null, `seconds`, `distance` m, `topSpeed` m/s,
  `sprints`, `touches`).

## Success Criteria *(mandatory)*

- **SC-001**: The 11 unit tests of the rating tool pass (run on 2026-11-28); they cover steady run, glitch frame,
  missing frames, sprint rules, rating order and bounds (middle player within 0.8 of 6), missing peers or time,
  pace scale (0 at 4.6 m/s, 99 at 8.8 m/s), relative stamina and the short-scene limits.
- **SC-002**: Value 70 gives a top speed of 7.57 m/s (about 27 km/h) and 99 gives 8.8 m/s (about 32 km/h);
  docs/play/README.md says "about 26 km/h" for 70, slightly off.
- **SC-003**: Scenes of 10 to 25 s produce no values and no rating (docs/play/README.md, "Match rating"); the 30 s
  limit is enforced and tested.
- **SC-004**: Visual quality of the running animation, preview frame rate, agreement of the rating with a coach's
  judgement, and accuracy of the measured values against a reference: *Not measured.* Only synthetic paths are tested.

## Non-goals and outlook

- A game: tackles, passes, goals, rules, score, collisions, out of play (docs/play/README.md, "Goal (far ahead)").
- "What if" variants of a real scene (the stated long-term goal): replaying a scene with the steered player in it,
  body physics, AI-controlled players, several controlled players, an individual running style. The preview reads
  no other player's path and starts at the pitch centre, not at the player's position in the scene.
- Measuring dribbling, shooting, passing and duel values.

## Implementation map

| File | Responsibility | Tests |
|---|---|---|
| `web/spielen.html` | page, display (speed, stamina bar, values table), key help | none |
| `web/spielen.js` | scene, light, camera follow, selection, input, loop, display | none |
| `web/movement.js` | mover and ball simulation (pure calculation) | none |
| `web/runner.js` | calculated running pose written into the scene's joint set | none |
| `web/profile.js` | nine values, defaults, conversion to physics; the reader of stored values | none |
| `docs/play/README.md` | controls, structure, rating, goal, limits | none |
| `tools/player_rating.py` | measurement, profile values, match rating, optional write to `meta.json` | `tests/test_player_rating.py` |

`tools/check_motion.py` is used by the scene output and the pose and look tools, not referenced from docs/play; it
belongs to the body-pose group.

## Known gaps and deviations

- **Match rating never shown.** `profile.match` is written by `tools/player_rating.py` but no file under `web/` reads
  it; the preview shows only the nine values and the match viewer reads no profile at all. The rating is visible only
  in the tool's printed table and in `meta.json`.
- **Rebuild loses the profile.** `tools/scene_output.py` keeps only `looks` from an old `meta.json`. No step of the
  README pipeline runs the rating tool; it is manual.
- **The value path never ran on real data.** All workflow scenes are 10 to 25 s, so in practice the preview runs on
  default values (70); no stored `profile` was found in the local scenes.
- **Different scales for acceleration.** Pace uses the same range in `tools/player_rating.py` and `web/profile.js`
  (4.6 to 8.8 m/s, copied by hand), acceleration does not: measured 2.0 to 5.5 m/s² map to 0 to 99, while the preview
  maps 99 to 9.5 m/s². A measured "99" moves the figure much harder than the player ever accelerated on the path.
  The ranges are duplicated, not shared.
- **No poses, no preview.** The player list checks only the kind of entity, not that the scene has body poses; without
  poses the joint set is empty and the animation would fail. The comment at the start selection claims only players
  with poses are selectable, which the filter does not check.
- **Preview ignores the scene.** Other players, the real path of the chosen player and the real ball are not loaded;
  the figure starts at the centre, the ball at x = 2. Only pitch, look and values come from the scene.
- **Fixed body proportions, possibility not verified.** `web/runner.js` uses fixed limb lengths (thigh 0.42 m, shank
  0.41 m, torso 0.52 m) for every player, and builds the pose from formulas that are not run through the motion
  checks used for scene poses (`tools/check_motion.py`); no test exists. The rule that poses must always be
  possible rests on the formulas alone.
- **No fixed time step.** Below 20 frames per second the simulation runs slow; results depend on frame rate.
- **Half-used values.** Tackling and passing have no effect; agility, jumping, dribbling and shooting are used only
  by the preview and never measured. The address option for the old body texture changes only a status text in
  `web/spielen.js`; the real switch is read in `web/avatar.js`.
- **Untested browser code.** The repository has no JavaScript test set-up (stated in docs/play/README.md); all
  constants of `web/movement.js` and `web/runner.js` are checked by eye.

## Assumptions

- Scene paths are in metres with `scale` and `missing` as in `meta.json`, one frame rate for all; ball contacts carry
  the id of a player entity, contacts without a player are ignored.
- A whole match gives at least four other players with 30 s or more seen time each.
- The preview runs locally in a desktop browser with keyboard and mouse.

## Open questions

- Should the rating stay relative (against the same match's players) or get an absolute reference, so scenes from
  different matches can be compared?
