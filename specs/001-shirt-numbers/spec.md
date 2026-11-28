# Feature Specification: Shirt Numbers from the Video

**Feature Branch**: `001-rueckennummern`

**Created**: 2026-11-22

**Status**: Implemented. SC-001 (80 % of the visible numbers) and SC-003 (1.3 identities per player) are missed, see the results in [research.md](research.md) and [tasks.md](tasks.md). The measuring tool of this feature was replaced by feature 003.

**Input**: User description: "Determine shirt numbers and player identity ourselves from the video stream, without Veo data. For every player track of the own team, read the shirt number from the video frames, using our own digit recogniser that runs locally (no external services, no images of the youth players leave the machine). Merge tracks with the same team and the same number into one player, so that a player keeps one identity across the scene. In the viewer, the numbers that were read appear on the shirt and in the player selection. Goal: the method later works with our own cameras, which supply no Veo data; Veo numbers serve at most to cross-check the hit rate."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Shirt number per player from the video (Priority: P1)

A coach opens an evaluated scene of a home match. Every player whose back is legible at some point in the
scene carries the number he wears in the video. The number comes solely from the video frames; position data
or numbers from a third-party provider (Veo) do not feed in.

**Why this priority**: Without a number, a player is only "red player S3". Coaches and players want to find
themselves and others again. With our own cameras there will be no third-party source for numbers any more;
the number from the image is the only one.

**Independent Test**: Evaluate one of the two reference scenes without third-party data and compare the
assigned numbers with a reference list (which player wears which number).

**Acceptance Scenarios**:

1. **Given** a scene in which a player runs with his back to the camera several times, **When** the scene is
   evaluated, **Then** his figure carries his real shirt number.
2. **Given** a player whose back is never legible, **When** the scene is evaluated, **Then** he stays without
   a number and is recognisable as "number unknown", instead of being given a guessed number.
3. **Given** contradictory readings for a player (for example 6 and 9), **When** no reading clearly
   prevails, **Then** the number stays unknown.

---

### User Story 2 - One player, one identity across the whole scene (Priority: P2)

A player who was briefly occluded in a crowd keeps his identity afterwards. Anyone who follows a player in
the viewer stays with him, instead of the figure disappearing and reappearing as a new, nameless player.

**Why this priority**: Today a player falls apart into a good two tracks on average over 25 seconds. This is
disruptive when following a player and in every later evaluation (running paths, statistics).

**Independent Test**: In a reference scene, count into how many separate identities each real player falls
apart, before and after.

**Acceptance Scenarios**:

1. **Given** two track pieces of the same team that are separated in time and have the same number read,
   **When** the scene is evaluated, **Then** they appear as one player.
2. **Given** two track pieces of the same team with the same number that are on the pitch at the same time,
   **When** the scene is evaluated, **Then** they are not merged, and at most one of them keeps the number.

---

### User Story 3 - Numbers in the viewer (Priority: P3)

In the viewer, the number that was read is on the figure's back, in the sign above the head and in the player
selection ("Wir 15", German UI text for "We 15", i.e. own team, number 15). Players without a number read can
also be selected in the selection and are clearly marked as "unknown".

**Why this priority**: Makes P1 and P2 visible to coaches and players; without P1 it has nothing to display.

**Independent Test**: Open an evaluated scene in the viewer and check that back, sign and selection show the
same number and that unknown players are recognisable.

**Acceptance Scenarios**:

1. **Given** a player with number 15 read, **When** he is selected in the viewer, **Then** shirt, sign and
   selection show the 15.
2. **Given** a player without a number read, **When** the selection is opened, **Then** he can be selected
   there and is marked as unknown; no invented number is on his shirt.

---

### User Story 4 - Cross-check the hit rate (Priority: P4)

Anyone who improves the method can measure for a scene how many numbers are right, how many are wrong and how
many stay unknown. A reference list serves as the comparison; for the existing Veo recordings this may be
Veo's number assignment. The reference does not influence the result.

**Why this priority**: Without measurement, it is impossible to judge whether a change reads better or worse.
Useful, but not visible to coaches.

**Independent Test**: Run the measurement for a reference scene; it reports right, wrong and unknown numbers.
An evaluation with and without a reference yields the same numbers.

**Acceptance Scenarios**:

1. **Given** an evaluated scene and a reference list, **When** the measurement runs, **Then** it reports right,
   wrong and unknown numbers per team.
