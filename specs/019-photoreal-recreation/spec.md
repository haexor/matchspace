# Feature Specification: Photorealistic, Measurable Reconstruction of the Videos

**Feature Branch**: `019-photoreal-recreation`
**Created**: 2026-12-01
**Status**: Draft
**Input**: Owner request of 2026-12-01: "The movements in the game are still completely unusable ... but that is not
important for now. Priority number one is that we can reconstruct the videos accurately and as photorealistically as
possible." Asked which area bothers most, the owner answered: "actually all points" (fidelity to the video, appearance
of the figures, light and material, faces).

**Scope**: The demo scene `veo-szene-nah-ki` (close scene, about 1480 s into the match) is the yardstick and gets the
maximum quality. Other scenes receive the same pipeline but are not tuned. Motion quality (stiff running, straight-leg
jumps) is explicitly out of scope; it follows later.

## Background

Today a scene is rebuilt from the video: positions and poses of the players, the ball, a figure per player (template
figure of feature 017 with a face from the image-AI front view, hair style, kit sheet from the image AI), a pitch and a
stadium. Whether this looks "like the video" is judged by eye. There is no number for it, so nobody can say whether a
change brought the scene closer to the video or further away, and regressions are only found by accident. Known visible
differences: shirts are blotchy and the collar is wrong (kit-sheet mapping), skin and fabric look flat, the light does not
match the video, faces are patchy, and every player has the same build apart from the preset.

The video is the only truth. Faces are only 12 to 15 pixels wide in the close scene, so anything finer than that is
invented by the image AI and must be visible as such. All footage and derived images show minors and stay local.

## Clarifications

### Session 2026-12-01

- Q: Which of the four areas first? → A: All four are wanted; the order inside the feature follows what can be
  measured: first the measurement (so that every other change can be judged), then appearance, then light and material,
  then faces.
- Q: Is motion part of this feature? → A: No. Motion quality is the next topic after this one; here the poses stay as
  they are.
- Q: What face does a player get whose face the video does not show well enough (owner decision 3)? → A: One of a few
  standard faces, marked default. A player gets an individual face only when the video holds enough image information about
  their face; individual faces are to be stored and reused in other matches. Reuse across matches is its own feature (020):
  the same player is proposed from team and read shirt number and confirmed by the owner.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A number for "how close to the video" (Priority: P1)

For a scene the owner runs one command and receives a fidelity report: at a set of chosen moments (and optionally every
n-th frame) the rendered scene is compared with the video frame from the same camera. The report shows per moment and per
player how well position, body outline and colours match, the same for the ball, and one summary score per scene. The
report is stored with the scene, so that the next run can say what got better and what got worse.

**Why this priority**: Without a measurement every later change of this feature is a matter of taste. It also makes
regressions visible. It works with today's figures, so it can ship first and gives the baseline.

**Independent Test**: Run the report for `veo-szene-nah-ki` twice without any change: the numbers are identical. Break
something on purpose (shift all players by 1 m): the position score drops and the report names the affected moments.

**Acceptance Scenarios**:

1. **Given** a finished scene and its video, **When** the report runs, **Then** it lists for every checked moment and
   every visible player the position error, the outline overlap and the colour difference, the same for the ball, and a
   summary per scene.
2. **Given** a stored earlier report, **When** a new report runs, **Then** it shows the change per measure, marks every
   measure that got worse by more than a set tolerance, and names the moment with the largest drop.
3. **Given** a player who is hidden or cut off in the video at a moment, **When** the report runs, **Then** that player is
   marked "not measurable" for that moment and does not enter the averages.
4. **Given** the report, **When** the owner opens it, **Then** he can see for any moment the video crop and the render side
   by side (and as a difference image) for the worst players.

---

### User Story 2 - Each figure looks like its player (Priority: P1)

Every figure carries what the video and the image-AI views tell about that player: body build (height, slimness, shoulder
width), hair (length, colour), skin tone, the kit with colours, number, lettering, sleeve length, socks and boots. Where the
video does not show something, a plain default is used and marked as such. The shirts, shorts and socks of the kit sheet look
clean: no blotches, specks or seam lines, and the collar is a clean rib that follows the neck opening in front and behind.

