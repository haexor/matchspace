# Feature Specification: Best Scenes in Front of the Camera

**Feature Branch**: `005-beste-szenen`

**Created**: 2026-11-24

**Status**: Partly implemented: scene finder, ball reference format and evaluation, ball physics, contacts and ball path (stages 1 to 3). Open: the marking tool for the ball (US2), marking inferred sections in the viewer (FR-014), textures over the whole match (US4), duels and poses at contact (US5), see [tasks.md](tasks.md).

**Input**: User description: "Best scenes in front of the Veo camera with maximum accuracy: get the maximum out of the
scenes that take place directly in front of the camera (players roughly 100–125 pixels, ball roughly 8 pixels in
resolution), instead of rendering the whole match mediocrely. Dribbling, shooting technique, fouls and duels
are to be measured as precisely as possible and transferred to the figures, frame by frame, offline. Textures of the
players from the frames in which they are closest to the camera. Measured against a self-made
reference, Veo at most as a second opinion."

**Goal and scope (user feedback)**: The whole match is not meant to be rendered perfectly; instead, the maximum that is
possible with this video is to be got out of individual short scenes. The scenes are a preview of how good the rendering
could become with several video streams. Computing time and manual work therefore go into a few scenes (about
three to five), not into breadth. The scene finder serves only to find these scenes.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Find the best scenes of a match (Priority: P1)

The coach names a whole match and gets a ranking of the scenes worth working on.
A scene is a time window of about 10 to 30 seconds. It is good if the player on the ball is close to the
camera (the figures are largest in the image there), the ball is visible in most frames, a
ball carrier, passes, shots or duels occur and several players are involved. For each scene the
list shows time, total score, the individual values it results from, and a still frame.

**Why this priority**: Without a selection, computing time and review work are spent on scenes in which the image
is not sufficient for the desired accuracy at all. The scenes close to the camera are the only place where
foot contact, shooting technique and duels can be read at all.

**Independent Test**: Generate the ranking for a whole match, look at the ten best-scored scenes and
check that each contains a ball carrier in the close zone and that the ball is mostly visible.
Conversely, look at a poorly scored scene as a spot check, in which this is not the case.

**Acceptance Scenarios**:

1. **Given** a whole match is available locally as video, **When** the scene finder runs, **Then** a
   ranking of at least 20 scenes is produced, each with time, score, individual values and still frame.
2. **Given** the ranking, **When** the coach chooses a scene, **Then** he can play it and release it for
   further processing (reference, evaluation).
3. **Given** two scenes with the same action, **When** one plays closer to the camera, **Then** it ranks
   higher in the ranking.
4. **Given** the scene finder scores a scene, **When** the ball was mostly not found in the window,
   **Then** this is shown as a separate individual value and noticeably pulls the score down.
5. **Given** several neighbouring time windows show the same action, **When** the ranking is produced,
   **Then** this action appears only once, with the best cut.

---

### User Story 2 - Create the reference for ball contacts yourself (Priority: P2)

The coach opens a released scene in the local review tool (feature 003) and marks, frame by frame,
the most important things about the ball: ball contacts (time, which player, which foot or body part), passes,
shots, loss of the ball and winning of the ball. The tool allows stepping forwards and backwards by single frames and
shows the ball path and the suggested touches. He corrects only what is wrong. The markings
contain no names and no images.

**Why this priority**: "Maximum accuracy" is only a word as long as it cannot be measured against something of one's own.
Veo knows no ball contacts and is not a second opinion at this point either.

**Independent Test**: Mark a scene completely, close the tool and open it again; all
markings are preserved, the file contains no images and no names.

**Acceptance Scenarios**:

1. **Given** a released scene, **When** the coach opens the review tool, **Then** he can go through the
   scene frame by frame and set a ball contact at the exact frame.
2. **Given** the tool suggests touches from the ball path, **When** the coach
   confirms, moves or deletes a suggestion, **Then** the decision is saved.
