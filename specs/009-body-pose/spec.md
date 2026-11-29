# Feature Specification: Body Pose of Every Player

**Status**: implemented; specification written retroactively on 2026-11-28 from the code

**Scope**: Every player figure must have a complete 20-joint skeleton in every frame in which it exists, and that
skeleton must be a body a human can hold: no knee bent the wrong way, no limb through the own trunk, no foot in
the grass or sliding over it, nothing floating. This holds for running, duels, falling, lying and getting up
alike. The pose is read from the single panorama video as far as it can be read (2D keypoints, foot points, a
whole-body model) and is completed and bounded by a natural-movement template and hard body limits wherever the
image says nothing. A checker counts the frames that still break a rule.

**Related**: [005 Best scenes](../005-best-scenes/spec.md) (FR-019: possible poses at contact, no penetration),
[004 Split large files](../004-split-large-files/spec.md), the README sections on pose, body build, the body model
and players on the ground. The scene stage (`tools/scene_poses.py`, `tools/scene_keypoints.py`) and the avatar
skinning belong to other groups.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Every figure is a possible body in every frame (Priority: P1)

The coach follows any player in a scene. Whatever the camera could or could not see, the figure never shows a
body that does not exist (knee bent forwards, forearm through the shirt, foot below the grass) and never degrades
to a capsule. After each scene build a report says how many player frames still break a rule, and where.

**Why this priority**: the owner rejected an early scene as "very crude" (skeleton/capsule flips, unrealistic
limbs). **Independent Test**: build a scene, run the checker on its folder, read the 14 rules and worst spots.

**Acceptance Scenarios**:

1. **Given** a finished scene, **When** the checker runs, **Then** it prints per rule the player frames, their
   share and the worst spots (player, second), plus the share with at least one violation.
2. **Given** a hand inside the trunk, **When** the arm step runs, **Then** elbow and wrist are turned outwards,
   bone lengths are unchanged and the "arm in trunk" rule no longer fires.

### User Story 2 - Pose read from the video by a body model (Priority: P1)

The operator runs a whole-body reading once per scene in a separate Python environment. The model reads each
player on a crop placed from the player's path, so two players in a duel are separated even when the detector sees
one box, and replaces the template pose where the player was read.

**Why this priority**: the template (running cycle fitted to 17 image points) gave feet in the ground, swapped
arms and a wrong head direction when players overlapped or turned. **Independent Test**: run the reading, rebuild
the scene; the summary reports frames "from the body model".

**Acceptance Scenarios**:

1. **Given** one person read twice in a frame, **When** readings are assigned to paths, **Then** each path gets at
   most one reading and the one that fits its path worse is dropped.
2. **Given** a player occluded up to 1.5 s between two read frames, **When** the pose is built, **Then** the gap
   is bridged from both neighbours and the figure does not vanish.
3. **Given** no readings file, **When** the scene is built, **Then** it falls back to the template pose.

### User Story 3 - Falling, lying and getting up look human (Priority: P2)

After a foul the figure goes down in the running direction, lies as a complete body, and gets up via sitting
and crouching. **Why this priority**: requested by the owner on top of the rule; reading lying joints from 55 pixels
gave twisted, impossible poses. **Independent Test**: view the foul scene named in the README
(`web/data/veo-szene-722`, from second 9) and run the checker on it.

**Acceptance Scenarios**:

1. **Given** a measured body height falling from standing to lying, **When** the sequence is built, **Then** the
   pose passes bent forward, on all fours, face down, and the height never rises while falling.
2. **Given** the height back at 0.45 of body height for four frames, **When** built, **Then** lying ends and the
   figure rises through propped sitting, sitting, crouching and bent forward at most 0.9 body heights per second.

### User Story 4 - Feet stand on the grass and step like feet (Priority: P2)

A planted foot stays put until it lifts; a standing player takes single steps; toe and heel point where the
boot points. **Why this priority**: sliding feet and boots across the real direction are the clearest tell of a
fake figure. **Independent Test**: build a scene and read the printed foot slip before and after planting.