**Why this priority**: After the measurement this is the largest visible gap: figures that do not look like the players are
the first thing the owner sees. The known kit defects (blotchy shirts, wrong collar) belong here.

**Independent Test**: On the squad page the owner compares each figure with the player's video crop; the report of User
Story 1 shows the colour difference per player drop against the baseline. Close-ups of every shirt show a clean collar and a
uniform fabric.

**Acceptance Scenarios**:

1. **Given** the kit sheet of a team, **When** the shirt is shown from the front, behind and the side in T-pose and in motion,
   **Then** the shirt has no blotches, specks or seam lines, and the collar band follows the neck opening without steps.
2. **Given** two players of clearly different build in the video, **When** the figures are built, **Then** their body shapes
   differ accordingly, within the limits of what one camera allows, and the difference is shown on the squad page.
3. **Given** a player whose hair, skin tone or boots cannot be read from the material, **When** the figure is built,
   **Then** a default is used and the squad page marks that attribute as "default".
4. **Given** a player with a visible shirt number, **When** the figure is shown, **Then** the number and lettering match the
   video in colour, size and position on the shirt.

---

### User Story 3 - Light and material like the video (Priority: P2)

A still frame of the rendered scene is close to the video frame in light and material: direction and softness of the shadows,
brightness and colour grading of the whole image, pitch colour and mowing pattern, skin with believable shading, fabric with
folds and sheen, boots and socks with the right finish. The light is estimated from the video, not set by hand.

**Why this priority**: It decides whether a still frame is taken for the video. It builds on a correct measurement
(User Story 1) and on figures that look right (User Story 2).

**Independent Test**: For the chosen moments, the colour difference between render and video drops against the baseline; the
owner sets the render next to the video frame and finds the light direction, shadow length and overall tone matching.

**Acceptance Scenarios**:

1. **Given** a scene, **When** it is rendered, **Then** shadows fall in the direction and with the length that the video shows
   at that time of day.
2. **Given** the video's colour grading, **When** the scene is rendered, **Then** its mean colour and contrast over the pitch
   area are within a set tolerance of the video frame.
3. **Given** a close-up of skin or fabric, **When** the owner looks at it, **Then** shading follows the form (folds, creases at
   joints, sheen on synthetic fabric) without plastic or noisy surfaces.
4. **Given** a slower machine, **When** the scene is shown, **Then** the viewer keeps an interactive frame rate, or offers a
   lower quality level.

---

### User Story 4 - Faces as close as the video allows (Priority: P2)

Each face is as close to the video as the 12 to 15 pixels allow: shape, skin tone, eye and hair line positions come from the
video; finer detail (eye colour, skin texture, expression) comes from the image-AI views and is marked as invented. The owner
can switch between "video only" and "with image-AI detail" and see which parts are which.

**Why this priority**: Faces are what a viewer looks at first, but the video holds the least information about them. Honesty
about invention matters more here than anywhere else.

**Independent Test**: On the squad page, switch the face layers; the "video only" face matches the video crop in shape and
tone; every attribute that does not come from the video is listed as invented.

**Acceptance Scenarios**:

1. **Given** a player whose face is visible in the video, **When** the figure is built, **Then** the face carries the skin
   tone, face shape and hair line measured in the video.
2. **Given** a face detail that exists only in the image-AI view, **When** the face is shown, **Then** the page lists it as
   "image-AI invention" and the owner can hide it.
3. **Given** a player whose face is not readable in the video, **When** the figure is built, **Then** one of the standard
   faces is shown in the measured skin tone and marked as default, not an invented individual face.
4. **Given** a player with an image-AI face, **When** the video holds too little image information about that face, **Then**
   the figure shows a standard face instead, and the squad page says why.

---

### User Story 5 - See what is measured and what is invented (Priority: P3)

On the squad page and in the fidelity report, every visible attribute of every figure (build, hair, skin, kit, number, face
parts, light) is tagged with its origin: measured in the video, taken from an image-AI view, or default. A summary per scene
shows the shares.

