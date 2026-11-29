# Feature Specification: Match Viewer and the `matchspace-track` Data Format

**Status**: implemented; specification written retroactively on 2026-11-28 from the code

**Scope**: Everything the reconstruction produces has to be looked at, checked and compared with the video. This group
is the browser viewer (`web/index.html`, `web/main.js` and modules), the folder format it reads (`matchspace-track`:
`meta.json`, `tracks.bin`, `poses/`), the tools that write it, the pitch surroundings computed from the video, the
quality gate that keeps unreliable scenes from being shown, and the checking aids (original-video strip, overlay,
screenshot). Not covered: how a figure looks (avatar, kit), the play preview, the review page.

**Related**: [005 best scenes](../005-best-scenes/spec.md) (ball path and events; its FR-014 "mark inferred sections"
is open in the viewer), [004 split large files](../004-split-large-files/spec.md),
[003 own reference](../003-own-reference/spec.md) (review page, not covered),
[ADR 0001](../../docs/adr/0001-shirt-numbers-without-third-party-data.md) and
[ADR 0002](../../docs/adr/0002-identity-without-third-party-data.md) (no third-party data as truth),
[README](../../README.md) ("Starting the viewer", "Data format `matchspace-track`"), [play preview](../../docs/play/README.md).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Watch a scene in 3D from any viewpoint (Priority: P1)

The coach plays a reconstructed scene in the browser: free orbit camera, a camera following a chosen player, or the
view out of that player's head; with seeking, speed, single frames, match clock, number tags, ball trail, top view.

**Why this priority**: The viewer is the only place where the pipeline's result is visible.

**Independent Test**: Serve `web/`, open a scene with poses, play it, switch camera modes, click a player, use keys.

**Acceptance Scenarios**:

1. **Given** a scene folder with `meta.json`, `tracks.bin` and pose chunks, **When** the page opens, **Then** pitch,
   goals, figures and ball are drawn, the status line names source, rate and pitch size, and the clock shows the half
   and minute:second.
2. **Given** the free camera, **When** the coach clicks a figure (drag under 4 px), **Then** the player is selected
   (ring on the ground) and the camera follows him; a longer drag only rotates.
3. **Given** a start time, player, camera mode or top view in the URL, **When** the page opens, **Then** it starts in
   that state; a value that is not a number is ignored instead of breaking the scene.

### User Story 2 - Only reliable scenes are shown by default (Priority: P1)

A scene with a small player at the ball in the panorama, or a jumping ball path, is not trustworthy. The viewer
refuses it with a message and opens it only when the coach explicitly overrides the gate.

**Why this priority**: A wrong-looking scene would be mistaken for a measurement; quality beats coverage.

**Independent Test**: Set `quality.ok` to false in a scene's `meta.json`; open the viewer with and without override.

**Acceptance Scenarios**:

1. **Given** `quality.ok` is false because the player at the ball is under 80 px tall, **When** the page opens,
   **Then** nothing is drawn and the status line gives measured and required pixels (for ball jumps: their number).
2. **Given** the override, or no `quality` entry (whole-match data), **Then** the scene is shown.

### User Story 3 - Compare the reconstruction with the original video (Priority: P2)

The maintainer wants the 3D scene next to the camera image of the same moment: a strip of original video under the
scene, skeleton and ball drawn over the video frame, and a PNG of the viewer made without a display.

**Why this priority**: Comparing with the image is the only way to find errors of a single-camera pose.

**Independent Test**: Cut the comparison clip for a finished scene, open the viewer, render overlay and screenshot.

**Acceptance Scenarios**:

1. **Given** `meta.json` has a `reference` entry, **When** the page opens, **Then** the video takes the upper 40 % of
   the window and plays muted in step with the scene; a button toggles it.
2. **Given** a scene under `web/data/`, **When** the screenshot tool runs, **Then** it saves a PNG of the viewer and
   exits with status 1 if the browser reported an error or the scene did not load.

### User Story 4 - One data format for every source (Priority: P2)

Public sample data, the camera vendor's export (whole match, synthetic poses) and the own measurement of a short
scene (video-derived poses, ball height, events, quality) end up in one folder format, to which the pitch images
(aerial view, backdrop walls) computed from the video are added.

