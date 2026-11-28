# Feature Specification: Own Reference Instead of Veo

**Feature Branch**: `003-eigene-referenz`

**Created**: 2026-11-23

**Status**: Implemented. The reference itself is incomplete (T013 is open: 27 and 73 spots undecided), so SC-001 to SC-004 are not measured yet, see [research.md](research.md) R15 and R16. Clear spots are answered automatically (`tools/auto_answer.py`, R14), which this specification does not describe.

**Input**: User description (amended after feedback: only disputed or unclear spots, such as occlusions, are to be
reworked by hand): "Own reference instead of Veo: measurements (identity per player, wrongly assigned time, identity
switches, shirt numbers, ground position) should run against a self-made reference, with Veo only as a second opinion
alongside. For this, a local review tool in the browser: it shows frames of a scene at intervals (about every 2 s)
with the detected boxes, proposes our assignment (player, team, number), and the user only corrects it; about 10–15
minutes per scene. The ground position is checked without Veo via the pitch geometry (foot points on pitch lines), to
clarify whether the depth offset of about 0.9 m between the scene and Veo is an error of the scene. Images of minors
stay local, markings contain no names. In addition, remove the last Veo dependencies in operation without Veo: start
values of the camera calibration (corners from Veo) and match clock from the Veo base match."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Decide disputed spots yourself (Priority: P1)

The coach opens an evaluated scene in the review tool on his own computer. The tool does not show him the whole
scene, only the spots where the assignment is disputed or unclear. These are mainly occlusions and duels, but also
tracks that begin or end in the middle of the pitch, and spots where Veo as a second opinion sees something
different. For each spot it plays a short clip in which the people involved are highlighted before and after. The
coach answers only one question: who is who after the spot? The possible answers are "as proposed", "swapped",
"other person" and "unclear". Where a number is legible, he can enter it.

So that the selection does not overlook anything important, the tool additionally shows a few random inconspicuous
spots as a check.

**Why this priority**: Without an own reference there is no way to tell whether a change to tracking, numbers or
identity is really better or merely fits Veo better. Veo is not always reliable and only knows players to whom it has
itself given a number. The errors arise almost only at occlusions; that is where a human look pays off, and nowhere
else.

**Independent Test**: For one reference scene, decide all disputed spots and the check spots and time it. Then verify
that every spot has an answer and that the reference is stored without images and without names.

**Acceptance Scenarios**:

1. **Given** an evaluated scene, **When** the coach opens the review tool, **Then** he sees the list of disputed
   spots with time and reason and can play the first one.
2. **Given** the evaluation assigned correctly at a spot, **When** the coach chooses "as proposed", **Then** the spot
   is decided without his having to type anything.
3. **Given** the tracking has swapped two players in a duel, **When** the coach chooses "swapped", **Then** the
   reference records that from this spot on the two tracks each show the other person.
4. **Given** at a spot it is impossible to tell who is who, **When** the coach chooses "unclear", **Then** this spot
   does not count in the measurement.
5. **Given** the coach interrupts the work, **When** he opens the tool again later, **Then** all previous answers are
   preserved, and he continues at the next open spot.
6. **Given** a scene has been re-evaluated, **When** the coach opens the tool, **Then** spots already decided remain
   valid, and only new disputed spots are open.

---

### User Story 2 - Measure against the own reference (Priority: P2)

After the review, the evaluation measures a scene against the own reference:
- into how many players of the scene a real person falls apart;
- how much of a player's time belongs to another person;
- how often a player switches person;
- how many players carry the right, a wrong or no number.

Veo appears only as a second opinion alongside. Where Veo and the own reference contradict each other, the report
lists the spots for review.

**Why this priority**: This is the actual benefit of the reference. The metrics from features 001 and 002 become
verifiable without Veo.

**Independent Test**: Generate the report for a reviewed scene. It contains all metrics from the own reference. If the
Veo data is missing entirely, the same report is produced without the Veo column.

**Acceptance Scenarios**:

1. **Given** a reviewed scene, **When** the measurement runs, **Then** all metrics come from the own reference.
2. **Given** Veo data is available, **When** the measurement runs, **Then** the Veo values appear as a second column
   alongside, and spots where Veo and the own reference see different people are listed.
3. **Given** Veo data is missing, **When** the measurement runs, **Then** the report is still produced, just without
   the Veo column.
4. **Given** a person whom Veo does not know (without a Veo number), **When** they have been marked, **Then** they
   count in the measurement.
5. **Given** not all disputed spots are decided, **When** the measurement runs, **Then** the report states how many
   are open and does not count open spots as correct.
6. **Given** the check spots are decided, **When** the measurement runs, **Then** the report estimates how many errors
   remain undetected outside the disputed spots.

---

### User Story 3 - Check ground position without Veo (Priority: P3)

