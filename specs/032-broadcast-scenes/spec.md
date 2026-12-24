# Feature Specification: Practice Scenes from Broadcast Footage

**Feature Branch**: `032-broadcast-scenes`

**Created**: 2026-12-19

**Status**: Draft

**Input**: User description: "Practice scenes from broadcast TV footage. The owner placed four highlight videos of professional matches (720p, 25 fps) under data/raw/videos/. Goal: see how realistic MatchSpace can get with much better footage than the Veo panorama. Build 3 scenes of about 10 s each from the wide main broadcast camera, each viewable in the existing 3D viewer with players, referee and ball moving as in the video. Faces must be realistic, as close to the real player as possible."

## Background

Until now every scene came from one camera: the fixed Veo panorama of the owner's club, where a player is about 61 pixels tall and a face is 12 to 15 pixels wide. On
2026-12-19 the owner added four TV highlight videos of professional matches (Spanish, Italian and international football) and said: "Now we have great footage, and I want to
see how realistic we can get." This feature answers that question for three short scenes.

The footage differs from the panorama in ways that matter:

- **The camera moves.** The main broadcast camera stands at one place on the stand, but pans, tilts and zooms all the time and shows only part of the pitch. Every frame
  therefore has its own view of the pitch, while the panorama had one view for the whole recording.
- **The footage is edited.** Wide main-camera shots alternate with close-ups, celebrations, the bench, slow-motion replays, video-review screens and advertising. A scene can
  only come from one uninterrupted main-camera shot; replays must not be mistaken for live play.
- **Graphics lie on the picture.** Score bug, broadcaster logo, possession figures drawn onto the pitch, a video-review frame, and LED boards with moving content.
- **Much more detail.** Players are larger in the wide shot, and close-ups show the same players' faces, hair and shirts at full size, often with the shirt number and the name on
  the back readable. This is what makes realistic faces possible here, in contrast to the panorama.

From the first look at the videos (2026-12-19), the candidate passages of the main camera are: Denmark–Norway 1:40–2:02 (attack ending in a goal) and 0:52–1:10 (attack into the
box), Genoa–Milan 6:04–6:32 (set piece, crowded penalty area), Real Madrid–Alavés 3:48–4:00 (counter-attack ending in a goal), Atlético–Betis 4:24–4:32 (attack, wide view). The
exact cut points are not yet verified: an automatic cut detector found only about half of the cuts.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Usable passages are found and the pitch is located in every frame (Priority: P1)

For each video the owner gets a list of its uninterrupted main-camera shots with start and end time, with close-ups, replays, graphics screens and advertising set apart. From
these, three scenes of about 10 seconds are chosen (the candidates above unless a better one turns up). For every frame of a chosen scene, MatchSpace knows where the camera
looks on the pitch. The owner can check this on a video of the scene with the pitch lines drawn over the picture: the drawn lines lie on the real lines while the camera pans and
zooms.

**Why this priority**: Every later step stands on it. Without knowing where each frame looks, no player or ball can be placed on the pitch, and a scene cut through an edit or a
replay produces nonsense motion.

**Independent Test**: Run it on one video; check the shot list against the video by eye, and watch the line overlay of each chosen scene. Delivers value alone: it shows whether
the broadcast camera can be followed at all.

**Acceptance Scenarios**:

1. **Given** a highlight video, **When** its shots are listed, **Then** every cut, including soft transitions into and out of replays, starts a new shot, and each shot is marked
   as main camera, close-up, replay or other.
2. **Given** a chosen scene, **When** the line overlay video is rendered, **Then** in every frame the drawn pitch lines lie on the visible lines of the pitch, also while the camera
   pans and zooms, and also in frames where only few lines are visible (for example near the centre circle).
3. **Given** a frame where too little of the pitch is visible to locate it on its own, **When** the scene is processed, **Then** the view is carried over from the neighbouring
   frames instead of jumping, and the frame is marked as inferred.
4. **Given** graphics drawn onto the pitch (possession figures, offside lines), **When** the pitch is located, **Then** these graphics are not mistaken for pitch lines.

