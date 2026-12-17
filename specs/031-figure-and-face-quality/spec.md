# Feature Specification: Figure and Face Quality

**Feature Branch**: `031-figure-and-face-quality`

**Created**: 2026-12-17

**Status**: Draft

**Input**: User description: "The players in the 3D replay (figures, and above all faces) look like bad computer graphics; the owner wants them clearly better. Start with an inventory of what looks wrong and why, then improve in small steps, highest visible gain first, every visible step judged by the owner in a blind comparison."

## Background

On 2026-12-13, after the blind comparison of feature 030, the owner said that library and lighting details do not matter to them (they saw hardly any difference), but that the figures,
and above all the faces, "look like bad computer graphics" and must get **clearly** better. This is the biggest visible weakness of the replay today.

What exists (features 011, 012, 017, 019, 022, 027): a body model posed from the video, a team kit, a template figure, standard faces for players without enough video information,
AI-generated faces used unchanged with only the skin tone taken from the video, a photorealistic render look (light, skin shading, camera look) and cloth motion. What is not known is
**which** of these pieces the owner reacts to, and how much each contributes. Earlier measures (fidelity colour difference, motion checks) say nothing about "looks like computer
graphics"; only the owner's eye does. This feature therefore starts with finding out what looks wrong, then fixes it in order of visible gain.

Two facts bound what is possible. First, the main camera (the Veo panorama) shows a player with about 61 pixels of height, so most detail in a face cannot come from the video at
all; what the face looks like at that distance is largely decided by the figure and the render. Second, closer scenes exist where more detail is visible. Both matter, and a result
for one does not automatically hold for the other (see Assumptions).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - The inventory: what exactly looks wrong, and why (Priority: P1)

The owner receives a gallery of the current players, rendered the way the viewer shows them: full body and face, from the camera positions that matter (the panorama distance
and the close scenes), in neutral and in play light, standing and in motion. Next to the gallery is a written inventory: every concrete weakness that makes the figures and faces
look like bad computer graphics (for example skin shading and texture, eyes, hair, face shape, proportions, clothing and fabric, silhouette, edges and anti-aliasing, how much
detail the video can supply at all), each with a short cause and a ranking by expected visible gain against effort. The owner reads it, marks what they agree with and what they
see differently, and so confirms the order in which the improvements are made.

**Why this priority**: Nothing can be improved well before it is known what is wrong. A guess here costs whole features; the owner's eye is the only valid measure, so the
inventory is built to be checked by it.

**Independent Test**: Render the gallery for the reference scenes, produce the inventory, and have the owner confirm or correct the ranking. Delivers value alone: the owner knows
where the problem sits, even before anything is changed.

**Acceptance Scenarios**:

1. **Given** the reference scenes, **When** the gallery is rendered, **Then** it shows, per camera that matters, at least one full-body view and one face view of each of several
   different players (different teams, skin tones, hair), at the viewing distance the viewer really offers.
2. **Given** the gallery, **When** the inventory is written, **Then** every listed weakness names where it is seen (which pictures), its cause, whether the cause lies in the video
   resolution, the figure, the texture, the light or the render, and an estimate of visible gain and of effort.
3. **Given** the inventory, **When** the owner reads it, **Then** they can mark each weakness as seen / not seen / seen but different, and the improvement order follows their marks, not
   only the assistant's estimate.