**Why this priority**: The format is the interface between reconstruction and viewer.

**Independent Test**: Convert a sample set, add synthetic poses, open it; compute a scene, add ground and backdrop.

**Acceptance Scenarios**:

1. **Given** a folder without poses, **When** the synthetic pose tool runs, **Then** chunks and a `poses` entry flagged
   synthetic are added and the viewer calls the pose a placeholder.
2. **Given** a computed scene, **When** the scene writer finishes, **Then** tracks, pose chunks, `meta.json` and the
   pitch images exist; the pitch images are copied only where the base match has them, and without them the viewer
   shows a drawn standard pitch.

### Edge Cases

- Missing data folder: the status line says so. A `tracks.bin` whose value count differs from frames x entities x 3
  is rejected as cut off. A pose chunk that cannot be loaded or has not yet arrived: simple figure for its players.
- An entity missing at the current frame is hidden (not extrapolated); between a present and a missing frame it holds
  its position. No ball in the data: no trail, no rolling, no crash. No shirt number: the tag shows "?".

## Requirements *(mandatory)*

### Functional Requirements

**Data format**

- **FR-001**: A match MUST be a folder with `meta.json`, the file named in `meta.tracks.file` (`tracks.bin`) and
  optional pose chunks and images. `tracks.bin` MUST be little-endian `int16`, ordered frame, entity, `x, y, z`, in
  `meta.tracks.scale` metres (all writers: 0.01), with `meta.tracks.missing` (all writers: -32768) for "not captured"
  (the first value is the presence marker). Origin is the pitch centre, `x` along the length, `y` along the width, `z`
  up; writers clamp to plus/minus 32767 units. The ball's `z` is the height of its underside above the ground (the
  viewer lifts the sphere by its radius 0.11 m); converters without ball height write 0.
- **FR-002**: Pose chunks MUST hold `int16` ordered frame, player slot, joint, `x, y, z` in `poses.scale` (0.001, i.e.
  millimetres), relative to the player's ground position, axes like the pitch; `poses.missing` marks an absent pose.
  Slots are the entities of kind player in order (referees included); a chunk covers `poses.chunkFrames` = 1500 frames.
- **FR-003**: `poses.skeleton` MUST list joints (name, radius, part) and bones (from, to, radius, part): 20 joints, 16
  bones, defined once in `tools/synth_poses.py`. *Partly met: the viewer draws what is listed, but `head`, `nose`,
  heels and toes are looked up by name (first-person camera, contact shadows, avatar).*
- **FR-004**: `meta.json` MUST carry `fps`, `frames`, `pitch` (length, width), `teams` (name, colour), `periods` (id,
  start/end frame, optional `clockStartS`), `entities` (id, kind, team, number, optional label, role) and `tracks`;
  optional `poses`, `source`, `quality`, `reference`, `looks`, `events`, `ballContacts`, `ballFlights`, `ballHeld`,
  `pitch.texture`, `pitch.backdrop`. `poses.synthetic` (poses from paths only) and `poses.estimatedShare` (share of
  player frames with enough joints seen in the video) are stated in the viewer's status line.
- **FR-005**: The sample-set converter MUST write the sentinel for NaN and ball height 0. The vendor-export converter
  MUST upsample 2.5 Hz to 25 Hz (cubic Hermite), leave gaps over `MAX_GAP_S` = 1.3 s as gaps, merge tracks per team
  and shirt number, and chain numberless tracks within `STITCH_GAP_S` = 20 s at up to `STITCH_SPEED` = 8 m/s plus 3 m.
- **FR-006**: The scene writer MUST output positions (ball z from the flight physics where present), pose chunks,
  `meta.json` (keeping `looks` of an earlier run), copied pitch images, the ball analysis fields (constants
  `RELEASE_FRAMES` 3, `THROW_REACH` 2.5 m, `CONTACT_REACH` 1.5 m, `CONTACT_PULL` 3 frames), `quality` and a report.