---

### User Story 2 - The scene moves in the 3D viewer as in the video (Priority: P1)

The owner opens each of the three scenes in the existing viewer and sees the players of both teams, the referee and the ball moving as in the video: positions, running paths,
body poses and ball flight match what the broadcast shows. Each team wears its colours from the video. The owner can watch from the broadcast's own camera position (the scene
then lines up with the video) and from any other position.

**Why this priority**: This is the core of the feature: the first complete scene from footage other than the club panorama.

**Independent Test**: Open one scene in the viewer next to the video; the movement of players and ball agrees, and nobody vanishes.

**Acceptance Scenarios**:

1. **Given** a chosen scene, **When** it is opened in the viewer, **Then** every player who is visible in the video at that moment is on the pitch at the matching place, with a
   complete, physically possible body.
2. **Given** a player who leaves the picture because the camera pans away and comes back later, **When** the scene plays, **Then** the player does not vanish: their path between
   the two sightings is filled in and marked as inferred.
3. **Given** a player who is never visible in the scene, **When** the scene is built, **Then** that player does not appear; nothing is invented.
4. **Given** the ball in the air (a cross, a shot), **When** the scene plays, **Then** the ball flies along a believable curve with its height, and it is present in every frame
   from its first to its last sighting.
5. **Given** the view "broadcast camera", **When** the owner plays the scene, **Then** the 3D camera follows the broadcast camera's pan and zoom, so the rendered scene and the video
   can be compared frame by frame.
6. **Given** players in a crowd (set piece in the penalty area), **When** the scene plays, **Then** contact between them stays possible (holding, pushing) and bodies are not
   pushed apart unnaturally.

---

### User Story 3 - Faces, hair and kit look like the real players (Priority: P2)

The owner wants to see how close to reality MatchSpace can get. The players of the three scenes get faces, hair and kit that look like the real persons, as far as the video
shows them. The source is the broadcast itself: the close-ups in other shots of the same video show these players' faces at full size. Which close-up shows which scene player
is decided from what the video shows, mainly the shirt number and the name on the back, together with the team colours. From these close-ups, with the image-AI path the project
already uses, each player gets a face, hair and kit; the skin tone comes from the video. The owner judges the result by eye, side by side with the close-up.

**Why this priority**: It is the owner's explicit wish and the most visible gain, but it needs the scenes of User Story 2 to put the faces on.

**Independent Test**: For the players of one scene, show each face in the viewer next to the best close-up of that player from the video; the owner judges likeness.

**Acceptance Scenarios**:

1. **Given** a scene player whose shirt number is readable in the scene or who can be followed into a close-up, **When** the close-ups of the video are searched, **Then** the
   close-ups of the same player are found by number, back name and team, and a wrong match (for example same number, other team) is rejected.
2. **Given** a player with at least one usable close-up, **When** the face is built, **Then** the figure in the viewer shows a face and hair that the owner recognises as that
   player when compared side by side with the close-up.
3. **Given** a player without a usable close-up, **When** the scene is built, **Then** they get a standard face and hair from what the wide shot shows (colour, length), and the
   scene marks them as standard, not as recognised.
4. **Given** a paid image-AI run, **When** it is about to start, **Then** the plan and the expected cost are shown first, and the run only starts after the owner agrees.
5. **Given** the close-ups and the generated faces, **When** they are stored, **Then** they exist only on the owner's machine in the git-ignored work and data folders, never in a
   commit, a document or a pull request.

---

### User Story 4 - How good is it: measured against the video (Priority: P3)

For each scene the owner gets a short report of how well the 3D scene matches the video, measured anew for this camera: how well the pitch lines fit per frame, how many of the
visible players and how much of the ball's path are covered, how well the rendered figures line up with the players in the picture, and a side-by-side video (broadcast left, 3D
render from the same camera right). The report also says where the result is clearly better than with the panorama and where the broadcast footage brought nothing new.

