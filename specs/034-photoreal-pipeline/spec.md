# Feature Specification — Photoreal figures from a panorama scene

**Feature Branch** `034-photoreal-pipeline`

**Created** 2026-12-26

**Status** implemented and verified, SC-002 for 56 of 57 figures (research.md, Comparison with the prototype)

**Input** Bring the local prototype that turned three scenes of the club panorama into photoreal figures into the
repository: readable, tested, in small parts, without footage, pictures or finished figures.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See every player as if a camera followed them (Priority P1)

The operator names a finished scene. Every player on the pitch gets an undistorted view of their own that follows
them, and body readings in these views that belong to them and not to somebody passing in front.

**Why this priority** Everything after it reads these views.

**Independent Test** Run the step on a scene and compare the readings with the stored paths.

**Acceptance Scenarios**

1. Given a scene and its calibrated camera, when the step runs, each player on the pitch has a view with one picture per
   video frame, and readings at the 25 frames per second of the scene.
2. Given two players who cross, a reading counts only for the player whose path it fits best.
3. Given one person who was tracked as two, the scene copy leads them as one and the source scene stays unchanged.

### User Story 2 - Know who is who (Priority P2)

Players who appeared in an earlier scene of the same match take their pictures from there. For new players the best
crops are laid out for the image AI.

**Why this priority** Pictures cost money and a wrong face is worse than a new picture.

**Independent Test** Compare the proposed pairs of scenes with pairs a person confirmed.

**Acceptance Scenarios**

1. A pair is taken over only when every other assignment is clearly worse. An unsure pair is listed, not used.
2. A shirt number that nobody could read stays empty.
3. The step never orders pictures. It prints the command.

### User Story 3 - Movement of a real body (Priority P3)

Each player moves as in the video, with feet that hold on the grass. Stretches the camera did not see use movement
that was really seen in the scene. Nobody stands inside somebody else.

**Why this priority** Gliding and stiff figures were the first thing the owner noticed.

**Independent Test** One line per player with fixed limits for glide, hover, image error and speed.

**Acceptance Scenarios**

1. The figure follows the measured path and the image within the limits of the check.
2. A player who is out of sight stays in the scene and keeps moving.
3. High, rolling and resting balls the search lost are explained by the raw finds. Where they are not, the ball keeps
   the path of the scene.

### User Story 4 - A figure from two pictures (Priority P4)

The front and back picture of a player become a figure that can be posed.

**Why this priority** It needs the results of stories 2 and 3.

**Independent Test** Turn the figure once around and look at eight angles beside the two pictures.

**Acceptance Scenarios**

1. The figure repeats the two pictures and shows no fringes or holes from the sides.
2. A replaced picture leads to a new figure, never to a mixture of both.

### User Story 5 - Watch the scene (Priority P5)

The operator opens the finished scene in the web viewer and moves freely over the pitch.

**Why this priority** It shows the result of all other stories.

**Independent Test** Open a finished scene and compare it with the video from the camera of the recording.

**Acceptance Scenarios**

1. All players, the ball, the ground and the surroundings appear, and the scene can be played, paused and searched.
2. A scene in which a player has no figure is reported as incomplete. It is not shown as if it were finished.

### Edge Cases

A player who is hardly seen gets movement along the path instead of a reading. A step that fails for one player is noted
and the others go on. A step whose result exists is skipped. A missing licence-bound model stops the step with the
name of the missing part.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** One command builds a scene from a scene file. It can be stopped and continued, and limited to steps or players.
- **FR-002** The source scene is never changed.
- **FR-003** All information comes from the video. Unread numbers stay empty.
- **FR-004** No footage, crop, player picture, finished figure, name or local path enters the repository. Tests use
  synthetic data.
- **FR-005** Code and weights of other projects are not copied. Their source, version and licence are documented, with the
  consequence for commercial use.
- **FR-006** The rewritten steps give the results of the prototype on the three local scenes, or the difference is explained.
- **FR-007** Steps that cost money are never started by the pipeline.

### Key Entities

A scene file names the finished scene, camera, video and pictures. A player view is the camera that follows one
player. A reading is one body found in a view. A motion is the solved movement of one player. A figure is the posable
appearance of one player.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** The three local scenes build without a failed step.
- **SC-002** Every player of the three scenes passes the check with the limits of the prototype.
- **SC-003** At least 94 % of the ball finds are explained in each of the three scenes.
- **SC-004** Among the pairs a person confirmed, no wrong pair is taken over.
- **SC-005** Every part arrives as a pull request that can be reviewed on its own.

## Assumptions

Only fixed panorama cameras are covered. The broadcast path of the prototype was practice and stays local. Several
cameras for one match, whole matches and spectators are separate features.