- **FR-007**: `quality` MUST hold the median pixel height of the player nearest the ball (within `NEAR_BALL_M` = 3 m,
  assumed `PLAYER_M` = 1.7 m, projected through the camera model) and the count of frames in which the ball moves
  faster than `BALL_JUMP_MS` = 25 m/s; `ok` only if the height is at least `NEAR_PX` = 80 px and the count is 0.
- **FR-008**: A reader MUST reject a `tracks.bin` whose value count does not match the metadata. *Partly met: the
  viewer does; pose chunks are not size-checked, and `format` and `version` are never checked.*

**Viewer: loading, time, interaction**

- **FR-009**: The viewer MUST refuse a scene with `quality.ok` false unless a URL parameter overrides it, show the
  reason (too far, with measured and required pixels; otherwise the number of ball-jump frames) and stop.
- **FR-010**: Time MUST be a fractional frame clamped to 0 .. frames-1. Speeds 0.25 to 8; Space toggles play; arrows
  jump 5 s; `,` and `.` step one frame; the timeline sets any frame. The clock shows `N. Hz` and `mm:ss` from the
  half's `clockStartS` or, if absent, 45 min per earlier half.
- **FR-011**: Positions and pose joints MUST be interpolated linearly between neighbouring frames; where the later
  frame is missing the earlier is held; where the earlier is missing the entity is hidden. Pose chunks are fetched
  lazily, the next preloaded, chunks over 4 away dropped; a failed chunk is remembered as missing (no retry).
- **FR-012**: Camera modes: free (orbit, 2 to 250 m, not below the horizon, field of view 55); follow (12 m behind and
  `6 x tilt` m above the player, scaled by a zoom factor and turned by an orbit angle, both from the URL when set,
  tilt 0 being level); first person (field of view 75, at the head joint or 1.7 m above ground, own figure hidden, drag
  looks around within plus/minus 1.2 rad; direction from the head pose, else the direction of travel over 1 m/s,
  else the ball over 0.5 m away). The top view puts the camera 95 m above the pitch centre looking down.
- **FR-013**: Choosing a player in the list switches a free camera to follow. Interface texts are German; controls,
  number tags and rings can be hidden by URL.

**Viewer: drawing**

- **FR-014**: Players without a usable pose MUST be a capsule in the team colour (radius 0.24 m, 1.28 m); with a pose a
  skeleton or, with the body model loaded and the "body" look chosen, the avatar (a failed model load falls back to
  skeletons). Number tags face the camera and fade out closer than 9 m for a posed body (3 m otherwise).
- **FR-015**: The ball MUST be a textured sphere of radius 0.11 m that rolls by the distance travelled. Its trail is
  computed per frame from the last `SECONDS` = 1.6 s, so it is correct after any jump in time; it breaks at the first
  unknown position, is absent under `SPEED_MIN` = 1.5 m/s, full above `SPEED_FULL` = 4 m/s, yellow from 0.8 m height.
- **FR-016**: Contact shadows MUST be drawn per visible player: a body blob (radius 0.5 m) and a blob per foot
  (radius 0.2 m) that grows and fades out as the foot rises to `FADE_HEIGHT` = 0.3 m. Light is soft overcast
  (hemisphere 3.6, sun 0.8) with a video backdrop, else bright (2.5, 2.7); the shadow map (4096 px, 2048 under 800 px
  width) covers only the surroundings of the view target (9 to 75 m), snapped to texels.