**Why this priority**: It turns "looks better" into numbers that hold for this camera and tells the owner what more and better cameras would gain, but the scenes have value
without it.

**Independent Test**: Run the measurement on one scene and read the report and the side-by-side video.

**Acceptance Scenarios**:

1. **Given** a finished scene, **When** it is measured, **Then** the report gives line fit, player coverage, ball coverage and figure overlap per scene, each compared with the
   same measures of the existing panorama scenes where such a measure exists.
2. **Given** the side-by-side video, **When** the owner watches it, **Then** the render follows the video's camera so that each player can be compared with themselves.

### Edge Cases

- A cut, a soft transition or a slow-motion replay falls inside a candidate passage: the scene ends before it; replays never become part of a scene.
- The camera zooms in so far that only one or two lines are visible, or none (a close shot of a duel): the view is carried over from neighbouring frames and marked inferred; if
  this lasts too long, the passage is not used.
- Graphics cover part of the picture (score bug, logo, possession figures, offside line, video-review frame): they are neither detected as players or ball nor used as pitch lines.
- LED boards behind the touchline show moving pictures and lines: they are not part of the pitch.
- Fast pans blur the picture: players and ball are still followed; where they cannot be, gaps are filled.
- Players overlap in a crowd: each keeps their own identity through the overlap.
- Two players of different teams wear the same number: identity uses the team as well as the number.
- A back name is only partly readable: only what is readable counts; nothing is completed from outside knowledge.
- The goalkeeper and the referee wear colours different from their team: they are recognised as goalkeeper and referee, not as a third team.
- A player appears in a close-up but never in a chosen scene: the close-up is not used.
- Floodlight evening matches and daylight matches differ in light: each scene is lit as in its own video.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST split each highlight video into shots at every cut, including soft transitions, and classify each shot as main camera, close-up, replay or other.
- **FR-002**: The system MUST let a scene be defined only as a time range inside one uninterrupted main-camera shot.
- **FR-003**: For every frame of a scene, the system MUST determine where the camera looks on the pitch (camera position on the stand, pan, tilt, zoom) from the pitch lines
  visible in the picture.
- **FR-004**: The camera position on the stand MUST be the same for all frames of one shot; only pan, tilt and zoom change from frame to frame.
- **FR-005**: Frames in which the pitch cannot be located on their own MUST get a view carried over from their neighbours and MUST be marked as inferred.
- **FR-006**: Graphics drawn onto the picture and LED boards MUST NOT be used as pitch lines and MUST NOT be detected as players or ball.
- **FR-007**: The system MUST render a line-overlay video per scene so that the located view can be checked by eye.
- **FR-008**: The system MUST place every visible player, the goalkeepers and the referee on the pitch in every frame in which they are visible, with a body pose taken from the
  picture.
- **FR-009**: Players and ball MUST NOT vanish between their first and last sighting in a scene; gaps (out of picture, occluded, blurred) MUST be filled and marked as inferred.
- **FR-010**: Players never visible in a scene MUST NOT be added.
- **FR-011**: Every body pose shown MUST be complete and physically possible, also for falling or lying players.
- **FR-012**: The ball MUST be placed in three dimensions, including its height in flight.
- **FR-013**: Team membership, goalkeeper and referee roles, shirt numbers and back names MUST come only from what the video shows; unreadable values stay empty.
- **FR-014**: The viewer MUST offer, for these scenes, a view from the broadcast camera that follows its pan and zoom frame by frame.
- **FR-015**: The system MUST find, in the close-ups of the same video, the shots that show a given scene player, using shirt number, back name and team colours read from the
  video, and MUST reject matches where number and team disagree.
- **FR-016**: For each scene player with a usable close-up, the system MUST build a face, hair and kit that look like that player, using the close-up and the existing image-AI
  path; image-AI results are used unchanged apart from the skin tone taken from the video and a global colour adjustment.