**Acceptance Scenarios**:

1. **Given** the body drifts more than 0.22 m from a standing foot, **When** feet are planted, **Then** one foot
   at a time lifts 0.08 m over 0.35 s and is set down near where it belongs.

### Edge Cases

- **Player too small**: no body reading below 50 px box height, no foot reading below 60 px; the template applies.
- **Left and right confused**: per frame the reading that fits better is taken; running backwards is believed
  only if clear over 2 s and lasting at least 1 s.
- **Reading stops midway**: the readings file is rewritten every 10 frames via a temporary file.

## Requirements *(mandatory)*

### Functional Requirements

**Completeness and the possible-body rule**

- **FR-001**: The skeleton MUST have 20 joints (pelvis, neck, head, nose, shoulders, elbows, wrists, hips, knees,
  ankles, heels, toes), stored as int16 millimetres relative to the ground point, 1500 frames per chunk, -32768
  for missing. *Partly met: a frame without a stored pose is drawn by the viewer as the simple capsule figure
  (`web/main.js`), and appearances under 0.5 s get no figure.*
- **FR-002**: Bone lengths MUST come from the measured body height (`CHAIN_SHARE` 0.775, table `SHARE`), never
  from the body model, optionally scaled by the player's build (FR-009); a bone deviates less than 3 % from its
  usual length.
- **FR-003**: A present player MUST NOT vanish between two read frames: body-model gaps of up to 1.5 s (37 frames)
  are bridged by blending neighbouring bone directions, only while the path says the player is there, never
  before the first or after the last reading. *Partly met: longer gaps fall back to the template motion, a
  natural movement and not a reading.*
- **FR-004**: Joint limits MUST bound every pose: trunk lean at most 35 degrees (70 for low players, none on the
  ground); thigh forwards 120, backwards 30, outwards 50, inwards 20; knee backwards only, 0 to 150, plane twist
  +-35; shoulder girdle twist 45, tilt 20; elbow at most 150; head within 45 of the trunk; arm not across the body.
- **FR-005**: Time limits MUST hold: per-bone turn-rate caps (upper arm 18 rad/s, forearm 25, hip 6, knee 15) with
  3 to 6 Hz low-pass, body yaw at most 540 degrees per second. Nothing lies below the grass; the lowest part rests
  on it with half its thickness (`CLEARANCE`).
- **FR-006**: Limits MUST be applied in this order: template or reading, limits, turn limit and smoothing, limits,
  balance, limits, foot planting, limits, arms out of the trunk, foot points. *Partly met: the last two steps run
  after the last limit pass, so limits are not strictly last as the README says.*

**Reading the pose from the video**

- **FR-007**: `veo_keypoints.py` MUST estimate 17 COCO keypoints per person with ViTPose (crop 192 x 256, margin
  1.25, batch 96) for boxes at most 2.0 m off the pitch, and classify the torso colour; `veo_feet.py` MUST read
  toes and heel with RTMPose Halpe26 for boxes at least 60 px tall. Both run locally. Merged: both at confidence
  0.3 or more are averaged by confidence (RTMPose double for knees and ankles), else the confident one, else ViTPose.
- **FR-008**: `veo_body.py` MUST run in its own virtual environment (`.venv-sam` under `models/sam-3d-body`, set
  up as in the README), read each player at least 50 px tall on a box from the player's path (1.6 m above the
  foot point, 1.05 high, 1.1 wide) and store 70 MHR points in 3D and 2D with box, camera shift and focal length.
  *Partly met: the body model is skipped for players lying on the ground (`tools/scene_poses.py`); their pose comes
  from the ground-pose sequence.*
- **FR-009**: The per-player build (seven factors) MUST be the median over frames with boxes of 60 px or more,
  relative to the median of players with 15 or more frames, pulled towards the template with weight
  n / (n + 40), clamped to 0.85-1.2 for widths and 0.93-1.07 for lengths; body height stays the measured one.