**Why this priority**: It keeps the result honest and tells the owner where more footage or another camera would help most.

**Independent Test**: Open the squad page; every attribute of a chosen figure shows one of the three origins; the scene
summary counts match the sum over all figures.

**Acceptance Scenarios**:

1. **Given** the squad page, **When** the owner selects a figure, **Then** each attribute shows its origin.
2. **Given** a scene, **When** the summary opens, **Then** it shows the share of measured, image-AI and default attributes over
   all figures.

---

### Edge Cases

- A player is partly or fully hidden in the video, or at the edge of the frame: not measurable for that moment, not counted.
- The camera has changed zoom or position inside the scene: the report uses the camera of each frame; a moment without a
  trustworthy camera is skipped and listed.
- The video compression gives blocks and colour noise: colour differences are measured on smoothed images, with the tolerance
  set from two independent frames of the same moment.
- A player's identity is uncertain: the figure keeps the uncertain marker and the report lists the player as such.
- Opponents or officials with too little image material: defaults, marked.
- Footage and derived images show minors: nothing leaves the local machine; the reports and crops go to the git-ignored scene
  data, never to the repository or a pull request.
- The measured numbers get worse while the picture looks better (or the other way round): the owner decides; the report never
  blocks a change on its own.

## Requirements *(mandatory)*

### Functional Requirements

**Fidelity measurement**

- **FR-001**: For a scene, the system MUST produce a fidelity report that compares the rendered scene with the video at chosen
  moments from the same camera, per visible player and for the ball.
- **FR-002**: The report MUST contain, per player and moment: position error (in metres on the pitch), body-outline overlap
  (share of overlapping area), and colour difference (of shirt, shorts, socks, skin and hair regions); for the ball: position
  error. It MUST contain one summary score per scene and per measure.
- **FR-003**: Players and moments that cannot be measured (hidden, cut off, camera unknown) MUST be listed as "not measurable"
  and MUST NOT enter averages.
- **FR-004**: The report MUST be repeatable: the same inputs give identical numbers.
- **FR-005**: The report MUST be stored with the scene and a new run MUST show the change against the previous stored one per
  measure, mark worsenings beyond a tolerance and name the moment with the largest drop.
- **FR-006**: The owner MUST be able to open, for any measured moment, video crop, render and difference image side by side for a
  player.
- **FR-007**: The measure tolerances MUST be derived from the noise of the measurement itself (two independent frames of the
  same moment) and stated in the report.

**Appearance of the figures**

- **FR-008**: Each figure MUST take its body build from what the video allows (height, slimness, shoulder width of that player),
  within the limits of the template, and show the build on the squad page.
- **FR-009**: Hair length, hair colour, skin tone, shirt number and lettering, sleeve length, socks and boots MUST come from the
  video and the image-AI views only; no purchased models and no match metadata. What cannot be read stays default and is marked.
- **FR-010**: The kit sheet mapped onto shirts, shorts and socks MUST produce no blotches, specks, seam lines or tonal steps;
  the collar MUST be a clean rib band following the neck opening in front and behind, for short and long sleeves.
- **FR-011**: The existing hard rules of the figure MUST stay: every pose physically possible, no body part passing through
  a garment (penetration check of feature 017), nothing disappears.

**Light and material**

- **FR-012**: Light direction and softness, overall brightness and colour grading MUST be estimated from the video of the scene
  and applied to the render; hand-set values are allowed only as a marked fallback.
- **FR-013**: Skin and fabric MUST show form-following shading (folds, creases, sheen); pitch colour and mowing pattern MUST
  follow the video.
- **FR-014**: The viewer MUST keep an interactive frame rate on the owner's laptop at a default quality level and MUST offer a
  lower level for slower machines.

**Faces**

- **FR-015**: A face MUST carry what the video shows (skin tone, face shape, hair line) and MAY add image-AI detail; every part
  that is not measured in the video MUST be marked as invented and be switchable off.