3. **Given** the coach marks a contact, **When** he chooses the player, **Then** a click on
   the box in the image is enough, and the foot (left, right, head, body) is added as a choice.
4. **Given** the ball cannot be seen in the image, **When** the coach sets a contact, **Then** he can specify
   "Ball nicht erkennbar" (ball not recognisable), and the contact counts only for what is recognisable.
5. **Given** the scene was evaluated again, **When** the coach opens the tool, **Then** his
   markings remain valid.

---

### User Story 3 - Show the ball and ball carrying precisely (Priority: P3)

The ball moves like a real ball: it rolls and slows down on the grass, flies as a parabola with height,
bounces. Ball contacts, passes and shots are detected as events from the ball path and the foot movements.
The foot hits the ball exactly when and where the contact was, with a movement that fits the event
(pass, shot, control). In dribbling, the ball runs ahead of the player and is touched only every few
steps, instead of sticking to the foot all the time. Where the ball could not be seen, the course is inferred
and marked as inferred.

**Why this priority**: According to the user, the ball and the player's handling of it is the most important thing in the
whole rendering. Today the ball is only pulled to the nearest foot.

**Independent Test**: For at least three marked scenes, compare the detected contacts with the reference:
time error, missed and invented contacts, correct player. Also check the flight height for a lofted ball.

**Acceptance Scenarios**:

1. **Given** a pass, **When** the scene is rendered, **Then** the ball leaves the foot at the moment of
   contact, rolls or flies afterwards according to the laws of physics and ends at the receiver or on the ground.
2. **Given** a high ball, **When** the scene is rendered, **Then** it has a flight height that matches the
   visible path and lands where it lands in the image.
3. **Given** dribbling over several steps, **When** the scene is rendered, **Then** the ball has
   visible distance from the foot between the touches and is hit by the foot during the touches.
4. **Given** the ball was not found over several frames, **When** the scene is rendered, **Then**
   the viewer visibly shows this section as inferred.
5. **Given** a marked scene, **When** the measurement runs, **Then** the report states the time error of
   the contacts (mean and spread), share of contacts found, share of contacts invented and share with
   the correct player and foot.

---

### User Story 4 - Appearance of the players from the best frames (Priority: P4)

Each player gets a texture that is built over the whole match from the frames in which he was closest to the
camera. Re-identification across scenes runs via shirt number and the learned
appearance from features 002 and 003. The shirt number and the shirt print are, where legible, contained in the
texture. The figures consequently look much less alike.

**Why this priority**: Today the texture per scene comes from frames with a player height of 50 to 120 pixels. Over the course of a match, a
player runs past the camera closely at least once.

**Independent Test**: For two players, compare the texture from the whole match with the one from a single scene
(resolution, sharpness, shirt number legible) and look at a scene with both textures.

**Acceptance Scenarios**:

1. **Given** a whole match with detected identity per player, **When** the textures are built,
   **Then** one texture per player is produced that comes from his closest frames.
2. **Given** a player never comes close to the camera, **When** the textures are built, **Then** he gets
   a texture from his best available frames, and the report states this.
3. **Given** a player's shirt number is legible, **When** the texture is made, **Then** the
   number is at the right place on the back.
4. **Given** a scene is rendered, **When** the player has a texture from the whole match, **Then**
   the viewer uses it instead of the texture from the scene.

---

### User Story 5 - Shot, dribbling and duel as real movement (Priority: P5)

For the best scenes, shooting technique, passing swing, dribbling, body feints and duels are read frame by
frame from the close-ups and transferred to the figures. Fouls and duels are detected from the paths
as events (two players very close, ball nearby, change of pace, a player goes to the ground).
The leg movement at the contact comes from the images, not from a fixed template. Where the image is not sufficient,
the movement is marked as inferred. Motion templates from third-party sources may only be used
if their licence has been checked.

**Why this priority**: This is the most demanding part and builds on the ball and the reference. It turns
"figures run around" into a recognisable game action.

