# Feature Specification: Body collision

**Feature Branch**: `026-body-collision`

**Created**: 2026-12-05

**Status**: Draft

**Input**: User description (owner, 2026-12-04), after seeing the rear leg show through the front leg when a player's legs cross: "das
hintere Bein schaut durch das vordere durch". "Ich dachte wir hätten schon Logik für Penetrationsvermeidung, dass z.B. keine Arme durch
den Kopf oder Oberkörper gehen. Warum nutzen wir das nicht auch für Beine?" "Können wir das nicht allgemein lösen? Also einmal einen
Körper modellieren und dann Hinderniserkennung machen, damit sowas nirgends mehr auftaucht? Das wirkt mir alles sehr frickelig."

## Background

The players' poses come from a single video camera. The pose knows the limbs only as lines between joints, so it often puts one body part
inside another: a leg through the other leg in a crossing step, knees drawn into each other, a foot swinging through the standing foot, a
forearm through the belly, a hand through the head. The figure then shows one part through another.

Today this is handled case by case:

- arms and hands are kept out of the player's own trunk and head when a scene is built (the trunk as an oval cylinder, the head as a
  sphere, sizes set by hand);
- in the viewer, arms are kept out of the figure's skull a second time;
- body volumes of the whole body exist, but only for contact between different players.

Nothing keeps a leg out of the other leg. Each case has its own shapes, sizes and rules, and its own side effects.

The goal agreed with the owner: model the body once and keep every part out of every other part it may not touch, with one method, so
that a part through another part does not appear anywhere.

### Measured on main (2026-12-04)

Demo scene `veo-szene-nah-ki`, 20 players, 250 frames, the existing body volumes, every pair of parts of the same player that do not meet
at a joint:

| Pair | Player-frames overlapping more than 1 cm | of them more than 3 cm |
|---|---|---|
| thigh against thigh | 380 | 230 |
| shin against shin | 268 | 155 |
| foot against foot | 94 | 34 |
| forearm against trunk | 8 | 0 |
| forearm against forearm | 2 | 0 |
| **any pair** | **555 of 4997 (11 %)** | |

A thigh against the other leg's shin was not counted yet.

A trial that corrected the legs frame by frame (turning the knee, swinging the free leg out) cut the leg overlaps from 459 to 123
player-frames, but its correction jumped by up to 26 cm from one frame to the next (99th percentile 7 cm) and was dropped. In 72 of the
remaining cases both feet stood on the ground.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See where body parts pass through each other (Priority: P1)

For a scene, the owner gets one measurement of self-collision: for every player and every pair of body parts that may not touch, in how
many frames they overlap and how deep. The body is modelled once per body type, fitted to the actual figure of that type. The measurement
is part of the scene build output and of the viewer's figure check, and it is the baseline every later step is judged against.

**Why this priority**: without one measurement over all pairs, gaps like leg against leg stay unseen (it was never checked), and no fix
can be shown to work.

**Independent Test**: build or check the demo scene and read the report: every player, every forbidden pair, frames and depth, plus the
fit of the body model to each figure.

**Acceptance Scenarios**:

1. **Given** the demo scene as it is today, **When** the measurement runs, **Then** it reports per player and per pair of parts the frames
   with an overlap and the deepest overlap, and it finds at least the leg overlaps measured above.
2. **Given** a body type, **When** its body model is made, **Then** every body part has a volume fitted to that figure, and the report
   states how closely the volumes follow its skin.
3. **Given** two parts that meet at a joint (thigh and shin at the knee), **When** they overlap there, **Then** this is not counted.

---

### User Story 2 - No body part through another in the built scene (Priority: P2)

When a scene is built, every player's motion is corrected so that no body part passes through another part it may not touch. The
correction is as small as possible, follows the motion smoothly over time, keeps bone lengths and joint limits, and leaves feet that stand
on the ground where they are. It replaces the arm-only correction of today.

**Why this priority**: this is the visible change the owner asked for; it needs the model and the measurement of story 1.