2. **Given** the same scene without a reference list, **When** it is evaluated, **Then** the assigned numbers
   are the same as with a reference list.

### Edge Cases

- A player shows only the front or is too far away, so that the number is never legible.
- Similar digits: 6 and 9, 1 and 7, 3 and 8; two-digit numbers where one digit is occluded (66 is read as 6).
- Goalkeepers wear different shirts and number colours than the outfield players.
- Referees and assistant referees have no shirt number and get none.
- Both teams may have the same number; within a team, each number is worn by only one player at a time.
- Substitutions: one player leaves the pitch, another comes on; the number then belongs to whoever wears it.
- Substitutes in bibs at the edge are already not treated as players today and get no number.
- Other shirt and number colours (opponents change, the home shirt changes); reading must not depend on
  today's colours.
- Blurred frames during fast movements and frames in which an arm or another player occludes the number.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST determine shirt numbers solely from the video frames and the existing camera
  calibration; third-party data (Veo positions, Veo numbers) must not influence the result.
- **FR-002**: Reading MUST run entirely on the own machine; no image and no image crop of a player may go to
  an external service.
- **FR-003**: For every player track, the system MUST give a number with a confidence or treat the track as
  "number unknown"; a number is assigned only if the readings clearly support it.
- **FR-004**: The system MUST prevent two players of the same team from wearing the same number at the same
  time.
- **FR-005**: The system MUST merge track pieces of the same team with the same number that are not on the
  pitch at the same time into one player.
- **FR-006**: Referees and assistant referees MUST stay without a number.
- **FR-007**: The viewer MUST show the number that was read on the shirt, in the sign above the head and in
  the player selection; players without a number MUST be selectable and marked as unknown, without an invented
  number on the shirt.
- **FR-008**: The system MUST provide a measurement that compares assigned numbers with a reference list
  (right, wrong, unknown per team); the reference list must not change the assignment.
- **FR-009**: Image crops and intermediate results MUST stay local with the raw data and not get into the data
  published for the viewer; the viewer receives only numbers.
- **FR-010**: Reading MUST work independently of particular shirt and number colours.
- **FR-011**: A reference scene of 25 seconds MUST take at most 5 minutes longer to evaluate with number
  reading than today, on the existing hardware.
- **FR-012**: Before the evaluation, it MUST optionally be possible to give a list of the numbers a team wears
  in the match (squad); if it is given, the system assigns only numbers from the list. Without a list, all
  numbers from 1 to 99 are possible. Names are not recorded.

### Key Entities *(include if feature involves data)*

- **Player track**: a contiguous piece in which a person was followed on the pitch; has team, time span and
  ground position per frame (already exists).
- **Number reading**: a single reading from one video frame; belongs to a track, has the number read,
  confidence and time.
- **Player**: one or more track pieces of the same person; has team, number (or unknown) and the confidence of
  the number.
- **Squad** (optional): numbers that a team wears in the match.
- **Reference list** (for the measurement only): which number belongs to which player, for example from Veo.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In both reference scenes, at least 80 % of the outfield players whose back is clearly visible at
  least once in the scene get their correct number.
- **SC-002**: At most 5 % of the players in the reference scenes wear a wrong number (better unknown than
  wrong).
- **SC-003**: A real player falls apart into at most 1.3 identities on average over a 25-second scene (today
  around 2.1).
- **SC-004**: In no frame do two players of the same team wear the same number.
- **SC-005**: Evaluating a 25-second scene with number reading takes at most 5 minutes longer than today.
- **SC-006**: The data published for the viewer contain no image crops of players; during evaluation, no
  connection carrying image data goes outside.

## Assumptions

- For now only home matches on the own pitch are processed; the two reference scenes are the scenes starting
  at video seconds 705 and 722 of the match of 2026-11-01.
- The shirt number is large on the back; numbers on the chest or shorts are not read.
- A number is legible only above a certain size in the image (for the Veo recordings, from about 28 pixels of
  back height); players further away often stay unknown. Our own cameras with higher resolution are meant to
  improve this later.
- For the measurement on the existing recordings, Veo's number assignment counts as the reference, although
  Veo itself makes errors; deviations are checked on a sample basis against the video.
- Ready-made, general text recognition is not enough for such small digits (test: about 4 of 16 backs right);
  a recogniser tailored to shirt numbers is needed.
- The own player tracking from the previous work (without Veo) is the foundation; its tracks continue to be
  used.
- Player names are not part of this feature (data of minors); it stays with numbers.