The ground position of the players is checked against the pitch geometry. If a player has a foot on a pitch line, his
true position on that line is known. The distance of the computed position from the line shows how accurate it is,
above all in depth, that is, in the viewing direction of the camera. This clarifies whether the offset of about 0.9 m
between the finished scene and Veo is an error of the scene, an error of Veo, or a difference in the reference point
on the body.

**Why this priority**: The measurement from feature 002 had to subtract this offset without knowing who is right. If
the scene is wrong, that affects running paths, ball contacts and the detection of identity switches.

**Independent Test**: For both reference scenes, collect the spots where a foot visibly stands on a line. For the
finished scene, the raw tracks and, if available, Veo, state the depth error in each case.

**Acceptance Scenarios**:

1. **Given** a player has a foot on a touchline, goal line or penalty-area line, **When** the check runs, **Then**
   the distance of his computed position from the line is reported in depth and across it.
2. **Given** enough such spots per scene, **When** the check runs, **Then** the report gives the mean depth error with
   its spread for each position source and says which source is most accurate.
3. **Given** the check shows a fixed depth error in the finished scene, **When** it has been fixed or justified,
   **Then** the evaluation measures without a subtracted offset.

---

### User Story 4 - Operation entirely without Veo (Priority: P4)

A scene can be evaluated without any Veo file being present. The camera calibration starts from own pitch points
instead of the corners clicked in Veo. Match periods, kick-off time and clock, pitch dimensions and team names come
from an own small match description instead of the Veo base match.

**Why this priority**: With own cameras there is no Veo data. Today, operation without Veo still depends on the Veo
base match and on Veo's corners. The scope is small, but it closes the last gap.

**Independent Test**: Make the Veo data of a recording inaccessible and evaluate a reference scene completely. The
result matches the previous one, and the clock in the viewer shows the correct match time.

**Acceptance Scenarios**:

1. **Given** no Veo file is present, **When** a scene is evaluated, **Then** the evaluation runs through, and the
   scene in the viewer looks the same as before.
2. **Given** an own match description with kick-off times in the video, **When** a scene is evaluated, **Then** the
   viewer shows the correct match time and the correct match period.
3. **Given** a new recording without Veo, **When** the camera is calibrated, **Then** own pitch points suffice as a
   start.

### Edge Cases

- **Many involved:** In a scrum, three or more players are involved at one spot. The coach then assigns each track
  after the spot to a person from before the spot, or "other person", or "unclear".
- **Spots close together:** If two disputed spots of the same players follow each other within a few seconds, they
  are merged into one spot.
- **Person without a box:** A player is visible in the clip but not detected (occluded, lying on the ground). This
  counts as a missed detection, not as a wrong identity.
- **Unknown persons:** Without a legible number, a person gets a neutral label (such as "Wir A", "Gegner C", i.e. own A,
  opponent C) that is valid only within the scene.
- **Error at an inconspicuous spot:** A track changes person without any reason for "disputed". The check spots
  estimate how often this happens; individual such errors can remain undetected.
- **Goalkeeper and referee:** are marked as roles of their own.
- **Substitution in the scene:** One player leaves, another comes on. These are two persons, even if they look
  similar.
- **Contradiction in the own reference:** Two answers imply that the same person is in two places at the same time,
  or two persons of the same team wear the same number. The tool points this out.
- **New evaluation after deciding:** After a change to tracking or identity, the players of the evaluation have
  different names. The answers remain valid because they are tied to time and position in the frame, not to player
  names of the evaluation.
- **Different detection:** If the people are detected anew and the boxes change, the reference can still be matched
  via position in the frame. What can no longer be matched is reported.
- **Foot just beside the line:** Only spots where the foot visibly stands on the line count for the position check.
  When in doubt, the spot is not used.
- **Line width:** Pitch lines are about 10–12 cm wide. This determines the attainable accuracy of the position check
  across the line.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST find disputed spots of a scene by itself, at least:
  - occlusions and close contacts of people;
  - tracks that begin or end in the middle of the pitch;
  - spots where the evaluation split or merged;
  - players whose number is uncertain or contradicts itself;
  - spots where Veo as a second opinion, if available, sees a different person.

  Each spot has a time, the people involved and a reason.
- **FR-002**: The system MUST additionally present a few randomly chosen inconspicuous spots per scene as a check, 5
  by default.
- **FR-003**: A review tool that runs locally on the user's computer MUST play a short video clip for each spot in
  which the people involved are highlighted before and after, together with the evaluation's proposal.
- **FR-004**: The user MUST be able to answer each spot with a single action: "as proposed", "swapped", "other
  person" (per track) or "unclear". Optionally he enters a legible number.
- **FR-005**: Answers MUST be saved continuously and preserved after an interruption.
- **FR-006**: The reference MUST be tied to time and position in the frame, not to names from the evaluation, so that
  decided spots remain valid after a new evaluation. Only new disputed spots are then open.