- **FR-017**: Players without a usable close-up MUST get a standard face and hair, and the scene MUST record for each player whether the face is recognised or standard.
- **FR-018**: Before any paid image-AI run, the system MUST show the plan and the expected cost and MUST start the run only on the owner's agreement.
- **FR-019**: Broadcast frames, close-ups, crops, generated faces and anything showing the players MUST stay in the git-ignored local folders and MUST NOT be committed, quoted in
  documents or attached to pull requests.
- **FR-020**: For each scene the system MUST produce a report with line fit, player coverage, ball coverage and figure overlap, measured on this camera, plus a side-by-side video
  of broadcast and render.
- **FR-021**: The existing panorama scenes MUST keep working and look unchanged.
- **FR-022**: Visual additions for these scenes (for example floodlight look) MUST be switchable like the other effects.

### Key Entities

- **Highlight video**: one of the owner's broadcast videos; its frame rate, size and duration.
- **Shot**: an uninterrupted piece of a video between two cuts; start, end, kind (main camera, close-up, replay, other).
- **Scene**: a time range inside one main-camera shot, about 10 seconds, the unit the viewer shows.
- **Frame view**: for one frame, where the camera stands and how it is turned and zoomed; whether it was located from lines or carried over.
- **Scene player**: a person in a scene (player, goalkeeper, referee) with team, role, readable number and back name, path, poses, and which parts are inferred.
- **Close-up sighting**: a shot or frame range outside the scene that shows a scene player large enough for the face; how the identity was matched and how sure the match is.
- **Player look**: face, hair and kit of a scene player; whether recognised from close-ups or standard; where its images are stored locally.
- **Scene report**: the measures of one scene and the side-by-side video.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In the three scenes, the drawn pitch lines lie within 3 pixels of the visible lines (median per frame) in at least 95 % of frames, and no frame is off by more than
  10 pixels.
- **SC-002**: The shot lists of the four videos miss no cut that the owner finds when spot-checking any two minutes of a video.
- **SC-003**: Every player visible in a scene frame is present at that moment in the 3D scene in at least 95 % of the player-frames, and no player or ball disappears abruptly.
- **SC-004**: The ball is present in every frame from its first to its last sighting in each scene.
- **SC-005**: Seen from the broadcast camera, the rendered figures overlap the players in the video at least as well as in the best existing panorama scene (same overlap
  measure).
- **SC-006**: For at least half of the players with a usable close-up, the owner recognises the player from the 3D face when comparing it side by side with the close-up.
- **SC-007**: The owner judges at least one of the three scenes as clearly more realistic than the best existing panorama scene.
- **SC-008**: No broadcast frame, crop or face appears in any commit, document or pull request of this feature.

## Assumptions

- **Owner-accepted exception to Principle VI** of the project constitution ("for now only home matches are processed"): the owner brought this footage and approved this feature on
  2026-12-19 ("mach das"). The exception covers these four videos and this feature only; home matches remain the default otherwise.
- The constitution's description of MatchSpace as working from "a single club camera" is extended here to one broadcast camera; the other principles apply unchanged.
- Only the wide main camera is reconstructed. Close-ups serve only as a source for faces, hair and kit; reconstructing motion from close-ups, replays or several broadcast
  angles is out of scope.
- The four videos are 1280 × 720 at 25 frames per second. The pitch is assumed to follow the standard markings (penalty area 16.5 × 40.32 m, goal area 5.5 × 18.32 m, centre
  circle radius 9.15 m); its exact length and width are measured per stadium where the shot shows enough of it, otherwise the standard professional size of 105 × 68 m is used
  and marked as assumed.
- The players are adults and public figures, and the owner wants recognisable faces. The faces are for the owner's own evaluation on their machine; publishing is out of scope.
  Names of persons are not taken from any source except what is printed on the shirts in the video.
- Image-AI runs use the existing provider and path; the expected cost is in the order of a few US dollars for three scenes and is confirmed by the owner before the run.
- The judgement "realistic" and "recognisable" is the owner's, by eye; the measures in User Story 4 support it but do not replace it.
- Earlier quality evaluations and tuned settings were made on the panorama camera; they are measured anew here and are not assumed to carry over.