4. **Given** a weakness that no existing tool measures (for example "looks plastic"), **When** it is listed, **Then** it says how it will be judged (the owner's blind verdict), not by a
   made-up number.
5. **Given** the gallery contains players who may be minors, **When** it is stored, **Then** it exists only on the owner's machine under the git-ignored work folder, and nothing of it is
   uploaded or committed.

---

### User Story 2 - Faces clearly better (Priority: P1)

The owner's main complaint is the faces. Using the inventory, the most visible face weaknesses are fixed in small steps, highest gain first. After each step the owner compares old
and new faces in a blind comparison, at the distances that matter, for several different players, and judges for themselves whether the face now looks less like computer graphics.
Steps that the owner does not rate better are not kept.

**Why this priority**: The owner named faces explicitly; they decide whether the replay looks like football or like a game from a past console generation.

**Independent Test**: For one face weakness from the inventory, build the old and the new rendering for the same players, scene, time and camera; run a blind round with control pairs;
the owner's verdicts decide whether it ships.

**Acceptance Scenarios**:

1. **Given** a face step, **When** a blind round is built, **Then** old and new appear in random order per pair without any label, with identical-versus-identical control pairs, and the
   owner's verdicts are collected before any measured number is shown.
2. **Given** the owner's verdicts, **When** a step is rated better in a clear majority of the face pairs and not worse in any camera distance, **Then** it ships; **otherwise** it is
   dropped or reworked and shown again in a new round.
3. **Given** a player whose video does not show the face with enough information, **When** the face is rendered, **Then** the standard face is used, improved like the others, and no
   invented individual face is presented as that player's real face.
4. **Given** a player with a generated face image, **When** the face is rendered, **Then** the image is used unchanged except the per-player skin tone taken from the video and the global
   colour adjustment (constitution VII).
5. **Given** the faces of players who may be minors, **When** any step is built, judged or reported, **Then** all images stay local and no face image leaves the machine, including for any
   external service (the owner's rule: faces of minors strictly local).

---

### User Story 3 - Figures clearly better (Priority: P2)

The rest of the player, body, silhouette, proportions, clothing and fabric, hair, hands and feet, is improved by the same method: highest visible gain from the inventory first, small
steps, blind comparison, the owner decides. Poses stay physically possible and complete in every frame, including falling and lying players (constitution IV), and contact between
players such as holding a shirt stays representable (constitution V).

**Why this priority**: The owner named "the figures and above all the faces"; the figures come second, but a good face on a bad body does not solve the impression.

**Independent Test**: Take one figure weakness from the inventory, run it through a blind round exactly like a face step, and check that poses, contacts and motion checks stay unchanged.

**Acceptance Scenarios**:

1. **Given** a figure step, **When** it is built, **Then** it is judged in a blind round like a face step and ships only on the owner's verdict.
2. **Given** a step that changes the body shape or the clothing, **When** the existing pose, motion and contact checks run, **Then** they do not get worse, and no limb, hand or foot goes
   missing or impossible in any frame.
3. **Given** a step that changes how the shirt, shorts or socks look, **When** the fidelity colour measure to the video is run, **Then** shirt, shorts and skin colour differences are not worse
   than before beyond the measure's noise (unless the owner chose otherwise).

---

### User Story 4 - The improvement holds across distances and the result is documented (Priority: P2)

The owner can see the whole result at once: a final blind comparison of the complete before and after (all shipped steps together) on the reference scenes, at the panorama distance and
at the close distance, as stills and short clips, so that the effect of combined steps and of motion (skin and cloth while running) is judged, not only that of single steps. The feature
records what was done, what was dropped and why, and which weaknesses remain open for later (for example weaknesses that only a closer or second camera can solve).

**Why this priority**: Steps that look good alone can look worse together, and motion can reveal problems stills hide; the owner's overall impression is the goal.

**Independent Test**: Build the final before/after blind set from the first commit of this feature's base and the last, run it with controls, reveal after verdicts.

**Acceptance Scenarios**:

1. **Given** all shipped steps, **When** the final blind set is built, **Then** it contains stills at both distances and short clips for moving players, in random order, with controls.
2. **Given** the owner's verdicts, **When** the key is revealed, **Then** the report lists per pair which side was new and only then the measured numbers; the feature counts as successful only
   if the owner rated the new rendering clearly better overall.
3. **Given** the result, **When** the feature is closed, **Then** the record names every weakness that remains, why it remains and what would fix it, including those that depend on another camera.

---

### Edge Cases

- At panorama distance (about 61 pixels per player) a detail may be invisible; a step that only shows up in close views is still valid, but it must be judged and reported per distance and
  must not be presented as an improvement for the panorama.
- Some weaknesses come from the pose source (a wrong arm position) and not from the figure or the render; they are listed in the inventory but belong to a different feature
  (pose is out of scope here).
- A step that looks better in a still can flicker or shimmer in motion (skin shading, hair, cloth edges); clips are part of the blind set for every step that touches shading, hair or cloth.
- A better-looking face that turns the player into a different-looking person than the video shows (face shape, skin tone, hair colour) is a failure, not an improvement; the video stays
  the source of appearance (constitution VII).
- Players of both teams, light and dark skin tones, different hair colours and a goalkeeper in a different kit must all be in the gallery and the rounds; an improvement that helps one skin tone
  and hurts another is caught only if they are in the set.
- The owner can tell identical pictures apart at times (rendering noise); the control pairs show how much a "difference" verdict is worth, as in feature 030.
- A step that costs too much frame time on the NVIDIA card (more than +10 %) is not shipped as the default; it may stay as a switchable high-quality effect (constitution X).
- The assistant must not preview, hint at or characterise which side of a pair is better before the owner has judged it; numbers come after the verdicts.
- A step that needs an external paid service or a rented card must not be started without an approved limit; a step that would send face images of minors outside the machine is not allowed at all.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The feature MUST begin with an inventory: a rendered gallery of the current players (full body and face, panorama distance and close distance, several players of different teams,
  skin tones and hair, standing and in motion) and a written list of concrete weaknesses with cause, place of cause (video resolution, figure, texture, light, render), expected visible gain
  and effort.
- **FR-002**: The owner MUST be able to confirm or correct the inventory; the order of improvement steps MUST follow the owner's confirmation.
- **FR-003**: Improvements MUST be made in small, separately switchable steps, highest visible gain first (constitution X), each step reversible without touching the others.
- **FR-004**: Every visible step MUST be judged by the owner in a blind comparison: old and new of the same player, scene, time and camera, random side per pair, no label, number, file name or
  page text revealing which is which, control pairs (identical versus identical), key stored apart, numbers revealed only after all verdicts. The existing tool from feature 030 MUST be reused,
  extended only if a gap shows.
- **FR-005**: A step MUST ship only if the owner's blind verdicts rate it better in a clear majority of pairs and worse in none of the camera distances; otherwise it MUST be dropped or reworked and
  shown again.
- **FR-006**: The assistant MUST NOT state or hint which side of a pair is better, or describe a measured difference, before the owner has recorded the verdict for it.
- **FR-007**: All appearance MUST be derived from the video; no purchased or third-party figure models, faces or textures may be used (constitution VII, owner's rule). A face MUST be an individual
  face only if the video holds enough information; otherwise the standard face is used.
- **FR-008**: Generated face images MUST be used unchanged except for the per-player skin tone taken from the video and a global colour adjustment (constitution VII); no averaging across images and no
  matching to the video.
- **FR-009**: Poses MUST stay anatomically possible and complete in every frame, and contact between players MUST stay representable (constitutions IV and V); existing pose, motion and contact checks
  MUST NOT get worse.
- **FR-010**: The fidelity colour measure to the video for shirt, shorts and skin MUST NOT get worse beyond the measure's noise unless the owner chooses it.
- **FR-011**: Frame time on the NVIDIA card MUST NOT be worse than +10 % against the version at the start of this feature, measured interleaved with at least five windows per build; a step above
  that may only ship as a switchable effect that is off by default.
- **FR-012**: Face images and renders of players who may be minors MUST stay on the owner's machine under the git-ignored work folder; they MUST NOT be committed, uploaded to any service, or sent to an
  external model. Only non-identifying measurements may be recorded in the repository.
- **FR-013**: No paid service call, no rented card and no new paid dependency MAY be started without an approved limit from the owner.
- **FR-014**: The inventory and every result MUST state for which camera and distance it holds; a result for the Veo panorama MUST NOT be presented as holding for other cameras without measurement.
- **FR-015**: The feature MUST end with a final blind comparison of the complete before and after (stills at both distances and short clips for moving players), and a record of what was done, dropped
  and left open, with the reason for each open weakness.
- **FR-016**: Tracking, pose estimation, the stadium splat and support for new cameras are out of scope; weaknesses caused by them are listed in the inventory and handed to their own features.

### Key Entities

- **Gallery**: the fixed set of rendered views of current players (players, scenes, times, camera distances) used for the inventory and as the "old" side of every comparison; stored only locally
  where it shows people.
- **Weakness**: one concrete reason the figures or faces look like computer graphics: where it is seen, its cause, where the cause lies, expected gain, effort, and the owner's mark (seen / not seen / different).
- **Step**: one small, switchable improvement tied to one or more weaknesses, with its blind round, verdicts and decision (ships / dropped / reworked).
- **Blind set and verdict**: as in feature 030: pairs and clips in random order with controls, key stored apart, the owner's answers per pair.
- **Open weakness**: a weakness that remains after the feature, with its reason (for example video resolution at the panorama distance) and what would fix it.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The owner has confirmed or corrected the inventory and every listed weakness has a cause, a place of cause and a rank before any improvement step is built.
- **SC-002**: In the final blind comparison, the owner rates the new rendering better than the old one in a clear majority of the face pairs and the figure pairs, and rates it worse in none of the
  camera distances; the owner's own summary says the players no longer look like bad computer graphics, or the feature records honestly that they still do and why.
- **SC-003**: Every shipped step has a recorded blind verdict from the owner; no step shipped on a measured number alone.
- **SC-004**: The control pairs of every round are recorded next to the verdicts, so it is known how much a "difference" answer is worth.
- **SC-005**: The fidelity colour difference to the video for shirt, shorts and skin is not worse than at the start by more than the measure's noise, unless the owner chose otherwise.
- **SC-006**: Mean frame time on the NVIDIA card with the default setting is within +10 % of the start of the feature.
- **SC-007**: Zero face images or renders of possible minors appear in the git history, in any pull request, or at any external service.
- **SC-008**: The existing automated checks (tests, type check, lint, static generation) pass after every shipped step, and the pose, motion and contact checks are unchanged or better.

## Assumptions

- The owner's eye is the measure; "clearly better" means the owner's blind verdicts, not a computed score. The exact majority needed is read from the verdicts of the first rounds together with the control
  pairs; until then "clear majority" means the owner rates the new side better in most pairs with none rated worse by the owner for a camera distance.
- The cameras that matter are the Veo panorama (about 61 pixels per player) and the closer scenes already in the project. Other cameras do not exist yet; results are labelled per camera and distance
  (see feature 029 note: judgements hold for the panorama and are re-measured for other cameras).
- The existing pieces (body model from video, team kit, template figure, standard faces, generated faces with skin tone from the video, render look from feature 022, cloth from feature 025) are the base;
  this feature changes how they look, not where positions and poses come from.
- External services are allowed in principle (constitution IX), but nothing paid or rented starts without an approved limit, and nothing with minors' faces goes outside the machine.
- The blind-comparison tool from feature 030 is reused; the render technique on the NVIDIA card outside the Nix shell is known and documented, and software rendering is too slow for many pairs.
- The feature is long-running: the inventory is delivered and confirmed first (it can be merged alone), then improvement steps follow in separate small increments, each with its blind round.
