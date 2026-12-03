# Feature Specification: Live 4D Match Capture

**Feature Branch**: `024-live-4d-capture`

**Created**: 2026-12-03

**Status**: Draft

**Input**: User description: "Live 4D model capture: small battery-powered camera units (UVC 4K camera + edge board, no mains, no cables) on 5 m masts outside the pitch run on-device detection and 2D pose, send compact timestamped detections over a local router to a fusion laptop (NTP time master, multi-view triangulation to 3D skeletons and ball, physical constraints), which uploads a small live scene stream (about 1 Mbit/s) over mobile uplink to the server; the browser viewer renders the live scene with simple avatars from any free viewpoint with 1-3 s latency. Each unit also records full-quality video locally for the existing offline reconstruction (pose, real textures) which later replaces the live model. Hardware-agnostic requirements (edge board not fixed: Jetson Orin Nano Super vs RK3588-class), pilot with two units on opposite touchlines plus offline evaluation on recorded footage first. Nothing may stand on the pitch."

**Scope**: Today MatchSpace turns a recorded video into a synthetic, freely viewable 4D replica of the match (positions,
body poses, ball) after the fact. This feature adds the other end of the pipe: capture at the pitch with small
self-contained camera units that need no power or network infrastructure, and a live path that delivers the 4D scene
(not video) to the browser within seconds, so that anyone, at the pitch or at home, can follow the match from any
viewpoint they choose. Each player appears as a personal avatar, made once beforehand at an enrolment area next to the
pitch, or as a synthetic avatar where none exists. The full-quality recordings made at the same time feed the existing
offline reconstruction, whose result later replaces the live model. Raw video is never streamed to viewers.

**Related**: [006 viewer and track format](../006-viewer-and-track-format/spec.md) (what the viewer plays),
[007 camera and own tracking](../007-camera-and-own-tracking/spec.md) (calibration, own tracking, no third-party data),
[008 scene pipeline](../008-scene-pipeline/spec.md) (offline reconstruction), [009 body pose](../009-body-pose/spec.md),
[010 ball](../010-ball/spec.md), [001 shirt numbers](../001-shirt-numbers/spec.md) and
[002 player identity](../002-player-identity/spec.md) (who is who), [011 player appearance](../011-player-appearance/spec.md),
[012 team kit](../012-team-kit/spec.md) and [017 player template](../017-player-template/spec.md) (the avatar), and the
planned player store across matches (feature 020).

## Clarifications

### Session 2026-12-03

- Q: How should each player on the pitch be linked to their enrolled player at the start of a match? → A: Automatically,
  from the front and back views and the shirt number recorded at enrolment; the operator only fixes what the system
  flags as uncertain.
- Q: Who may open a live match? → A: Anyone with the match's own link and its password; the password can be included
  in the link so that the operator can hand the link out quickly at the pitch.
- Q: How long may enrolment images and personal avatars be kept? → A: Raw images are deleted as soon as the operator
  accepts the built avatar, and no later than 7 days after enrolment; the avatar (with the data derived from the images
  for identification) is kept until consent is withdrawn or the player leaves the squad.
- Q: On which devices must the live viewer run smoothly? → A: Common phones, tablets and laptops; an average phone of
  the last four years must run smoothly, and the viewer lowers avatar detail by itself on weaker devices.
- Q: May the units send images and shirt numbers to the laptop? → A: Yes. The laptop receives person crops (real
  images) over the local network, reads the shirt numbers and recognises players; units do not send their video, and
  nothing of this leaves the venue.
- Q: Does the enrolment use the cameras of the match units? → A: No, the enrolment area has its own capture equipment.
- Q: Should viewers be able to rewind during the live match? → A: Not in the first release (live only); rewinding the
  whole match from kick-off is the target for a later release.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Record a match with two self-contained units and evaluate it offline (Priority: P1)

The operator carries two camera units, a laptop and a small router to the pitch, puts a unit on a mast behind each
opposite touchline, and records a home match. Nothing is plugged into mains or a cable, and nothing stands on the pitch.
Back home the two recordings, already on one common time axis, are run through the analysis offline. The result is a
report that says how well players, ball and body keypoints are found in each camera, how accurate the combined 3D
positions are, and how fast each candidate edge board can run the analysis.

