# Feature Specification: Natural motion and body feints

**Feature Branch**: `018-natural-motion`

**Created**: 2026-11-30

**Status**: Draft

**Input**: User description: "die spieler laufen noch etwas zu statisch/steif über den platz. gerade körperfinten sollte ordentlich aussehen" — players in the reconstructed scenes (demo scene `veo-szene-nah-ki`, foul scene `veo-szene-722`) move too statically and stiffly; body feints (quick hip and shoulder drops, weight shifts, lean, step-overs, changes of direction) must look right and lively while every pose stays physically possible.

## Background

The body pose of each player comes from a body model run on the video (one camera). On its way to the viewer the motion passes several
steps that make it safe but also flatten it (found in the current chain):

- Trunk, pelvis and shoulder directions are smoothed strongly over time (fast changes, as in a feint, are cut off and their speed is
  capped), the same for every player and every moment.
- The pelvis is always kept square to the trunk: a hip drop or a sideways tilt of the pelvis cannot appear on its own.
- The trunk is one rigid piece from pelvis to neck; the lower and upper back cannot bend separately, the shoulders cannot be raised.
- The path of the body over the ground is smoothed and its acceleration limited, so a quick sideways shift of the weight is flattened.
- The body model reads only every scene frame from the nearest video frame; about one video frame in six is never used.
- No measurement says how much of the measured movement reaches the viewer; changes can be judged only by eye.

## Clarifications

### Session 2026-11-30

- Q: Should the body model also be run on all video frames (today about one in six is never read)? → A: Measure first: reuse the
  existing readings; read the missing frames only where the measurement shows that quick feints are lost for lack of frames, and then
  first for the two test scenes.
- Q: How should the comparison of old and new motion look? → A: Overlaid: one figure with the previous motion as a translucent ghost on
  top, the video next to it.
- Q: Should players and moments without body readings (motion from running patterns) become livelier too? → A: Yes, but nothing
  invented: the running patterns get natural follow-through of arms, trunk and hips that depends on speed and curve; feints are shown only
  where they are measured.
- Q: The baseline keeps 76 % of the measured movement in the whole band (slow lean and turning dominate it) but only 40 % of its quick
  part (2-6 Hz) where the feints are, and keeping more of the quick part raises the jitter slightly above today's tiny level (0.04-0.15°).
  How are the targets set? → A: The kept share is measured on the quick part (2-6 Hz) with the target of at least 70 %; jitter may rise
  as long as it stays invisible: at most 0.3° for trunk, pelvis and shoulders and 0.5 cm sideways.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Measure how lively the motion is (Priority: P1)

The owner runs one command on a scene and gets, per player and for the whole scene, numbers that say how much of the movement the body
model measured survives to the viewer (trunk, pelvis, shoulders, lean, sideways weight shift) and how much of it is noise; plus a list of
the moments with the strongest quick upper-body and hip movement (feint candidates) with their time in the video.

**Why this priority**: Without a measurement every later change is a matter of taste and cannot be compared; the moments list is also
where the owner looks at feints first.

**Independent Test**: Run the measurement on the demo scene as it is today: it reports the kept share of movement per body part and
player, a noise value, and at least five candidate moments with video time; the numbers are the same on a second run.

**Acceptance Scenarios**:

1. **Given** a scene with body-model readings, **When** the measurement runs, **Then** for every player with readings it reports, per
   body part (trunk lean, trunk twist, pelvis tilt, shoulder tilt, sideways body shift), the share of the measured movement in the range
   of human body movement that the viewer shows, and the remaining jitter.
2. **Given** the same scene, **When** the measurement runs, **Then** it lists the moments with the strongest quick upper-body or hip
   movement (player, video time, body part, size), sorted by size.
3. **Given** a player without body-model readings (only filled-in motion), **Then** the player is listed as "not measured" with the reason
   instead of a number.

---

### User Story 2 - Feints and quick upper-body movement come through (Priority: P1)

When a player drops a shoulder, dips the hips, leans into a change of direction or shifts the weight from one leg to the other, the figure
in the viewer does the same, with the speed and size seen in the video; standing and jogging players no longer look like they glide.

**Why this priority**: This is the owner's complaint; it is the visible result.

**Independent Test**: For the feint candidates of the demo scene, compare the figure with the video at the same time (slow motion): the
direction, timing and rough size of the movement match; the measurement shows a clearly larger kept share than before; no new rule
violations.

**Acceptance Scenarios**:

