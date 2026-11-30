# Feature Specification: Player Template Figure and Squad Page

**Feature Branch**: `017-player-template`
**Created**: 2026-11-29
**Status**: Draft
**Input**: Owner request of 2026-11-29: "I want this more photorealistic. The sleeves are all still jagged, the faces
don't look nice etc. I would like us to get at least one dummy atlas/figure that looks 'perfect' and then only adapt it
per player, depending on what image information we have about that player. I want a page on which I can look at every
player in T-pose." Owner decisions of the same day: the template is built from MakeHuman/MPFB; the face is adapted in two
stages (first the template face, then the image-AI front view).

**Scope**: The demo scene `veo-szene-nah-ki` (close scene, about 1480 s into the match). Other scenes get the new figure
as well, but are not tuned.

## Clarifications

### Session 2026-11-29

- Q: How old should the template figure look? → A: 14 years for our own youth team to start with, but configurable:
  every youth age group has a different age, and the same template is to be used for the men's and the women's team.
- Q: Where does each player's hair style come from? → A: Automatically from the player's image-AI views: hair length
  is measured from the hair area of those views and the template style of that length is taken; when unclear, the
  default style.

## Background

Today every figure is a low-poly game character (Quaternius, CC0) that the viewer reshapes into a teenager while loading.
Its silhouette, ears and jaw are visibly faceted, and there are no surface maps (normal, roughness). The garments are cut
out of the coarse body mesh, so every hem (sleeve end, base-layer cuff, sock top) follows the triangle edges and
looks jagged. The image-AI front view is projected onto a head that was not made for it, which makes the faces look
patchy. There is no page that shows all players of a scene at once, so comparing figures means switching one by one.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Look at the whole squad in T-pose (Priority: P1)

The owner opens one page for a scene and sees every figure (both teams, goalkeepers, referee) standing side by side in
the T-pose, grouped by team, each slowly turning. A click on a figure opens it on the single-player page.

**Why this priority**: It is the yardstick for everything else in this feature: every change to the template or to the
per-player adaptation is judged here, all players at once. It works with the current figure too, so it ships first.

**Independent Test**: Open the squad page for `veo-szene-nah-ki`; count the figures against the scene's player list;
click one and land on the single-player page of that player in the T-pose.

**Acceptance Scenarios**:

1. **Given** a scene with 20 figures, **When** the squad page opens, **Then** all 20 stand in the T-pose in rows per team
   (own team, opponent, others), each labelled with number (or id when the number is unknown).
2. **Given** the squad page, **When** the owner turns the turntable off, **Then** all figures stop facing the camera;
   a front/back switch shows them all from behind.
3. **Given** the squad page, **When** the owner clicks a figure, **Then** the single-player page of that player opens
   in the T-pose.
4. **Given** the page loaded with an English browser, **Then** no German text is shown (and vice versa).

---

### User Story 2 - One "perfect" template figure (Priority: P1)

Every figure is built from one carefully made template (first preset: a 14-year-old boy) with a real face (eyes, eyelashes,
eyebrows, lips, ears), hair, and skin with surface detail. It moves with the existing pose data without changes to the
pose pipeline.

**Why this priority**: This is the photorealism the owner asked for; everything per player builds on it.

**Independent Test**: Open the squad page and close-ups of one player (face, profile, hands): no visible facets on
silhouette, ears or jaw; the scene plays back with the same poses as before.

**Acceptance Scenarios**:

1. **Given** a close-up of the head at the single-player page's face camera, **Then** the outline of ears, jaw and
   skull is smooth (no straight polygon edges visible) and the face has eyes with irises, eyelashes and eyebrows.
2. **Given** the demo scene played back, **Then** every figure follows its poses as before; feet stand on the ground,
   no limb points away from its joint.
3. **Given** the template, **Then** its source and licence are documented next to it, and it can be rebuilt from that
   source with one documented command.

---

### User Story 3 - Garments with clean hems (Priority: P1)

Shirt (short or long sleeve), base layer, shorts, socks, boots and gloves are garments of their own with a modelled hem,
not cut-outs of the body. The team kit sheet of the image AI is carried over onto them, including the printed number.

**Why this priority**: The jagged sleeves are the most visible defect named by the owner.

**Independent Test**: Close-up of a sleeve end, base-layer cuff, shirt hem and sock top of one player per team, in the
T-pose and during play.

**Acceptance Scenarios**:

1. **Given** a close-up of a sleeve end, **Then** the edge is a smooth ring with visible fabric thickness, no zigzag.
2. **Given** a player with a dark base layer, **Then** the base layer runs from under the short sleeve to the wrist
   without the skin or shirt showing through in the T-pose or in the scene.
3. **Given** a team kit sheet, **Then** front, back and sleeves of the shirt show the sheet's design in the same places
   as the sheet, and the back shows the player's number.