- **FR-010**: Each reading MUST go to exactly one path and each path gets at most one reading per frame and lens
  (Hungarian assignment on hip distance in box heights, gate 0.35, plus shirt-colour penalty, rejected above
  0.12). Hips closer than 0.15 box heights are one person: the worse fit is dropped, its path counts as occluded.
  *Partly met: exactly one path holds only for accepted readings; a reading rejected by the gate or by the
  double-person rule stays unassigned.*
- **FR-011**: Crop axes MUST be rotated into the world through the true viewing rays (8 px step). The ground point
  MAY be corrected from feet on the grass (below 0.12 m) by at most 1.0 m, smoothed over 5 frames, only between
  the first and last frame seen.
- **FR-012**: Where the body model has not read a player, heel and toe MUST be set from image points: ray-sphere
  intersection around the ankle, then the heel (the intersection nearer the previous position), sole kept 0.04 m
  (heel) and 0.035 m (toe) above the grass, smoothed over 2 frames per side. *Partly met: skipped for any player
  with a body reading in the scene.*

**Natural motion, ground and contact**

- **FR-013**: Standing, walking and running MUST come from recorded clips (`web/models/Xbot.glb`; 48 samples per
  double step; at most 1.75 double steps per second at 8 m/s; below 0.5 m/s the player stands, the gait fades in
  over 0.25 m/s). The step phase is searched over 32 samples by a dynamic-programming path that advances with
  the cadence, is pulled to the legs seen, is solved per run of present frames and runs on through gaps.
- **FR-014**: The 2D fit (400 iterations) MUST keep body height fixed, keep depth near the natural motion and
  choose per frame whether legs and arms are read as detected or mirrored. Keypoints of a player whose box is
  covered by another by more than 25 % of the smaller box lose weight (slope 1.6, floor 0.15).
- **FR-015**: A foot is standing when the ankle is below 0.105 m (leaves above 0.14) and slower than 0.5 times
  body speed plus 0.3 m/s (leaves 0.9 times plus 0.5); stands of 3 or more frames are held within 0.4 m of slip
  (correction fades over 5 frames), the knee is recomputed in front of the hip-ankle line. Below 0.5 m/s the
  figure steps instead of gliding (body more than 0.22 m from the foot; 0.35 s, 0.08 m lift, one foot at a time).
  Frames on the ground (`skip`) are returned exactly as given: the ground sequence is its own template, nothing is held,
  no knee is recomputed and nothing is lifted there (`tests/test_foot_planting_skip.py`).
- **FR-016**: Arms MUST NOT reach into the own trunk: elliptic cylinder around the pelvis-neck line (half width
  0.135 m, 0.18 at the hip, half depth 0.10, scaled by trunk length over 0.57 m), arm radii 0.05 and 0.04 m, hand
  0.5 of the forearm; elbow and wrist are pushed outwards in at most 6 passes of 0.15 m, bone lengths unchanged;
  not on the ground.
- **FR-017**: Pelvis centres of two players MUST NOT be closer than 0.30 m: pairs are pushed apart symmetrically,
  smoothed over 3 frames. *Partly met: only pelvis distance is kept; limbs of two players can interpenetrate
  (spec 005 FR-019).*
- **FR-018**: Lean in the viewing direction MUST put the centre of mass (shifted for acceleration) over the feet.
- **FR-019**: A player on the ground MUST be a sequence of fixed possible poses driven by the measured body
  height: fall BENT (0.93), ALL_FOURS (0.58), PRONE (0.21); lie PRONE, rolling to the side from 0.2 s after impact
  over 0.7 s; rise SIDE (0.33), PROPPED (0.52), SIT (0.63), CROUCH (0.83), BENT (0.93), at most 0.9 body heights
  per second; blended into the measured pose over 0.3 s at the edges and above 0.93; lying ends when 0.45 of body
  height holds for 4 frames. Templates pass the joint limits. *Partly met: a plausible depiction, not a
  measurement of the joints (code and README say so).*