**Why this priority**: It is the cheapest step that answers the open questions (is the pixel density enough, how accurate
is two-camera triangulation, which edge board is fast enough) before any further unit is built. It also delivers value on
its own: two synchronised, calibrated, full-quality recordings and a report that guides the board decision before live
capture work starts. Adapting those recordings for the existing offline reconstruction is a later story (US5).

**Independent Test**: Record one 90-minute home match with two units. Verify that both recordings cover the whole match
on a shared time axis, that a calibration report exists for each unit, and that the evaluation report is produced from the
recordings alone, with one line per candidate board.

**Acceptance Scenarios**:

1. **Given** two charged units on masts outside the pitch and a started recording, **When** the match is played,
   **Then** each unit records the full match locally and the two recordings can be aligned to better than one video frame.
2. **Given** the two recordings, **When** the evaluation runs, **Then** it reports player and ball detection rates, 2D
   keypoint rate, 3D position error against reference points of known pitch coordinates, and analysis rate per candidate board.
3. **Given** a mast that moves in the wind during the match, **When** the evaluation runs, **Then** the report states the
   resulting calibration drift per unit instead of hiding it.

---

### User Story 2 - Live scene from two units to any viewer (Priority: P2)

With the same two units, the operator starts the live mode. Each unit analyses its own camera image on the spot and sends
only small results to the laptop. The laptop combines them into one 3D scene and publishes it to the server over the
mobile network. A viewer opens the match in the browser, sees the players and the ball move as avatars (personal where
available, synthetic otherwise, see story 3) within a few seconds of reality, and moves the virtual camera anywhere: free flight, following a player, following the ball, or a
preset view.

**Why this priority**: This is the product's live promise. It depends on the evaluation (story 1) only for choosing the
edge board; the two-unit area (the half that both units see) is enough to prove it.

**Independent Test**: With two units live over a 90-minute match, a viewer at home and a viewer at the pitch each watch
the shared half, and the measured delay between a real event and its appearance stays within the target.

**Acceptance Scenarios**:

1. **Given** live mode with two units, **When** a player kicks the ball, **Then** a viewer sees the kick within 3 s (typical)
   and the ball and player positions match the reference points of known pitch coordinates within the accuracy target
   (SC-005).
2. **Given** a viewer who joins at minute 40, **When** the viewer opens the match, **Then** the current state is shown
   within 5 s and no earlier history is needed to start watching.
3. **Given** a viewer, **When** the viewer picks any viewpoint, **Then** the scene is shown from there without any action
   by the operator.
4. **Given** the match link without its password, **When** a person opens it, **Then** the password is asked for and
   a wrong password is refused. **Given** the link with the correct password included, **When** a person opens it,
   **Then** the match opens directly.

---

### User Story 3 - Personal avatars from a one-time enrolment (Priority: P2)

Before the match, the operator measures each player once in a small enrolment area next to the pitch. From this the
system builds a personal avatar with the player's body proportions, face, hair and skin tone, wearing the team kit. In
the live scene each recognised player appears as their own avatar. A player who was not measured, who has not agreed,
or whom the system cannot identify with enough confidence appears as a synthetic avatar in the team kit. The avatar
stays available for later matches.

**Why this priority**: The live scene is meant to look like the real match, with the real players. It depends on the live
scene (story 2) only for display; the synthetic fallback keeps story 2 fully usable without any enrolment.

**Independent Test**: Enrol a squad, then run a live match (or replay recorded two-unit data as live). Verify that each
enrolled player who agreed appears with the personal avatar, that everyone else appears with a synthetic one, and that
no player appears with another player's personal avatar.

**Acceptance Scenarios**:

1. **Given** a squad enrolled before the match, **When** the match goes live, **Then** each enrolled player with consent
   on record appears with their own avatar, and the avatars were available to viewers at kick-off.
2. **Given** a player who was not enrolled, **When** that player is on the pitch, **Then** a synthetic avatar in the team
   kit is shown, as complete and as physically possible as a personal one.
3. **Given** a player whose identity the system is unsure about, **When** the confidence is low, **Then** the synthetic
   avatar is shown, and once the operator assigns the right player from the laptop, the personal avatar appears.