4. **Given** a figure in motion (running, kicking), **Then** no body part pokes through a garment in more than the
   tolerance of SC-004.

---

### User Story 4 - Adapt the template per player from image information (Priority: P2)

Each figure differs from the template only by what was measured for that player from the video or the image-AI views:
height and build, skin tone, hair colour and one of a few hair styles, shirt number, base layer, gloves, boot colour.
The face is the template face tinted to the player's skin tone. Anything not measurable stays at the template value.

**Why this priority**: Makes players recognisable from each other without inventing detail.

**Independent Test**: On the squad page, two players with different measured skin tone, hair colour and build look
different in exactly those properties; a player without measurements looks like the template in team kit.

**Acceptance Scenarios**:

1. **Given** a player with measured skin tone and hair colour, **Then** skin (face, neck, arms, legs) and hair show these
   colours, while the surface detail of the template stays.
2. **Given** a player measured taller and broader than the median, **Then** his figure is taller and broader on the
   squad page; the range stays within the measured limits.
3. **Given** a player without any measurement, **Then** the figure uses the template values and the team kit; nothing is
   invented.

---

### User Story 5 - The image-AI face on the template face (Priority: P3)

For players with an image-AI front view, that view is laid onto the face area of the template so that the figure gets
the player's own face, judged on the squad page.

**Why this priority**: Second stage decided by the owner; it only makes sense once the template face looks right.

**Independent Test**: For own-6 and opponent-15 compare the face on the squad page with the image-AI front view: eyes,
nose and mouth sit on the template's eyes, nose and mouth; no double features, no visible seam to the rest of the head.

**Acceptance Scenarios**:

1. **Given** a player with an image-AI front view, **Then** the view is used unchanged (no averaging with the video) and
   aligned by facial landmarks to the template's face area.
2. **Given** a player whose front view has no detectable face, **Then** the figure keeps the stage-1 face and the reason
   is recorded.

---

### User Story 6 - More realistic rendering (Priority: P2)

The viewer renders the figures with contact shadows in folds and joints (ambient occlusion), smooth edges, skin that
does not look like plastic, and visible fabric texture, as on an overcast day.

**Why this priority**: The best template still looks flat without it.

**Independent Test**: The same frame of the demo scene with the new rendering on and off; the page stays fluid on the
owner's laptop.

**Acceptance Scenarios**:

1. **Given** the demo scene, **Then** armpits, collar, the gap between shorts and thighs show soft contact shadow, and
   figure edges show no stair steps.
2. **Given** the demo scene on the owner's laptop, **Then** playback stays fluid (SC-006); a URL switch turns the extra
   rendering off for slow machines and for comparison.

### Edge Cases

- The referee uses the `adult-male` preset unless configured otherwise; goalkeepers use their team's preset.
- Goalkeepers and the referee wear plain garments in their colours (no kit sheet); they use the same garment meshes.
- Players without image-AI views or without video looks: template values plus team kit.
- Unknown shirt number (id ≥ 1000): plain back, nothing printed.
- Scenes far from the camera (players below about 60 px): same figure, no per-player build (falls back to template).
- Hair style: if the measurement from the image-AI views is unclear or there are no views, the default (short) style is used.
- The old figure must remain reachable for comparison until the owner accepts the new one.
- A scene with more figures than fit on one screen: the squad page scrolls or scales, no figure is hidden.

## Requirements *(mandatory)*

### Functional Requirements

**Squad page**

- **FR-001**: A page lists every figure of a scene (everyone with poses or a track: players, goalkeepers, referee) in the
  T-pose, grouped by team and sorted by number, each labelled with number and team (id if no number).
- **FR-002**: The page has a turntable switch, a front/back switch, a figure switch and a scene field that takes the
  scene's folder name under `web/data` and applies it on Enter (the static build cannot list the scene folders, so
  there is no list to choose from); its state is kept in the URL.
- **FR-003**: Clicking a figure opens the single-player page of that player in the T-pose.
- **FR-004**: All texts come from the German and English catalogues; controls follow the project's UI layer.

**Template figure**

- **FR-005**: The template is built offline from a freely licensed (CC0) source with a reproducible, documented command;
  the build tools come from the project's development environment. No purchased models.
- **FR-006**: The template has a body, a face with eyes, eyelashes, eyebrows, and at least three hair styles
  (short, medium, long), plus skin surface maps (colour, normal, roughness).
- **FR-006a**: Age and sex of the template are configurable per team (body preset); the first preset is a 14-year-old
  boy for our own youth team. Presets for other ages, adult men and adult women are built with the same command and
  the same garments. The preset of a team is set in the scene's team configuration by the operator (not taken from
  external metadata); without a setting the default preset applies.