**Independent Test**: Look at a scene with a shot and one with a duel and compare with the video:
swing direction, standing leg, point of contact on the ball, contact time.

**Acceptance Scenarios**:

1. **Given** a shot in a close scene, **When** the scene is rendered, **Then** swinging leg,
   standing leg and point of contact on the ball match the joint points in the video, not
   a fixed template.
2. **Given** a duel, **When** the scene is rendered, **Then** both players at the points
   of contact are in possible poses, and no body penetrates the other.
3. **Given** a foul, **When** the event has been detected, **Then** it appears in the event list of the
   scene with time and players involved.
4. **Given** a motion template from a third-party source, **When** it is to be used, **Then** its
   licence is checked and recorded in the documentation, otherwise it is not used.

---

### Edge Cases

- The ball cannot be seen for a long time (occluded, far away): What the ball did is not invented; instead a
  short, possible course is drawn and marked as inferred; beyond a minimum duration nothing is added.
- Several balls in the image (spare balls, cones): Only the match ball counts, as in feature 001.
- The player on the ball is in a crowd: The contact assignment may be unclear; such contacts are marked as
  uncertain and count in the measurement only where the reference is certain.
- The ball leaves the image (high flight over the edge of the frame): The flight ends at the edge of the frame and is not
  guessed.
- The players appear very small in the video at the edge of an image half: Scenes there get poor scores.
- Shirt number legible nowhere: The texture stays without a number, the number is not invented.
- The whole match video is very large: Fetching and evaluating runs in sections and can be interrupted and
  resumed.
- A scene is evaluated again after reference markings exist: Markings remain valid as far as
  the assignment can be re-found.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST score a whole match in time windows and deliver a ranking of the best scenes,
  with score, individual values and still frame per scene.
- **FR-002**: The scoring MUST include at least: resolution of the ball carrier in the image (proximity to the camera),
  share of frames with the ball found, duration, number of ball contacts and duels, number of players
  involved.
- **FR-003**: Neighbouring windows with the same action MUST be merged into one scene in the
  ranking.
- **FR-004**: From a match video, only what is needed MUST be fetched (sections of the chosen
  scenes and, if needed for textures, further sections), read-only from the provider, interruptible and
  resumable, and the fetched raw video MUST stay local. Player crops and the views generated from them may
  leave the machine (image AI of [feature 011](../011-player-appearance/spec.md), FR-015).
- **FR-005**: The scene finder MUST work without Veo position data; Veo data may at most be added as a second
  opinion.
- **FR-006**: The review tool MUST make ball contacts, passes, shots, loss and gain of the ball markable per frame,
  with player (box in the image) and body part (left, right, head, body).
- **FR-007**: The review tool MUST allow stepping forwards and backwards by single frames and
  suggest touches from the ball path.
- **FR-008**: Markings MUST be saved without names and without images and remain valid when a
  scene is evaluated again, as far as they can be re-found.
- **FR-009**: The ball MUST move according to ball physics: rolling with friction, flight as a parabola with height,
  bouncing with loss.
- **FR-010**: The flight height MUST be determined from the visible ball path and must not be invented;
  where it cannot be determined, it MUST be treated as unknown and shown as such.
- **FR-011**: Ball contacts, passes and shots MUST be detected as events from ball path and foot movement and
  reported with time, player and body part.
- **FR-012**: At a contact, the foot MUST hit the ball at the contact time at the contact point; for pass, shot and
  control the movement MUST fit the event.
- **FR-013**: In dribbling, the ball MUST have distance from the foot between the touches.
- **FR-014**: Sections without a found ball MUST be recognisable as inferred in the viewer.
- **FR-015**: The accuracy of the ball events MUST be measured against the own reference (time error,
  found and invented contacts, correct player and body part).
- **FR-016**: The system MUST build one texture per player over the whole match from the frames with the best
  resolution and place the shirt number at the right place where it is legible.
- **FR-017**: The re-identification of the players across scenes MUST run via shirt number and learned appearance,
  not via Veo.