4. **Given** a player who withdrew consent, **When** the next live match runs, **Then** that player appears with a
   synthetic avatar and the personal avatar is no longer published.

---

### User Story 4 - Whole pitch with six units (Priority: P3)

Six units (two behind the goals, two per half on opposite touchlines) cover the whole pitch with overlapping views so that
every part of the pitch is seen by at least two units and the near-side touchline is covered by the opposite units.

**Why this priority**: It extends coverage and robustness once the two-unit result is known. It adds no new concepts, only
scale: more units, more overlap, the same message flow.

**Independent Test**: Run a live match with six units and check that every area of the pitch is seen by at least two units
and the live scene covers all players on the pitch.

**Acceptance Scenarios**:

1. **Given** six units, **When** a player crosses from one unit's area into another's, **Then** the player keeps the same
   identity and the avatar does not jump or duplicate.
2. **Given** one unit fails, **When** the match continues, **Then** the live scene keeps running and shows which area is
   covered by fewer units.

---

### User Story 5 - Refined replay replaces the live model after the match (Priority: P3)

After the match, the full-quality recordings of all units go through the existing offline reconstruction (complete body
poses, real textures, shirt numbers). The result is attached to the same match. Viewers who watched live can open the
refined version of the same match, on the same time axis and in the same pitch coordinates.

**Why this priority**: The live model is deliberately coarse. This closes the loop so that the live match becomes the
best replay without a second recording effort.

**Independent Test**: Take a live-captured match, run the offline reconstruction, attach it, and verify that the viewer
can switch between live and refined version of the same moment.

**Acceptance Scenarios**:

1. **Given** a finished live match and its recordings, **When** the offline reconstruction is attached, **Then** the viewer
   offers the refined version for the same match and the same moment, and the live version stays available.
2. **Given** both versions, **When** they are compared, **Then** a difference report states the position and pose
   differences per scene.
3. **Given** the live scene and the scene reconstructed offline from the same recordings, **When** they are compared,
   **Then** the positions agree within the accuracy target of SC-005.

---

### Edge Cases

- The mobile uplink drops or becomes slow: the live scene falls back to a lower update rate before it stops, resumes
  automatically, and catches up; nothing is lost in the local recordings.
- A unit loses its link to the laptop: it keeps recording locally, keeps its results, and delivers them later, marked as
  late; the laptop does not wait for it.
- The laptop restarts or crashes: units keep recording; the fusion resumes and catches up from the units' buffered results.
- A mast sways or a camera is knocked: the system detects the calibration change, flags the affected unit and time range,
  and does not silently publish positions from a wrong calibration.
- Clocks drift apart during the match: the residual offset between units is estimated from the data and corrected or
  reported.
- A player is hidden from every unit (crowd on the pitch edge, overlapping players): the player stays in the scene,
  marked as inferred, and does not vanish or reappear elsewhere.
- Two units see the same player: the player appears once, not twice.
- The ball is not visible or is hidden in a group of players: its last plausible position is held and marked as
  inferred, or the ball is shown as not tracked, but is never shown at an impossible position.
- Warm-up, referees, substitutes, coaches and spectators near the pitch edge are in the images: only players on the pitch
  count as players in the live scene; others are not shown as players.
- A battery runs low, storage fills up or a unit overheats: the operator is warned in time and the unit prioritises the
  local recording.
- Strong sun, glare, rain or low evening light reduce detection quality: the live scene reports a lower confidence
  instead of inventing detail.
- Two players are close together and swap sides or cross: the personal avatars must not swap with them; where the
  identity becomes uncertain, the synthetic avatar is shown rather than a possibly wrong personal one.
- A substitute comes on, or a player changes shirt (for example a goalkeeper): the identity follows the player and the
  avatar wears the kit now worn.
- A player is enrolled in different clothing than the match kit: the avatar wears the team kit of the match, not the
  clothes from the enrolment.
- A player was enrolled long ago and has changed (growth, haircut): the operator can enrol the player again; the newest
  valid enrolment is used.
- Enrolment is hindered by light, rain or a queue of players: the enrolment of a player can be repeated or done later
  (even during the match), and the avatar replaces the synthetic one without interrupting the scene.