- **FR-007**: The template's skeleton is driven by the existing pose data without changes to the pose pipeline; the
  previous figure stays selectable by a URL switch until the owner accepts the new one.
- **FR-008**: The download size of the template (body, hair, garments, maps) stays below 15 MB per preset (a scene with three different presets loads their sum).

**Garments**

- **FR-009**: Shirt (short and long sleeve), base layer, shorts, socks, boots and gloves are separate garment meshes
  fitted to the template, each with a modelled hem; they share one fixed texture layout (atlas).
- **FR-010**: The team kit sheet is carried over into the atlas once per team; the printed number is added per player.
- **FR-011**: Garments follow the body in every pose; the body underneath is hidden where it is covered. Penetration
  limit: a checked frame is a violation for a figure when a covered body vertex under a visible garment lies more than
  2 mm outside the garment surface, measured along the body normal; violations stay below 1 % of the checked frames
  per figure (SC-004, check T032).

**Per-player adaptation**

- **FR-012**: Per player only measured values are applied: height and build (within the existing limits), skin tone,
  hair colour, hair style, shirt number, base layer, gloves, boot colour. Missing values fall back to the template.
- **FR-012a**: The hair style is chosen automatically: the hair length (short, medium, long) is measured from the hair
  area of the player's image-AI views and mapped to the template style of that length; the measurement and the chosen
  style are recorded per player. Unclear or missing views give the default style. No manual choice.
- **FR-013**: All values come from the video or the image-AI views of that player; none from external metadata.
- **FR-014**: Stage-1 face: the template face, tinted to the player's skin tone, eyebrows in the hair colour.
- **FR-015**: Stage-2 face: the image-AI front view, used unchanged, aligned to the template's face area by facial
  landmarks; without a detectable face the stage-1 face is kept and the reason recorded.

**Rendering**

- **FR-016**: The viewer adds ambient occlusion, edge smoothing, skin shading and fabric detail; a URL switch turns them
  off.

**General**

- **FR-017**: Code, documentation, file names and data values are English; UI texts come from the catalogues.
- **FR-018**: Every behaviour change comes with tests in their own files; image checks are made with the existing
  headless screenshot tool.

### Key Entities

- **Template figure**: body, face parts, hair styles, skeleton, skin maps; built once per body preset from the free source.
- **Body preset**: age and sex of a template build (first: 14, male); chosen per team, default when unset.
- **Garment set**: the garment meshes and their shared atlas layout.
- **Team kit atlas**: the team's kit sheet carried over into the garment atlas (one per team and scene).
- **Player adaptation**: the measured values of one player (build, skin tone, hair colour and style, number, base layer,
  gloves, boots, face source), each with its origin or "not measured".

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The squad page shows 100 % of the figures of `veo-szene-nah-ki` and opens within 10 s on the owner's
  laptop.
- **SC-002**: In head close-ups (squad page and single-player face camera) the owner sees no polygon edges on
  silhouette, ears or jaw, and judges the face "nice" for own-6 and opponent-15.
- **SC-003**: In close-ups of sleeve end, cuff, shirt hem and sock top of one player per team, no zigzag edge is
  visible (owner's judgement, with screenshots at three times the pixel density).
- **SC-004**: Over the demo scene, fewer than 1 % of the checked frames per figure violate the penetration limit of
  FR-011 (body more than 2 mm outside the garment along the body normal).
- **SC-005**: Two players with different measured skin tone, hair colour or build differ visibly in these and only in
  these properties.
- **SC-006**: Playback of the demo scene with all rendering improvements stays at 30 frames per second or more on the
  owner's laptop (RTX A2000 8 GB).
- **SC-007**: The owner accepts the new figure as the default in the scene viewer; afterwards the old figure is removed.

## Assumptions

- The free MakeHuman/MPFB content (body, skins, eyes, eyebrows, eyelashes, system hair styles) is CC0; community assets
  with other licences are not used.
- Measured values already exist for the demo scene: build (`tools/body_build.py`), skin tone (`looks.skin`), base
  layer, gloves, boots (`tools/kit_player.py`), kit sheets (`tools/kit_sheet.py`), image-AI views (`tools/looks_ai.py`).
  Hair colour exists per player from the image-AI views; hair style is measured from the same views (FR-012a).
- The face shape is not varied per player: earlier measurements showed that the image AI draws all faces with the same
  proportions (scatter at noise level).
- The image-AI views show minors; they and any derived face textures stay local and are never committed.
- Shoes keep a generic shape with the measured colour (shoes are about 8 px in the video).
- Only the first preset (14-year-old boy) is tuned for quality in this feature; the configurability is proven by building
  an adult female preset with the same command and showing it on the squad page with the same garments (no tuning).
- Garment cloth simulation is not part of this feature (see the later physics goal).