1. **Given** a moment where the body model measures a quick shoulder drop or hip dip, **When** the scene is played, **Then** the figure
   shows it at the same time and at least half as large as measured.
2. **Given** a reading that jumps for a single frame (a misreading), **Then** the figure does not follow the jump (no flicker).
3. **Given** any frame after the change, **Then** the pose is still physically possible: joint ranges kept, feet do not slide on the grass,
   bone lengths constant (the existing motion rules report no more violations than before).

---

### User Story 3 - A more articulated trunk and pelvis (Priority: P2)

The pelvis can tilt and drop on its own (weight on one leg, hip dip in a feint), the lower and upper back can bend separately (a player
leaning into a curve with the chest while the hips stay level), and the shoulders can lift; only where the readings support it.

**Why this priority**: Without these degrees of freedom some feints cannot be shown at all, however little is smoothed.

**Independent Test**: For players standing on one leg or dipping the hip in the demo scene, the pelvis line of the figure tilts like the
measured one; for a player leaning into a turn, chest and pelvis lean by different amounts as measured.

**Acceptance Scenarios**:

1. **Given** a reading in which the pelvis tilts relative to the trunk, **Then** the figure's pelvis tilts by the measured angle (within
   the physical range).
2. **Given** a reading in which chest and pelvis lean or twist by different amounts, **Then** the figure's back bends between them.
3. **Given** a reading without these details (far player, partly hidden), **Then** the figure keeps today's simpler trunk without jumps
   when the detail comes and goes.

---

### User Story 4 - Weight shifts in the body path (Priority: P2)

The body centre moves sideways with a feint or a step-over: a quick shift to one side and back is visible in the path over the ground,
instead of the smooth line the player follows today.

**Why this priority**: A feint is a shift of the weight; upper-body motion without it still looks stiff.

**Independent Test**: For the feint candidates, the sideways movement of the body centre over the ground in the viewer follows the one
measured in the video (direction and timing), while the path of a player running straight stays as calm as today.

**Acceptance Scenarios**:

1. **Given** a measured sideways shift of the body centre of at least 15 cm within half a second, **Then** the figure shifts in the same
   direction at the same time.
2. **Given** a player running straight at constant speed, **Then** the path shows no more side-to-side jitter than today.

---

### User Story 5 - Compare old and new motion (Priority: P3)

The owner chooses a player and a time range and sees the new motion with the previous one overlaid as a translucent ghost on the same
figure, in slow motion, next to the video at the same time; and can export it as a short video to judge or share.

**Why this priority**: Judging motion needs moving pictures, not stills; the comparison makes each step of the work reviewable.

**Independent Test**: Open the comparison for one feint candidate: both versions and the video play in sync at quarter speed; a short
video file can be written for the same range.

**Acceptance Scenarios**:

1. **Given** a scene with a previous and a current motion, **When** the owner opens the comparison for a player and time range, **Then**
   the figure plays the new motion with the previous one as a ghost on top, in sync with the video frame, adjustable speed down to a
   quarter.
2. **Given** a scene without a previous motion, **Then** the comparison says so and shows the current motion only.
3. **Given** a chosen range, **When** the owner exports it, **Then** a short video of the comparison is written (local, not shared).

### Edge Cases

- Players far from the camera (small in the image) or partly hidden: their readings are noisier; the motion there must fall back to the
  calmer behaviour instead of showing noise as movement.
- Two players in a duel overlapping in the image: readings can swap or merge; no feint may be invented from a swap.
- Falling and lying players (fouls): their motion must keep working as today (falls are not feints).
- Goalkeeper dives and jumps: out of scope for this feature; they must not get worse.
- Gaps without readings (filled-in motion): gets the natural follow-through of the running patterns (FR-013a) but no invented feints, and
  the transitions to measured motion must not jump.
- Very quick genuine movements (a few frames) next to single-frame misreadings: the first must survive, the second must not.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST measure, per scene and player, how much of the measured upper-body, pelvis, lean and sideways body-shift
  movement reaches the viewer, separately for the range of human movement and for higher-frequency jitter, and report it in a form that
  can be compared between runs.
- **FR-002**: The measurement MUST list feint candidates (player, video time, body part, size) found from the measured movement.
- **FR-003**: The measurement MUST be repeatable: the same input gives the same numbers.
- **FR-004**: The motion shown MUST keep quick movements of trunk, pelvis, shoulders and lean that the readings show consistently over
  several frames, and MUST suppress changes that appear in a single frame only or that the reading itself marks as uncertain.