- Two players of different teams have the same shirt number: they are told apart by team.
- The shirt number cannot be read from a unit's distance (small, turned away, covered): the identification relies on the
  enrolled appearance and on following the player over time; the number is used when it becomes readable.
- A viewer's device is too weak for the full detail: the viewer lowers the avatar detail by itself and keeps the frame
  rate; the view never freezes to load a personal avatar.
- Many viewers join at once: the number of viewers does not slow down the venue side.

## Requirements *(mandatory)*

### Functional Requirements

**Capture units**

- **FR-001**: Each capture unit MUST run without mains power, a wired network or any other infrastructure at the pitch,
  for at least 2.5 hours (set-up, warm-up and a 90-minute match with margin).
- **FR-002**: No unit, mast, router, laptop or other equipment MAY stand on the pitch. Units MUST be mountable outside the
  touchlines and goal lines, on masts of up to 5 m height, and MUST be light enough for such a mast.
- **FR-003**: Each unit MUST record full-quality video locally for the whole match, independent of any link, with every
  frame stamped on the shared time base.
- **FR-004**: Each unit MUST detect persons and the ball and estimate 2D body keypoints for the persons on the pitch,
  on the unit itself, at no less than the analysis rate set in SC-006.
- **FR-005**: Each unit MUST send compact per-frame results (unit, time, boxes, keypoints, confidence, coarse shirt
  colour) and, over the local network only, cut-out images of persons (crops) at a bounded rate, so that the laptop can
  read shirt numbers and recognise players. A unit MUST NOT send its video stream during a live match. The average data
  rate per unit MUST stay at or below 4 Mbit/s on the local network, of which at most 1 Mbit/s for the results. This is a
  starting value, to be confirmed by the pilot.
- **FR-006**: Each unit MUST keep its results while the link to the fusion laptop is down, for at least 5 minutes, and
  deliver them in order afterwards, marked as late.
- **FR-007**: The requirements on a unit are defined by what it achieves (SC-006 and the evaluation of FR-021), not by
  a named board. The unit software MUST NOT depend on one specific edge board.

**Time and calibration**

- **FR-008**: All units and the laptop MUST share one time base. The system MUST estimate the residual offset between
  units from the data itself and correct or report it.
- **FR-009**: The position and orientation of each camera relative to the pitch MUST be determined from the video itself
  (reusing feature 007), in one common pitch coordinate system for all units, and MUST be checked before kick-off with a
  report that tells the operator whether the unit is ready.
- **FR-010**: The system MUST detect a changed calibration during the match (moved mast or camera) and flag the unit and
  time range. While a unit is flagged, its results MUST NOT be used for positions; the system re-estimates the camera
  position from the pitch lines and takes the unit back as soon as the calibration verdict is `ok` again.

**Fusion**

- **FR-011**: The fusion step MUST combine the results of all units into, per player on the pitch, a ground position and
  a complete 3D skeleton, and into a 3D ball position including height where the ball is seen by at least two units.
- **FR-012**: Every body in the live scene MUST be physically possible (limb lengths, joint limits, ground contact,
  speed within the limits of the offline pipeline), as in the offline pipeline (features 008 and 009). No placeholder
  bodies.
- **FR-013**: The same player MUST keep the same identity across units and over time; the team is decided from the shirt
  colour. Assigning an identity (team and shirt number as recorded at enrolment) to a player on the pitch is specified
  in FR-030. Names are not required.
- **FR-014**: Nothing MUST vanish: a player or the ball that is briefly unseen stays in the scene, marked as inferred,
  following the gap rules of the scene pipeline (feature 008).
- **FR-015**: Persons who are not players on the pitch (referees, substitutes, coaches, spectators) MUST NOT appear as
  players in the live scene.

**Publishing and viewing**

- **FR-016**: The laptop MUST publish the live scene to the server over a mobile uplink at an average of at most 1.5
  Mbit/s, in a form that the existing viewer can play incrementally (extending, not replacing, the match data format of
  feature 006), so that one viewer plays live and recorded matches.