**Paths only and checking**

- **FR-020**: `synth_poses.py` MUST write poses from paths only (heights 1.62-1.79 m by slot) in the same format
  with `synthetic` true; the viewer labels this "generated from the running paths (placeholder)".
- **FR-021**: `check_motion.py` MUST count per player frame: speed above 9 m/s, acceleration above 9 m/s2 (0.2 s),
  jump above 0.5 m, bone length off over 3 %, joint more than 4 cm below grass, knee hyperextended over 15
  degrees, hip beyond 130 forwards / 40 backwards / 60 out / 30 across, balance (upright, body hangs over 0.30 m
  beside the feet for over 0.6 s), head over 60 degrees against the trunk, shoulders twisted over 60, pelvis
  turning over 720 degrees/s, a bone over 2000 degrees/s, forearm or hand over 3 cm inside the trunk, both feet
  over 0.15 m above grass for over 0.6 s; and print the worst spots. Thresholds are looser than the limits above.
  *Partly met: no rule checks the trunk-lean limit.*

### Key Entities

- **Keypoints and feet files** (`<detections>.keypoints.npz`, `.feet.npz`): `kp` (N, 17, 3) with `colour`, or `kp26`
  (N, 26, 3); `index` (frames, 2, 2) gives the rows per frame and lens.
- **Body readings** (`<detections>.body.npz`): `ids`, `player`, `frame`, `lens`, `box`, `kp3d` (n, 70, 3) metres in
  crop camera axes, `kp2d`, `cam_t`, `focal`. **Build**: seven factors per player in `meta.json`.
- **Pose chunks** (`poses/NNN.bin`, `poses` block of `meta.json`): frame, player, joint, xyz; scale 0.001; missing
  -32768; joints and bones with radius and part; `synthetic` flag. Internally: bone directions (T, 20, 3).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Player frames with at least one broken rule: README ("`check_motion.py`") 0.5 % and 0.9 % in two
  scenes (almost only balance at the start), 1.2 % over the whole match; the pose source is not stated there.
- **SC-002**: Rate with body-model poses in the close scene: about 0.2 % was reported during development, but no
  repository file records it. *Not documented.*
- **SC-003**: Arm over 3 cm in the trunk: README ("`pose_selfcontact.py`") 9.9 % of player frames before, none after.
- **SC-004**: Build spread about +-5 % in the close scene (README, "Body build per player"); trunk and limb
  thickness is not seen. Body reading costs about 8 s per frame with 16 people on a GPU (README, step 7).
- **SC-005**: Foot slip: the build prints mean slip before and after planting, but no value is recorded.
  Joint accuracy against the real body and fidelity of falling and lying: no reference exists. *Not measured.*
- **SC-006**: The 102 tests of the eight test files in the map below pass.

## Implementation map

| File | Responsibility | Tests |
|---|---|---|
| `tools/veo_keypoints.py` | ViTPose 17 points per person on GPU, on-pitch filter, torso colour | none |
| `tools/veo_feet.py` | RTMPose Halpe26 toes and heels per person on CPU | none |
| `tools/foot_fit.py` | merge keypoint sets, ray-sphere foot placement, sole at grass | `tests/test_foot_fit.py` |
| `tools/veo_body.py` | whole-body reading per player in its own environment | none |
| `tools/body_pose.py` | MHR70 to 20 joints, crop to world axes, assignment, gap bridging, position from feet | `tests/test_body_pose.py` |
| `tools/body_build.py` | per-player build from body-model distances | `tests/test_body_build.py` |
| `tools/pose_fit.py` | heading, step phase, natural motion, 2D fit with soft limits | `tests/test_pose_fit.py` (phase path only) |
| `tools/pose_limits.py` | joint, turn and time limits, bone lengths, clearance, balance, format conversion | none |
| `tools/foot_planting.py` | standing-foot contacts, slip lock, step planner, leg solver | `tests/test_foot_planting.py`, `tests/test_foot_planting_skip.py` |
| `tools/pose_selfcontact.py` | arms out of the own trunk, penetration measure, repair of finished scenes | `tests/test_pose_selfcontact.py` |
| `tools/body_contact.py` | minimum 0.30 m between two pelvis centres | `tests/test_body_contact.py` |
| `tools/overlap.py` | weight of keypoints of overlapped players | `tests/test_overlap.py` |
| `tools/ground_motion.py` | falling, lying, getting up from fixed possible poses | none |
| `tools/motion_clips.py` | walk, run, idle templates from the glb model, cadence | none |
| `tools/synth_poses.py` | skeleton definition (`JOINTS`, `BONES`, `NAMES`), poses from paths only | none |
| `tools/check_motion.py` | the 14-rule checker and its report | none |