- **FR-005**: How strongly the motion is smoothed MUST depend on how trustworthy the reading is (for example the player's size in the
  image, occlusion, agreement between neighbouring frames), not be one fixed setting for every player and moment.
- **FR-006**: Every shown pose MUST stay physically possible: joint ranges, constant bone lengths, feet on the grass and not sliding, no
  arm or leg through the body; the existing motion check MUST report no more violations than before the change.
- **FR-007**: The pelvis MUST be able to tilt and drop relative to the trunk within the human range when the reading shows it.
- **FR-008**: The trunk MUST be able to bend between pelvis and chest (lower and upper back separately) and the shoulders MUST be able to
  lift when the reading shows it.
- **FR-009**: The path of the body over the ground MUST show measured quick sideways weight shifts while a steady run stays as calm as
  today.
- **FR-010**: The existing body readings are reused. The body model MUST be read on the missing video frames only where the liveliness
  measurement shows that quick movements are lost for lack of frames, and then first for the two test scenes; the time it takes is
  reported. The scene frame rate of the viewer stays as it is.
- **FR-011**: A scene MUST keep its previous motion next to the new one until the owner has accepted the change, so both can be compared.
- **FR-012**: The comparison view MUST show the new motion with the previous motion overlaid as a translucent ghost on the same figure,
  next to the video, in sync for a chosen player and time range, at speeds down to a quarter, and MUST be able to write a short local video
  of it.
- **FR-013**: Falls, lying players and filled-in gaps MUST behave as today or better; no feint may be produced where the readings of two
  players swap.
- **FR-013a**: Motion from running patterns (players or moments without body readings) MUST get natural follow-through of arms, trunk and
  hips that depends on speed and curvature of the path (arm swing, trunk bounce and lean into curves, weight shift at a change of
  direction); it MUST NOT show feints or other movements that were not measured.
- **FR-014**: All information MUST come from the video (own measurement); external tracking data may at most serve as a second opinion,
  no metadata.
- **FR-015**: Texts of the comparison view MUST be available in German and English.

### Key Entities

- **Body reading**: the body model's estimate of a player's joints in one video frame, with how trustworthy it is (size in the image,
  occlusion, agreement with neighbours).
- **Shown motion**: the pose per scene frame the viewer plays after all checks and limits; a scene can hold a previous and a current one.
- **Liveliness report**: per scene and player, the kept share of measured movement per body part, the jitter, and the list of feint
  candidates.
- **Feint candidate**: a moment of strong, quick upper-body, pelvis or sideways body movement: player, video time, body part, size.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In the demo scene, the share of the quick part (2-6 Hz) of the measured trunk, pelvis and shoulder movement that the viewer
  shows rises to at least 70 % on average over the players with readings (baseline 40 %; the whole band 0.5-6 Hz was already at 76 %).
- **SC-002**: The jitter (movement faster than a human body part can turn back and forth, above 6 Hz) in the shown motion stays invisible
  in both test scenes: at most 0.3° RMS for trunk lean, twist, pelvis and shoulder tilt and at most 0.5 cm RMS for the sideways shift
  (baseline 0.04-0.15° and 0.2 cm).
- **SC-003**: The motion check reports no more rule violations than before in both test scenes (today 0.2 % in the close scene).
- **SC-004**: For the five largest feint candidates of the demo scene, the owner judges in the comparison view that the figure's movement
  matches the video in direction and timing in at least four of the five.
- **SC-005**: The owner judges the players in the demo scene as no longer stiff when watching the scene at normal speed.
- **SC-006**: The foul scene shows its falls at least as well as before (owner's judgement in the comparison view).
- **SC-007**: Preparing a scene takes at most twice as long as today when the body model is not run again; reading more video frames, if
  chosen, is reported with its own time.

## Assumptions

- The body model (SAM 3D Body) stays the source of the pose; its existing readings are reused, a new run on the missing video frames only
  follows when the measurement shows it is needed (FR-010).
- "The range of human body movement" is taken as up to about 6 turns back and forth per second for trunk, pelvis and shoulders; faster
  changes count as jitter. The plan fixes the exact bands.
- The two test scenes are the demo scene (`veo-szene-nah-ki`) and the foul scene (`veo-szene-722`); other scenes follow without tuning.
- One camera: some quick movements towards or away from the camera are not measurable; they are not invented (do not over-optimise; more
  cameras later).
- The viewer's figure (feature 017 template or the previous model) can show the added degrees of freedom of pelvis, back and shoulders;
  the skeletons of both have the needed bones.
- Scene data, videos and exported comparison videos show minors and stay local.