- **FR-016**: A player with an unreadable face MUST get one of a small set of standard faces (at least six, generic, built
  from the template's own CC0 assets, none modelled on a real person), chosen by the measured head shape and tinted with the
  measured skin tone, marked as default. Facial features are never chosen by skin tone.
- **FR-016a**: An individual face (today the image-AI face) MUST be used only when the video holds enough image information
  about the player's face (at least six frontal frames with a head at least 12 px wide, `face_video.py`); otherwise the
  standard face of FR-016 is shown. Storing individual faces for reuse in other matches is feature 020.

**Honesty and privacy**

- **FR-017**: Every visible attribute of a figure MUST carry its origin (measured, image-AI, default), shown on the squad page,
  with a per-scene summary.
- **FR-018**: All footage, crops, face images and reports MUST stay in the local, git-ignored scene data; nothing of it goes
  into the repository, a pull request or an external service other than the already used image AI, and image-AI inputs follow
  the existing rules of the project.

**General**

- **FR-019**: Everything MUST be built for the demo scene to the maximum quality first; other scenes use the same pipeline
  without tuning.
- **FR-020**: Every behaviour change MUST have tests; tools and code are English, user-visible texts go through the language
  catalogue (German and English).

### Key Entities

- **Fidelity report**: per scene and run: moments, per player and moment the measures of FR-002, summary scores, tolerances,
  not-measurable list, reference to the previous run. Stored with the scene.
- **Moment**: a time in the scene at which render and video frame are compared, with the camera of that frame.
- **Attribute origin**: for every visible attribute of a figure (build, hair, skin, kit parts, number, face parts, light):
  measured, image-AI or default.
- **Light estimate**: direction, softness, brightness and colour grading derived from the video of a scene.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The fidelity report for the demo scene runs in under 10 minutes per lens region (owner, 2026-12-01: the demo scene has
  two) and gives identical numbers on a second run.
- **SC-002**: A deliberate shift of all players by 1 m is shown by the report as a drop of the position measure and names the
  affected moments.
- **SC-003**: Against the baseline report taken at the start of this feature, the mean colour difference of the demo scene's
  figures drops by at least 30 % (baseline with both lenses ΔE 18.98 → at most 13.29) and the mean outline overlap rises by at
  least 5 percentage points (0.462 → at least 0.512); no single measure worsens beyond its tolerance. (Targets confirmed by the owner
  after the baseline, 2026-12-01: the overlap target was lowered from 15 to 5 points because overlap depends mostly on depth
  and pose, which one camera cannot fix and motion is out of scope.)
- **SC-004**: In close-ups at device scale 3, none of the 20 figures shows blotches, specks or seam lines on shirt, shorts or
  socks, and every collar is a clean rib band (owner check on the squad page, front and back).
- **SC-005**: For 10 moments chosen by the owner, he rates at least 8 as "recognisably the same moment with the same players"
  when render and video frame are shown side by side.
- **SC-006**: On the squad page every visible attribute of every figure shows its origin, and the per-scene shares add up to
  100 %.
- **SC-007**: The face layers can be switched; with image-AI detail off, no face shows a detail that is not in the video.
- **SC-008**: The viewer keeps at least 30 frames per second on the owner's laptop for the demo scene at the default quality
  level.
- **SC-009**: Owner acceptance of the result on the squad page and in the demo scene.

## Assumptions

- The video is the only truth; the existing reconstruction (positions, poses, camera) is the starting point and its errors
  are measured, not fixed, in this feature unless they block the measurement.
- One camera perspective limits what can be measured (hidden sides of bodies, depth); the report states this rather than
  hiding it.
- The numeric targets of SC-003 were first estimates; the owner confirmed them after the baseline run (colour −30 % kept,
  overlap lowered to +5 points).
- Face detail below the video's resolution can only be invented; the owner accepts this as long as it is marked and
  switchable.
- Presets, kit sheets and image-AI views of the demo scene already exist locally; no new paid image-AI calls are needed for the
  measurement itself.
- Motion quality, other scenes' tuning and a second camera are out of scope.