- **FR-007**: The reference MUST NOT contain images, image excerpts, names or other details that make a person
  recognisable outside the scene. It contains only time, position, role, neutral label, number and answer. It stays
  local with the raw data.
- **FR-008**: Images and video MUST NOT leave the computer. The tool loads nothing from the network that could see
  images, and sends nothing.
- **FR-009**: The measurement MUST determine identities per person, wrongly assigned time, person switches within a
  player, and correct, wrong and missing numbers against the own reference. The reference is the evaluation's
  assignment, corrected at all decided spots. The measurement also counts people whom Veo does not know, and states
  how many spots are open or unclear and how many errors the check spots lead one to expect outside the disputed
  spots.
- **FR-010**: The measurement MUST run without Veo data. If Veo data is available, it MUST show the Veo values as a
  second column and list spots where Veo and the own reference see different people.
- **FR-011**: The system MUST check the ground position at spots where a foot visibly stands on a known pitch line.
  It states the error in depth and across the viewing direction per position source (finished scene, raw tracks, Veo
  if available).
- **FR-012**: Once the depth error of the finished scene is clarified, the measurement MUST manage without a
  blanket subtracted offset. If an offset remains necessary, it MUST come from the own position check, not from Veo.
- **FR-013**: The evaluation of a scene MUST run without any Veo file. Match periods, kick-off times, clock, pitch
  dimensions, team names and colours for the viewer come from an own match description.
- **FR-014**: The camera calibration MUST be able to start without Veo's clicked corners, from own pitch points in
  the frame alone.
- **FR-015**: The tool MUST point out contradictions: the same person in two places at the same time, the same number
  for two persons of a team, one person in two teams.

### Key Entities *(include if feature involves data)*

- **Disputed spot**: a short period with the people involved, a reason (occlusion, track start or end, split, merge,
  number, contradiction with Veo) and the evaluation's proposal.
- **Check spot**: a randomly chosen inconspicuous spot, structured the same way.
- **Answer**: the user's decision on a spot ("as proposed", "swapped", "other person", "unclear"), optionally with a
  number; tied to time and position in the frame.
- **Reference of a scene**: all answers of a scene with the state of processing, together with the evaluation's
  assignment to which they refer.
- **Line spot**: a foot that visibly stands on a known pitch line, with the computed position from each source.
- **Match description**: match periods with kick-off time in the video, pitch dimensions, teams with name and colour
  for the viewer. No personal names.
- **Measurement report**: metrics from the own reference, Veo as a second column, list of contradictions, result of
  the position check.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: All disputed spots and check spots of a 25-second scene are decided in at most 10 minutes.
- **SC-002**: The selection finds the errors: At least 90% of the person switches noticed while deciding or at the
  check spots lie at a disputed spot. At most 15% of the answers are "unclear".
- **SC-003**: In both reference scenes (705 and 722) all disputed spots are decided, and for both there is a
  measurement report with all metrics from the own reference, with and without Veo data.
- **SC-004**: A second decision of 5 spots per scene by the same person agrees with the first in at least 9 of 10
  cases across both scenes. The reference is thus repeatable.
- **SC-005**: The position check finds at least 20 line spots per scene and states the mean depth error for each
  position source. The question whether the offset of about 0.9 m is an error of the scene is answered.
- **SC-006**: With inaccessible Veo data, the evaluation of both scenes runs through. Position, players and numbers
  match the run with Veo data, and the clock shows the same match time.
- **SC-007**: No image and no marking leaves the computer. The reference files contain no image data and no names.

## Assumptions

- **Basis:** The state of feature 002 applies: own tracking, splitting at identity switches, cautious merging, read
  numbers.
- **Who marks:** The coach or a helper from the club who knows the teams. He marks on his own computer. Several
  editors at the same time are not needed.
- **Only disputed spots (user's wish):** Only where the assignment is disputed is it decided by hand. Everywhere else
  the evaluation's assignment counts as the reference. The measurement therefore cannot see errors at inconspicuous
  spots completely; the check spots estimate their extent. This is a deliberate trade-off: little manual work in
  exchange for a reference that follows the own evaluation at inconspicuous spots.
- **Neutral labels:** Persons without a legible number are called "Wir A", "Gegner B" etc. only within the scene.
  No names are recorded.
- **Lens data of the Veo camera:** Focal length, distortion and position of the two lenses are properties of the
  camera and come with the recording. They remain an input for Veo recordings. Own cameras need an own lens
  calibration; that is a feature of its own. Only Veo's clicked corners and the Veo base match are replaced here.
- **Backdrop and aerial image:** They are already computed from the video today and stay as they are.
- **Lines as the yardstick:** The pitch lines lie where the calibration sees them. How accurate the calibration
  itself is, this position check examines as well; if it is not sufficient, that is a finding, not an error of the
  check.
- **Reference scenes:** the scenes from video second 705 and 722 of the home match of 2026-11-01. Further scenes can
  be added later with the same tool.