- **FR-018**: Duels and fouls MUST be detected as events from the paths and kept in an event list per
  scene.
- **FR-019**: The leg pose in shot, pass, dribbling and duel MUST be read from the images in the best scenes;
  bodies must not penetrate each other, every pose MUST be possible.
- **FR-020**: Third-party motion templates MUST only be used if their licence has been checked and documented.
- **FR-021**: Images and movement data of minors MUST NOT reach the repository. *Reworded on 2026-11-28: the
  earlier text also excluded external services ("exclusively local"). The owner confirmed that no such
  requirement exists; the image AI of [feature 011](../011-player-appearance/spec.md) sends crops to an
  external service by design.*
- **FR-022**: What is inferred and not measured MUST be recognisable in data, report and viewer.

### Key Entities *(include if feature involves data)*

- **Scene (candidate)**: Time window of a match with score and individual values (proximity, ball visibility, duration,
  contacts, duels, participants) and still frame.
- **Ball event**: Contact, pass, shot, loss or gain of the ball with time (frame), player (track), body part
  and confidence; either detected or from the reference.
- **Ball path**: Position and height of the ball over time, marked per section as measured or inferred.
- **Player texture**: Texture per player over the whole match with origin (from which frames, how close) and
  number.
- **Match event**: Duel or foul with time, players involved and type.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For a whole match the ranking of the best scenes is produced without manual intermediate steps;
  in the best ten scenes, at least 9 contain a ball carrier in the close zone and the ball is found in
  at least 80 % of the frames.
- **SC-002**: The coach marks the ball events of a 25-second scene in at most 15 minutes.
- **SC-003**: For at least three marked scenes, the detected contact time deviates from the reference by at most
  3 frames (0.1 s) on average; at least 80 % of the reference contacts are found, at most 15 %
  of the detected contacts are invented. If these limits are not reached, the report states the value
  reached and what is missing.
- **SC-004**: For lofted balls in the close scenes, the rendered flight height is at most 1.0 m off, at its maximum,
  from the height that results from the image (measurement on marked examples).
- **SC-005**: No rendered section without a found ball is labelled as measured; all
  inferred sections are recognisable in the viewer.
- **SC-006**: For at least 80 % of the players of a match who were visible in the image, a texture is produced
  from frames with at least 90 pixels of player height, where such a frame occurs.
- **SC-007**: In a visual check of five close scenes, the coach rates at least four as "looks like
  the video" for ball carrying and shooting technique.
- **SC-008**: Without exception, no video, image, marking with reference to images or movement data reaches the
  repository; the fetched raw video stays local. Player crops and generated views may go to the image service
  (FR-021, feature 011).

## Assumptions

- The first match is the match of 2026-11-01 (home match, panorama 2048×2048, two image halves of 2048×1024);
  further home matches follow with the same tools.
- The match video is fetched through the existing, read-only access to the Veo recordings (see
  project notes); no credentials are stored or output.
- The proximity to the camera is derived from the calibrated camera model. The best zone is, by today's
  calculation, about 10 to 25 m from the camera, in the middle of the pitch.
- The scene finder may use rough Veo data (ball position, passes, shots) as a second opinion for the preselection of the windows,
  so that not the whole video has to be fetched and evaluated; the final scoring
  and everything else runs with own measurements on the fetched video section.
- A few scenes (about three to five) are brought to top quality; quality comes before number.
  Textures are made only for the players of these scenes.
- With one camera and a ball size of about 8 pixels, not all details are measurable; the system says what is measured
  and what is inferred, and does not necessarily reach the target values from success criterion SC-003.
- Further camera perspectives follow later; the events, markings and measurements are cut so that
  they remain valid with more perspectives.
- The restriction to home matches continues to apply.
- Live operation is not a goal; everything runs afterwards and may take hours to compute.
- If no third-party source with a suitable licence is found for movements, the movements stay as they are from
  the close-ups and the existing template.