**Independent Test**: build the demo scene with and without the correction; compare the measurement of story 1, the smoothness of the
correction, foot slip and the fidelity to the video; look at side-by-side clips.

**Acceptance Scenarios**:

1. **Given** a crossing step in which one leg passes through the other, **When** the scene is built, **Then** the legs pass in front of or
   behind each other without entering each other, and the rear leg is not seen through the front leg.
2. **Given** a forearm in front of the belly or a hand at the head, **When** the scene is built, **Then** the arm rests against the body or
   the head instead of entering it.
3. **Given** a player standing with both feet on the ground, **When** the correction moves a leg, **Then** neither foot slides.
4. **Given** a pose with no overlap, **When** the scene is built, **Then** the pose is unchanged.
5. **Given** a frame where an overlap starts or ends, **When** the scene plays, **Then** the corrected limb moves without a visible jump.

---

### User Story 3 - The viewer shows what the build corrected (Priority: P3)

The figure in the viewer has its own size and proportions per player (fitted to the player). Its body parts must not pass through each
other either: the correction of story 2 uses the same body the viewer shows, so the viewer needs no second correction of its own (the
skull check of the arms today) and adds no cost in the browser.

**Why this priority**: a correction computed on a different body than the one shown leaves small pokes in the viewer, or forces a second
fix there; it follows story 2.

**Independent Test**: run the viewer's figure check on the demo scene with the built correction and without the viewer's own arm check;
look at hands at the head and arms in front of the body in the viewer.

**Acceptance Scenarios**:

1. **Given** the corrected scene, **When** the viewer's figure check runs, **Then** it finds no pair of parts through each other beyond
   the touching tolerance.
2. **Given** the viewer without its own arm-and-skull check, **When** a player puts a hand to the head, **Then** the hand touches the head
   and does not enter it.
3. **Given** the viewer before and after this story, **When** the frame time is measured, **Then** it is not higher.

---

### Edge Cases

- **Both feet on the ground, legs overlapping**: the feet may not slide. Where the overlap cannot be removed with the feet in place, the
  place of a standing foot may change for its whole time on the ground (it then stands still at the corrected place), never during it.
- **Legs crossing in the video**: crossing steps and tackles are real. The legs may pass in front of or behind each other; only entering
  each other is removed.
- **Touching is allowed**: hands on the head or the hips, knees touching, arms against the body. Overlaps up to the touching tolerance
  are not corrected and not counted.
- **Players on the ground** (falling, lying, getting up): their poses are corrected as well. The ground itself is not a body part here.
- **Unseen or filled-in frames** (occluded players, gaps filled between seen frames): corrected like seen frames; the correction is
  smooth across the boundary.
- **No correction possible within the limits** (a pose the joint limits cannot separate): the overlap is reduced as far as the limits
  allow and reported, never hidden.
- **Short scenes and players present for a few frames only**: the correction stays smooth over the frames a player is present.
- **Seeking, pausing and playing backwards in the viewer**: the correction is part of the built poses, so it is the same in every case.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: There MUST be one body model per body type, fitted once to the actual figure of that type: a volume for each part (head,
  trunk, pelvis, upper arms, forearms, hands, thighs, shins, feet), sized and placed from the figure's skin.
- **FR-002**: The body model MUST follow each player's size and proportions as the viewer fits the figure to the player.
- **FR-003**: The body model MUST come with a table of which pairs of parts may touch (parts meeting at a joint) and which may not. Every
  pair not allowed to touch MUST be checked; no pair may be left out by a special case.
- **FR-004**: The system MUST measure self-collision for a scene: per player and per forbidden pair, the frames with an overlap above the
  touching tolerance and the deepest overlap; per scene the totals. The measurement MUST be part of the scene build output and of the
  viewer's figure check.
- **FR-005**: The measurement MUST also report the fit of the body model to each figure (how far the volumes stand out of the skin or lie
  inside it).
- **FR-006**: When a scene is built, the system MUST correct every player's motion so that no forbidden pair overlaps beyond the touching
  tolerance.