- **FR-017**: When the uplink degrades, the live scene MUST lower its update rate before it stops, and MUST resume and
  catch up automatically. The laptop MUST also keep the complete live scene for upload later.
- **FR-018**: A viewer in the browser MUST be able to join a running match at any time, see the current state within 5 s,
  and freely choose any viewpoint (free camera, follow a player, follow the ball, preset views).
- **FR-019**: The viewer MUST show the live status: live, delayed, reconnecting; how many units contribute; and a
  confidence hint where coverage or light is poor. Coverage is poor where a part of the pitch is seen by fewer than two
  units for more than 2 s; light is poor when the detection confidence stays below one half for 10 s (starting values).
- **FR-035**: The viewer MUST run on common phones, tablets and laptops. On a weaker device it MUST lower the avatar
  detail by itself, so that the scene stays smooth, and MUST still show every player as a complete body.
- **FR-036**: In the first release a viewer sees the live match only as it is now; there is no rewinding during the
  match. The complete live scene of a match MUST nevertheless be stored from kick-off, so that it can be replayed
  after the match and so that rewinding the whole match during play (the target for a later release) needs no change
  to the capture or to the live scene format.
- **FR-020**: The live scene MUST show each player with the personal avatar when one exists, consent is on record
  (FR-028) and the identity is known with enough confidence, and otherwise with a synthetic avatar (the standard figure
  in the team kit, features 017 and 012). A player without a usable personal avatar (not enrolled, no consent, avatar not
  ready, identity uncertain) is always shown with the synthetic avatar, a complete and physically possible body like any
  other. No video of the players is published live. Access to a live match is specified in FR-033, FR-034 and FR-037.

**Operation and evaluation**

- **FR-021**: The system MUST provide an offline evaluation from recorded two-camera footage, with a reference of known
  pitch coordinates (pitch markings, marked positions), that reports detection rates, keypoint rate, 3D position error,
  and analysis rate for each candidate board, and states pass or fail against the success criteria.
- **FR-022**: From the laptop, the operator MUST be able to start and stop all units together, see per unit the battery,
  free storage, temperature, link quality, analysis rate and dropped frames, and get a ready check before kick-off. No
  monitor MUST be needed at a unit.
- **FR-023**: After the match, the recordings of all units MUST feed the existing offline reconstruction, and its result
  MUST be attachable to the same match on the same time axis and in the same pitch coordinates, with a difference report
  against the live scene. The live version MUST stay available.
- **FR-024**: During a live match, raw video MUST stay at the venue. It leaves the units and the laptop only when the
  operator explicitly uploads it for offline processing. The same holds for the images taken at the enrolment area.
  Person crops that reach the laptop are processed and discarded, not stored there.
- **FR-025**: The pipeline MUST use only information derived from the units' own video, no third-party position or match
  data, in line with feature 007.

**Players, enrolment and avatars**

- **FR-026**: An enrolment area next to the pitch, outside the playing area, MUST allow each player to be measured once
  before a match so that a personal avatar can be made. The area MUST work without mains power or wired network
  (FR-001 applies), MUST use its own capture equipment (not the cameras of the match units), and be set up by the same
  crew. Images from any camera that meets the quality set by the avatar build MUST be accepted.
- **FR-027**: Enrolment MUST record per player the image data needed for the avatar (body proportions, face, hair, skin
  tone) from the front and from the back, with the shirt number visible, plus the team and the consent state. The front
  and back views and the number are also what the live identification uses (FR-030). Enrolling one player MUST take no longer than SC-011 allows.
- **FR-028**: A personal avatar MUST only be made and published when the consent of the player (of a guardian for a
  minor) is on record. Withdrawing consent MUST remove the avatar from live scenes and from the data of later matches,
  and the player then appears with the synthetic avatar. Enrolment images, avatar data and identification data MUST be
  stored under the operator's control and MUST NOT be committed to version control. Raw enrolment images MUST be
  deleted as soon as the operator accepts the built avatar, and no later than 7 days after enrolment. The avatar
  and the identification data derived from the images are kept until consent is withdrawn or the player leaves the
  squad, and are then deleted.
- **FR-029**: The personal avatars of a match's squads MUST be made and published to viewers before kick-off, so that
  the live stream carries only poses and references to avatars, never avatar data. An avatar that becomes ready during
  the match MUST replace the synthetic one without interrupting the scene.