Interface: `tools/scene_poses.py` loads the readings, assigns and bridges them, applies the order of FR-006 and
writes the chunks; `tools/scene_output.py` runs the checker at the end of every scene build.

## Known gaps and deviations

- **Little test cover for the core.** `pose_limits.py`, `ground_motion.py`, `check_motion.py`, `motion_clips.py`,
  `synth_poses.py`, `veo_keypoints.py`, `veo_feet.py`, `veo_body.py` have no tests; `test_pose_fit.py` covers only
  `phase_path`.
- **The checker partly judges itself.** `pose_limits.balance_depth` calls `check_motion.balance` to correct the
  lean and the balance rule uses the same function, so it is satisfied largely by construction. There is no
  trunk-lean rule and none for the head limit of 45 degrees (the checker uses 60).
- **Missing joints hide from the check.** `check_motion.load` counts a player frame as present only if all joints
  are stored, so a partly missing skeleton is no violation. Nothing measures completeness itself.
- **Limits are not strictly last** (FR-006): `keep_arms_out` can in principle push the arm out of its cone and
  `foot_fit.apply` sets heel and toe without limits.
- **Placeholders remain.** `synth_poses.py` calls itself a placeholder (never measured, no falling or lying);
  `pose_limits.lying_pose` has no caller; the viewer draws a capsule for a frame without stored pose.
- **Ground poses ignore the image.** The roll always goes to the left side and the fall follows the path
  direction. `scene_keypoints.py` still says it reads the ground pose from keypoints, the README says it no longer
  does; the README lists six ground poses, the code has seven (also `PROPPED`, `CROUCH`).
- **Body model skipped where it matters.** None on the ground, none below 50 px, one lens per player (first lens
  whose foot point is inside); the foot step is off for a player with any reading (`not sam.any()`). A body-count
  mismatch aborts `veo_body.py`, and with saves every 10 frames up to 9 frames are lost.
- **Documentation points nowhere.** `veo_body.py` refers to `docs/body-model.md`, which does not exist (setup is in
  the README). The README package list omits `rtmlib` and `onnxruntime`; `veo_feet.py` downloads its weights from
  the vendor's server on first use (`MODEL_URL`), unlike ViTPose (local folder).
- **Template provenance.** `web/models/Xbot.glb` is git-ignored and must be placed locally; the README says the
  terms for passing it on are unchecked. Without it every pose path fails.
- **Hard-coded** lens size 2048 x 1024, frame ratio 29.97 / 25, `SHARE` (one scene), CUDA in `veo_keypoints.py`.
- **German names** in rule names printed by `check_motion.py` and in the `limit_joints` statistics (being renamed).

## Assumptions

- Output runs at 25 fps (`OUT_FPS`); `tools/body_colour.py` (not in this group) supplies the shirt colours.
- Whether a player is on the ground is decided by the measurement (box height and shape), never by a pose
  plausibility rule; this feature only renders it.

## Open questions

- Is a template-only pose (no reading, no keypoints) acceptable under "no placeholders", or must such frames be
  marked in the viewer as inferred?
- What violation rate is good enough for a scene? The owner never wrote a threshold.
- Are the terms of the Mixamo motion clips acceptable, or must the templates be replaced?