- **FR-007**: The correction MUST be as small as possible and MUST leave poses without an overlap unchanged.
- **FR-008**: The correction MUST be smooth over time: no jumps from one frame to the next, also where an overlap starts or ends.
- **FR-009**: The correction MUST keep bone lengths and the joint limits of the existing motion pipeline, and every corrected pose MUST be
  physically possible.
- **FR-010**: The correction MUST NOT make a foot slide while it stands on the ground. A standing foot's place may only change for its
  whole time on the ground (Edge Cases).
- **FR-011**: The correction MUST replace the existing case-by-case corrections (arms against trunk and head when building; arms against
  the skull in the viewer) once it covers them.
- **FR-012**: The correction MUST run when the scene is built, not in the browser, and MUST be applicable to an already built scene.
- **FR-013**: The system MUST report, per scene, what the correction did: overlaps before and after per pair, how far and how smoothly
  joints were moved, foot slip before and after, and the overlaps it could not remove.
- **FR-014**: The system MUST provide side-by-side clips (before and after, slow motion, several camera angles) of crossing steps, arms
  in front of the body and hands at the head, for the owner to judge. Clips of players stay local.
- **FR-015**: The body model MUST be stored so that a later body physics feature can use it unchanged.
- **FR-016**: The correction MUST use only the information from the video and the body model; no motion capture of real people and no
  bought animation.

### Key Entities

- **Body model**: per body type, the set of body part volumes fitted to that figure, and the contact table. Follows the player's size and
  proportions.
- **Body part volume**: one part of the body (for example the left thigh): the bone it moves with, its shape and size.
- **Contact table**: for each pair of body parts, whether they may touch (they meet at a joint) or not.
- **Self-collision report**: per scene, per player and per forbidden pair: frames with an overlap and the deepest overlap; before and after
  the correction; the fit of the model to each figure.
- **Correction**: per player and frame, how the pose was changed; with how far joints moved, how smoothly, and the foot slip.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: On the demo scene, the player-frames in which any forbidden pair overlaps by more than 1 cm go from 555 of 4997 (11 %) to 0.
- **SC-002**: The correction changes by at most 1 cm from one frame to the next for 99 % of joint-frames, and by at most 3 cm anywhere.
- **SC-003**: Foot slip of standing feet is not higher than before the correction (the gait and contact measure of the scene build).
- **SC-004**: Bone lengths change by less than 1 mm; joint-limit violations do not increase.
- **SC-005**: Poses without an overlap are unchanged; over the whole scene, the mean joint change is below 1 cm and no joint moves more than
  15 cm.
- **SC-006**: The fidelity of the motion to the video (the existing fidelity measure of the scene) gets worse by no more than 2 %.
- **SC-007**: Every body part volume follows its figure's skin within 1 cm for 95 % of the skin around it, for every body type.
- **SC-008**: In the viewer, the figure check finds no forbidden pair overlapping by more than 1 cm on the demo scene, without the viewer's
  own arm check, and the viewer's frame time does not rise.
- **SC-009**: The owner judges the side-by-side clips: no body part is seen through another, and the corrected motion looks natural.
- **SC-010**: The correction adds less than 1 minute to building the demo scene.

## Assumptions

- **Touching tolerance**: overlaps up to 1 cm count as touching (skin and muscle give way; the volumes are approximations) and are neither
  corrected nor counted.
- **Pairs at a joint may touch**: thigh and shin at the knee, upper arm and forearm at the elbow, and so on; their overlap near the joint
  is not a collision.
- **Body types**: the five presets of the template figure; a new preset gets its body model when it is built.
- **Order of delivery**: measurement first (story 1), then the correction (story 2), then the viewer (story 3); each story is its own pull
  request and the owner judges each before the next.
- **Contact between different players** stays as it is (handled by the gait and contact feature); this feature covers parts of the same
  player only.
- **Out of scope**: garments and cloth (handled by the cloth feature), the ball, hair, the ground as a collision partner, and body physics
  itself (a later feature that will reuse the body model).
- **Single camera**: the correction does not try to recover what the camera could not see; it only removes what is physically impossible.
- **Privacy**: clips and renders of players stay local; documents and pull requests carry numbers only.