- **FR-017**: The pitch MUST be drawn from `pitch.texture` when present (row 0 = far side, column 0 = left goal; margin
  as number or per side; surroundings in the photo's mean grass colour; fine grass noise on top), else as a drawn
  standard pitch (14 stripes, centre circle 9.15 m, penalty areas 16.5 x 40.32 m). Goals are 7.32 x 2.44 m with net.
  *Partly met: `pitch.markings` is ignored; the drawn pitch is always the standard one.*
- **FR-018**: Backdrop walls MUST be placed from `from`/`to` (pitch metres), `base` and `height`, faded at the top and
  at an `open` end, fully opaque at camera heights up to 30 m and hidden from 60 m; fog distance grows with camera
  height so it veils the horizon, not the pitch.
- **FR-019**: The comparison video MUST appear only when `meta.reference` is set and not switched off by URL; it takes
  40 % of the window height above the bar (scene at least 120 px), is muted, runs at scene speed (0.0625 to 16), is
  re-synced when more than `DRIFT_S` = 0.12 s off while playing and, paused, kept within half a source frame.

**Surroundings and checking aids**

- **FR-020**: The ground tool MUST project every ground point into both lenses, blend by distance to the image edge,
  take the median over `SAMPLES` = 31 frames (moving people vanish), use 28 px/m, margins left/right 3.5 m, far 2.0 m,
  near 1.6 m, narrow the white lines in place (no redrawing from standard dimensions) and write `ground.jpg` and
  the `pitch.texture` entry. The backdrop tool MUST build three vertical walls (far side, left end, right end; none on
  the camera side) at the edge of the aerial image, at most `HEIGHT` = 24 m at 16 px/m, paint out the goal, make
  bright sky see-through and write WebP walls, the sky colour and `texture.fade`; it exits without the aerial image.
- **FR-021**: The overlay tool MUST draw, per requested time, bones, joints and the ball with height line of all
  players within 14 m of the focus on a 3x crop of the video frame. The comparison-clip tool MUST cut one fixed 16:9
  crop (at least 720 px wide, margin 90 px) holding all players (up to 2.0 m) and the ball over the whole scene,
  resample to 25 Hz so video frame n belongs to scene frame n, and write the `reference` entry.
- **FR-022**: The screenshot tool MUST pass time, player, camera mode, UI and strip switches to the viewer (strip off
  unless asked), give Mesa software rendering to the browser process only, report browser errors and exit 1 on any.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: After the split of the viewer nine reference views (two scenes, top view, body close-ups, skeletons,
  simple figures, no controls, synthetic match) were pixel-identical ([004](../004-split-large-files/spec.md) FR-004;
  measured once then, not repeated).
- **SC-002**: A scene with the player at the ball under 80 px, or a ball faster than 25 m/s in any frame, is not shown
  by default; `tools/scene_quality.py` quotes "the throw scene is at about 85, the best near scene above 110" px
  (`tests/test_scene_quality.py`). *Partly met: the speed limit covers the measured frames only. The quality block is
  written in `tools/scene_output.py` (`write_scene`), before `tools/scene_fill.py` closes the gaps, so a speed violation
  created by the gap filling is not seen by the gate.*
- **SC-003**: Synthetic poses of a whole match take about 490 MB ([README](../../README.md)). Video sync (0.12 s),
  aerial-image and backdrop accuracy, load time, frame rate, memory, and "every producer's output opens without
  console errors": *Not measured.*

## Implementation map

| File | Responsibility | Tests |
|---|---|---|
| `web/index.html` | Page shell, control bar, German labels, module entry (hand-versioned) | none |
| `web/main.js` | Scene, light, actors, skeletons, controls, cameras, frame loop, URL state | none |
| `web/track.js` | Load `meta.json` and `tracks.bin`, quality gate, pose chunks, sampling | none |
| `web/stadium.js` | Pitch (photo or drawn), grass detail, surroundings, goals, backdrop walls | none |
| `web/ball-trail.js` | Trail behind the ball from the last seconds of data | none |
| `web/contact-shadows.js` | Blob shadows under feet and body | none |
| `web/props.js` | Number tag and ball texture (also used by the play preview) | none |
| `web/reference.js` | Original-video strip in step with the scene | none |
| `web/movement.js` | Movement and ball step of a controlled player; not imported by the viewer, used by `web/spielen.js` | none |
| `tools/convert_metrica.py` | Sample CSVs to the format (version 1) | `tests/test_convert_metrica.py` |
| `tools/convert_veo.py` | Vendor export to the format (version 1), upsampling, track merging | none |
| `tools/synth_poses.py` | Skeleton definition, poses from paths only, chunk writing | none (joint names imported by `tests/test_pose_selfcontact.py`) |
| `tools/scene_output.py` | End of the scene computation: tracks, poses, meta, events, quality, report | `tests/test_scene_events.py` (ball events only) |
| `tools/scene_quality.py` | Measurements behind the gate | `tests/test_scene_quality.py` |
| `tools/veo_ground.py` | Aerial image of the pitch from the panorama | none |
| `tools/veo_backdrop.py` | Backdrop walls from the panorama | none |
| `tools/scene_overlay.py` | Skeleton and ball over the video frame | none |
| `tools/scene_reference.py` | Comparison clip and `reference` entry | `tests/test_scene_reference.py` (crop region only) |
| `tools/viewer_shot.py` | Headless screenshot of the viewer | `tests/test_viewer_shot.py` (browser options, URL only) |

## Known gaps and deviations

- **No test touches any `web/` file.** Sampling, interpolation, gate, chunk addressing, clock text and URL handling
  are checked by eye only. The format has no schema or round-trip test; `MISSING`, chunk size and scales are repeated
  in four writers (`convert_veo.py`, `convert_metrica.py`, `synth_poses.py`, `scene_poses.py`).
- **`format` and `version` are never checked.** `web/track.js` still says "v0" in a comment; every writer, including
  `convert_metrica.py`, and the README now say 1 (`synth_poses.py` still sets 1 on a sample-data folder). Pose chunks are not validated
  either: one of the wrong length is read past its end (NaN joints); a failed chunk is not retried until reload.
- **Ball analysis is written but not shown.** `events`, `ballContacts`, `ballFlights`, `ballHeld` are read only by
  `tools/game_analysis.py` and `tools/player_rating.py`; the viewer marks neither inferred ball sections (005 FR-014
  stays open) nor contacts or flights.
- **Gaps hide figures.** The viewer hides an entity with a missing position and relies on upstream gap filling
  (`tools/scene_fill.py`); whole-match data from `convert_veo.py` keep gaps over 1.3 s, so players vanish and reappear.
- **The vendor-data path predates the "no third-party truth" decision.** `convert_veo.py` takes positions and shirt
  numbers from the vendor export as truth, and `scene_output.py` still writes a source note saying numbers and gaps
  come from the vendor (mode with vendor data). The README presents this path as step 4 of "own matches".
- **README is incomplete.** It omits the parameters for the original-video strip and the ball trail and the gate with
  its override, and most optional `meta.json` fields (`format`, `version`, `quality`, `reference`, `looks`, the ball
  analysis, `poses.synthetic`). `pitch.markings` is written but never read.
- **Hand-versioned caches.** `index.html` loads `main.js?v=17`, `main.js` loads `avatar.js?v=14`; other modules have no
  version, so a changed module may be served stale. Team keys differ by source.
- **Checking aids**: `scene_overlay.py` fails when no tile is drawable, assumes 25 Hz and a 2048 x 1024 lens, skips a
  player with any missing joint. `scene_reference.py` assumes the clip starts at the scene start and 25 Hz (frames
  beyond the clip silently repeat the last), fails when no scene point lies in a lens, rewrites `meta.json` with indent 1
  (others: 2). `viewer_shot.py` cannot pass the gate override, zoom, orbit, tilt, top view or look, so refused scenes
  cannot be photographed, and detects "loaded" by the German word "Lade" in the status line.
- **`veo_ground.py` / `veo_backdrop.py`** have no tests; a median over 31 samples keeps a player who stands still; walls
  are drawn only with a photo texture; the backdrop tool must run after the ground tool. Light, fog, shadow map, trail
  and shadow constants are hard-coded, with no performance measurement. **`web/movement.js`** is not part of the viewer
  (it belongs with the play preview).

## Assumptions

- Scene folders are served from the viewer's origin under `web/data/` and stay local (the footage shows minors).
- Scenes run at 25 Hz, the panorama video at 30000/1001 Hz (hard-coded in the overlay and clip tools).
- A browser with WebGL and import maps is used. URL parameter names are about to be renamed; only behaviour is specified.

## Open questions

- Should the viewer reject an unknown `format` or `version`, and which version number is current?
- Is the whole-match vendor path (converter, synthetic poses) kept as a demonstration, given that everything else
  is derived from the video itself?- Is 80 px the right gate for other cameras, or only for this panorama (it was set from a handful of scenes)?