- **FR-030**: The system MUST assign each player on the pitch to an enrolled player automatically, from team, shirt
  number and the enrolled front and back appearance, with a confidence value, and then keep following the player. No
  assignment step by the operator is needed before kick-off. Below a set confidence it MUST show the synthetic avatar,
  never another player's personal avatar, and flag the player to the operator. The operator MUST be able to assign or
  correct a player from the laptop during the match; a correction applies to the live scene at once and to the refined
  version afterwards.
- **FR-031**: *(Merged into FR-020; the number is kept so references stay valid.)*
- **FR-032**: Enrolments MUST be reusable across matches. A player can be enrolled again, and the newest valid
  enrolment is used. Avatars of enrolled players of an opposing team follow the same rules if that team agrees.

**Access**

- **FR-033**: Each match MUST have its own link and MUST be protected by a password. A viewer MUST be able to open the
  match either by typing the password or by opening a link that already contains it, so that the operator can hand the
  link out quickly at the pitch (for example as a QR code).
- **FR-034**: A password contained in a link MUST NOT be kept in server logs and MUST NOT be passed on to other sites.
  The operator MUST be able to change the password or end access at any time; viewers already connected lose the live
  scene within 60 s of that. Repeated wrong passwords MUST be slowed down or blocked.
- **FR-037**: Every connection that leaves the venue network MUST be encrypted. Passwords, keys and session tokens
  MUST never travel unencrypted; a viewer or publisher connection that is not encrypted MUST be refused, except on the
  local machine for development.

### Key Entities

- **Capture unit**: One camera with its own analysis, local storage and battery, mounted outside the pitch. Has an
  identity, a calibration, a health state and a local recording.
- **Fusion node**: The laptop at the venue. Holds the shared time base, combines unit results into the scene, publishes
  it, and shows the operator the state of all units.
- **Unit result**: Compact message per analysed frame: unit, time, person boxes, 2D keypoints, ball candidates,
  confidence, coarse shirt colour; may be marked late.
- **Calibration**: Position and orientation of one unit's camera in pitch coordinates, with a quality report and a
  validity range in time.
- **Live scene**: The incremental 4D scene (players, skeletons, ball, status) published for viewers; extends the
  existing match data.
- **Refined scene**: The scene of the same match from the offline reconstruction, attached after the match.
- **Match access**: The match's own link and its password, controlled by the operator; the password can be carried in
  the link.
- **Evaluation report**: The result of the offline evaluation per candidate board and per unit.
- **Enrolment area**: The small area next to the pitch where each player is measured once.
- **Enrolment record**: What is kept for one player: the avatar, the identification data derived from the images, team,
  shirt number, consent, date. Reused across matches. The raw images are kept only until the avatar is accepted.
- **Personal avatar**: The avatar made from an enrolment record. Wears the team kit of the match.
- **Synthetic avatar**: The standard figure in the team kit, used where there is no usable personal avatar.
- **Consent**: The recorded agreement of a player (or guardian) to a personal avatar; can be withdrawn.
- **Identity assignment**: The link, with a confidence value, between a tracked player on the pitch and an enrolled
  player; can be confirmed or corrected by the operator.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Two people can set up two units, run the ready check and be ready to record in 30 minutes or less, at a
  pitch with no mains power and no wired network.
- **SC-002**: Over a 90-minute match, each unit's local recording is complete: the total of missing time is at most 1
  second.
- **SC-003**: In live mode, a viewer sees a real event within 3 s typically and within 5 s in 95% of cases, for the
  whole match.
- **SC-004**: The average data sent from the venue to the server stays at or below 1.5 Mbit/s over the match.
- **SC-005**: In the area seen by at least two units, at least 90% of the players on the pitch are present in the live
  scene in at least 90% of the time, and the median ground position error is at most 0.5 m (90th percentile at most
  1.0 m) against the reference points. These are pilot targets, to be confirmed by the evaluation.
- **SC-006**: Each unit sustains at least 10 analysis frames per second for the whole match without overheating or
  slowing down (target 25), at the image size that the evaluation shows to be needed for players and ball.
- **SC-007**: If a unit loses its link for up to 5 minutes, no local recording is lost and the live scene has caught
  up within 60 s after the link returns.
- **SC-008**: The operator sees a failed or degraded unit within 10 s.
- **SC-009**: For every candidate edge board there is a written evaluation result from recorded footage before the
  six-unit build starts.
- **SC-010**: For 100% of live matches, the refined version can be attached to the same match, and the difference
  report is produced, within one day of receiving the recordings.
- **SC-011**: Enrolling one player takes 3 minutes or less, and a squad of 20 can be enrolled in 45 minutes or less
  before a match. These are pilot targets.
- **SC-012**: Over a live match, an enrolled player with consent shows the correct personal avatar for at least 95% of
  the time on the pitch, and any personal avatar is shown on the wrong player for at most 1% of the time.
- **SC-013**: At kick-off, 100% of the personal avatars of the enrolled squad are available to viewers, and no avatar
  data is sent during the match.
- **SC-014**: No raw enrolment image is kept longer than 7 days after enrolment. Within 24 hours of a withdrawn consent
  or of a player leaving the squad, that player's avatar and identification data are gone from live and stored data.
- **SC-015**: On an average phone of the last four years, the live scene with all players on the pitch runs at 30
  frames per second or more, for the whole match, in the viewer's own measure. This is a pilot target.

## Assumptions

- Matches are played in daylight. Floodlit matches are out of scope for now (rolling-shutter cameras flicker under LED
  floodlights).
- The first units use the UVC 4K cameras that already exist (rolling shutter, 4K at 30 frames/s, MJPEG output, no
  hardware sync, no manual white balance). Sharper optics and other cameras are a later step, not part of this feature.
- Clock sync is by software over the local network, refined from the data (FR-008). Hardware time sync is a possible
  later addition.
- The venue has a mobile network signal good enough for the uplink in SC-004. The router sits outside the pitch at a
  touchline; its position and the range to the units are checked at the pitch before a match.
- Masts up to 5 m and their safety (guy lines, ballast, bystanders, club approval) are the operator's responsibility.
  Units must be light enough for this; the feature does not specify the masts.
- Candidate edge boards for the evaluation include an NVIDIA Jetson Orin Nano Super and RK3588-class boards (for
  example Radxa Rock or Banana Pi). The choice is made by the evaluation (SC-009), not in advance.
- Live viewers see personal avatars where they exist (made at enrolment) and synthetic ones otherwise. Players are often
  minors, so a personal avatar, which shows a real face, needs recorded consent (of a guardian for a minor), the live
  match is protected by the match password (FR-033), and enrolment data stays with the operator.
- Enrolment is the operator's own capture of its own players, not third-party data. Names are not required; a player
  is identified by team and shirt number, as in the existing player identity feature.
- Enrolment takes place in a small area next to the pitch with its own capture equipment, preferably the day before the
  match, because building an avatar takes time and a connection (the build uses an external image-AI service, as the
  offline pipeline already does, and the consent says so). An avatar that is not ready at kick-off is replaced later
  (FR-029). Opposing players are usually not enrolled and then appear with synthetic avatars.
- Because raw images are deleted, a better avatar-building method later needs a new enrolment of the player (about
  3 minutes, SC-011).
- Avatars are made by the existing avatar pipeline (features 011, 017, 019 and 021) from better input than the match
  video. Whether the planned player store across matches (feature 020) is a prerequisite is decided in planning.
- Only home matches are processed for now (as in the existing pipeline).
- The pilot has two units on opposite touchlines; the target layout has six units (two behind the goals, two per half on
  opposite touchlines).
- Out of scope for the first release: rewinding during the live match (the target is the whole match from kick-off).
- Out of scope: making avatars during the match, real-time full body models from the offline pipeline, live shirt-number
  reading as a requirement (it may be used where it works), live video for viewers, audio, floodlit matches, more than
  six units, and away pitches.
- Later-phase work: this feature is specified ahead of its prerequisites. Implementation follows the project's phase
  order (constitution: phasing discipline).
- Depends on the existing viewer and match data format (006), the calibration and own tracking (007), the scene
  pipeline (008), body pose (009) and ball (010).
