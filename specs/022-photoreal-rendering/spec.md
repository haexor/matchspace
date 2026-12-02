# Feature Specification: Photorealistic Rendering of the Reconstructed Scenes

**Feature Branch**: `022-photoreal-rendering`

**Created**: 2026-12-02

**Status**: Draft

**Input**: Owner, 2026-12-02, after the skin tones from the video (PR #51): "fotorealistisch ist zwar immer noch was anderes, aber ich
glaube viel mehr holen wir aus dieser szene nicht mehr raus oder?" Agreed: the information in the demo scene's video is largely
used up (faces 12–20 px wide, one camera, positions 0.54 m off along the viewing ray, silhouettes overlap 0.47). What still makes the
scenes look like a computer game rather than footage is how the viewer draws them. That holds for every scene, including old
recordings, and needs no new data. Owner: "mach das".

**Scope**: How the viewer lights and shades the figures, the pitch and the picture as a whole. The demo scene `veo-szene-nah-ki` is
the yardstick; every other scene gets the same result without tuning. Measurements from the video, positions, body and face models,
motion and physics stay as they are.

## Clarifications

### Session 2026-12-02

- Q: Should the camera look be on from the start in the broadcast view, or only when switched on? → A: On in the broadcast view; off in close-ups, on the squad page and in the comparison view (each part switchable).
- Q: Should the pages with single figures (player and squad page) get the scene's measured sky light, or keep their neutral studio light? → A: They keep their neutral studio light; the scene's sky light is for the match view. (The comparison view of feature 018 also has its own studio light and keeps it.)
- Q: At which window size is the frame time measured on the owner's laptop? → A: Full screen on the laptop's own display at its normal resolution.
- Q: Which GPU do the frame-time targets apply to, given that the browser runs on the Intel GPU by default (standard: 78 ms there today, 14 ms on the NVIDIA GPU)? → A: The NVIDIA GPU. The owner starts the browser on it; on the Intel GPU the viewer suggests low.

## Background

Already in the viewer and not to be rebuilt:

- ambient occlusion: shade in folds, armpits and where feet meet the ground;
- edge smoothing;
- hair as cut-out strand cards;
- knitted fabric with stitch relief and sheen, and creases;
- skin with fine relief, varying gloss and a reddish rim at grazing angles;
- number print on the shirts;
- sky light plus sun, set from the measured light (sun or overcast) of each scene;
- contact shadows;
- three quality levels (high, standard, low) with a hint when frames get slow;
- a per-scene colour grade, off unless a scene sets one;
- the fidelity report, which compares render and video;
- close-up shots of the viewer for checking.

Still visibly artificial:

- The ambient light is flat, the same from every direction, with no reflections of the sky.
- Skin looks like painted plastic. No light enters it: ears and nostrils do not glow warm against the light, and the shadow edges on the face are hard.
- Hair reads as a helmet: one matte colour, no highlight along the strands, no darker roots.
- Eyes look painted, with no wet highlight.
- The picture is too clean for footage: perfectly sharp, no motion blur, no sensor noise, no glow around bright kit or sky.
- Sun shadows are hard even where the measured light is soft.

The measured skin tone (`skinVideo`, PR #51) and the image-AI pictures stay as they are. Every effect here works on how the
surfaces are lit and how the picture is formed, not on their colours.

**Terms**:
- **Match view**: the main page, which plays a scene. **Broadcast view** means the match view as it opens: all its camera modes, with the
  camera look on (clarification 1).
- **Close-ups**: the player page, and shots taken for judging. Close-up shots taken in the match view switch the camera look off
  explicitly.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Natural light on every figure (Priority: P1)

The owner opens the demo scene in the match view. The figures are lit by a sky with a direction, not by flat ambient light:
- under overcast skies, soft light from above, with the faces and fronts of the bodies lighter than chins and undersides;
- under sun, a warm key light, a cooler fill from the sky and soft shading.

Shirts, boots and eyes show faint reflections of the sky. The pitch and the figures look lit by the same sky.

**Why this priority**: Light is on every pixel of every figure. It is the change with the largest visible effect, and the other
stories (skin, hair, eyes) only look right under a believable light.

**Independent Test**: Compare close-ups and a broadcast-view still of the demo scene before and after, under the scene's measured
light and under a sunny test light. Run the fidelity report against the baseline.

**Acceptance Scenarios**:

1. **Given** the demo scene (measured: overcast), **When** a figure is viewed from the front, side and back, **Then** the shading follows a sky from above (top of head and shoulders lighter, chin and underside of the arms darker) and no surface is lit from below more than from above.
2. **Given** a scene with measured sun, **When** the figures are viewed, **Then** the sunlit side is warmer and brighter than the shaded side, and the shaded side still shows the sky's cooler fill.
3. **Given** the fidelity report against the baseline, **When** it is run after the change, **Then** no measure is worse beyond its tolerance.

---

### User Story 2 - Skin that looks like skin (Priority: P2)

The owner looks at faces and arms in close-up:
- Light enters the skin. Shadow edges on the face are soft and slightly warm.
- Ears, the nose's edges and fingers glow red when lit from behind.
- The skin keeps its measured tone.

**Why this priority**: Faces are where people look first, and plastic skin is the clearest sign of a game. It needs the light of
story 1 to be judged.

**Independent Test**: Close-ups of the four own players with measured skin from PR #51 (own-15, own-5, own-1003, own-6) from the
front and against the light, before and after, in the match view (scene light) and on the player page (studio light). Measure the mean skin colour of the lit face against `skinVideo`.

**Acceptance Scenarios**:

1. **Given** a face lit from the side, **When** viewed in close-up, **Then** the shadow edge on the face is soft and warmer than the lit side, not a hard grey line.
2. **Given** a figure with the sun behind it, **When** ears and fingers are in front of the light, **Then** they show a warm red glow.
3. **Given** dark and light skin tones, **When** the same light falls on them, **Then** the order dark to light stays as measured, and the lit skin's average colour stays within a small difference of the figure's skin under the old shading (the effect does not tint the skin).

---

### User Story 3 - Hair and eyes (Priority: P3)

Hair shows a soft highlight running across the strands, darker roots and some depth between the strands, instead of a matte shell.
Eyes have a small wet highlight that moves with the light and the view, and a visible depth between the clear surface and the iris.

**Why this priority**: Hair and eyes are smaller areas than skin and light, but in close-ups they decide whether a head looks alive.

**Independent Test**: Close-ups of short dark hair, light hair and long hair from three angles, and a front close-up of eyes under the
scene's light, before and after.

**Acceptance Scenarios**:

1. **Given** a head in close-up, **When** the view turns around it, **Then** the hair highlight shifts along the head as on real hair, and the roots near the scalp are darker than the tips.
2. **Given** a front close-up, **When** the light or view changes, **Then** each eye shows a small bright highlight that moves accordingly.
3. **Given** the broadcast view, **When** the scene plays, **Then** hair and eyes add no flicker or shimmering.

---

### User Story 4 - The picture of a real camera (Priority: P4)

In the broadcast view the picture looks like it was filmed with the source camera:
- slightly soft, not razor sharp;
- fast legs and the ball blurred as with the camera's shutter;
- fine sensor noise;
- a faint glow around bright kit and sky;
- slightly darker corners.

Each part can be switched off, and in close-ups the camera look can be off entirely.

**Why this priority**: It hides much of what still looks artificial and lets the rebuild sit next to the video. It is the
cheapest large step, but it only flatters; stories 1–3 make the figures themselves better.

**Independent Test**: Broadcast-view stills and a short clip next to the video at the same moments, with the camera look on and off.
Compare sharpness, noise and blur of render and video at those moments.

**Acceptance Scenarios**:

1. **Given** the broadcast view of the demo scene, **When** the camera look is on, **Then** the render's sharpness and noise match the video at the same moments within a set margin. Motion blur and depth of field, which cost too much for the standard level, match it at the high level and in rendered clips.
2. **Given** the camera look is on, **When** the owner switches one of its parts off, **Then** only that part disappears, and the choice is kept for that viewer.
3. **Given** the player, squad or comparison page, **When** it opens, **Then** it has no camera look; close-up shots in the match view switch it off.

---

### User Story 5 - Soft shadows as measured (Priority: P5)

Sun shadows of players, ball and goal have edges as soft as the measured light says: hard on a clear sunny day, broad and faint
under a thin cloud cover, nearly absent when overcast. Feet always stand in a small, dark contact shadow.

**Why this priority**: Shadows tie figures to the ground. They exist already, only their softness is wrong, so the gain is smaller.

**Independent Test**: Broadcast-view stills of the demo scene (overcast) and of a scene with measured sun, before and after.
Compare the shadow edge width with the measured softness.

**Acceptance Scenarios**:

1. **Given** a scene with measured sun and penumbra, **When** a player's shadow is viewed, **Then** its edge width matches the measured penumbra within a set margin.
2. **Given** an overcast scene, **When** players stand still, **Then** each foot stands in a contact shadow and no sharp cast shadow appears.

---

### Edge Cases

- **Scene without measured light** (old scenes, default light): every effect falls back to the default sky. Nothing turns black, white or noisy.
- **Low quality level**: looks exactly as today. The new effects are off.
- **Slow device**: the existing hint suggests the lower level. Skin, hair and eye shading at standard must not push the frame time over the limit.
- **Very dark and very light skin**: the skin light must not turn dark skin grey or light skin orange (story 2, scenario 3).
- **Image-AI faces recoloured to the measured skin**: the new shading must keep that recolouring intact.
- **Fidelity report and hidden-object (id) passes**: they must keep rendering without the camera look. Their blur and noise would falsify the comparison.
- **Players very close to the camera or partly outside the picture**: depth of field and motion blur must not smear them into the background.
- **Goalkeepers in long sleeves and players with base layers**: skin effects only where skin is.
- **Many figures overlapping**: hair and eye effects must not show through other figures.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: In the match view the viewer MUST light every figure, the ball and the pitch with a sky light that has a direction and colour. It is derived from the scene's measured light: overcast or sun, sun direction, sky colour from the video backdrop when the scene has one, default sky otherwise. The player, squad and comparison pages keep their neutral studio light; the skin, hair and eye shading (FR-003, FR-005, FR-006) applies there too.
- **FR-002**: Glossy surfaces (boots, eyes, wet-looking skin highlights, synthetic shirt fabric) MUST reflect the same sky faintly.
- **FR-003**: Skin MUST let light enter it: soft, warm shadow edges and a warm glow where thin parts (ears, nose edges, fingers) are lit from behind. Only surfaces that are skin are affected.
- **FR-004**: The skin effect MUST NOT change the skin's tone. The measured or image-AI skin stays the albedo. A face recoloured to the measured skin keeps its recolouring.
- **FR-005**: Hair MUST show a highlight along the strands that moves with light and view, darker roots near the scalp, and depth between strands. This works on the existing hair of every figure.
- **FR-006**: Eyes MUST show a wet highlight that follows light and view, and depth between the clear front and the iris.
- **FR-007**: The broadcast view MUST offer a camera look with these parts: lens softness, depth of field, motion blur, sensor noise, glow around bright areas, darker corners. Its strengths MUST be tuned to the source video (US4 scenario 1). Each part MUST be switchable.
- **FR-008**: The player, squad and comparison pages MUST have no camera look, and close-up shots in the match view MUST switch it off. It MUST always be off in the renders of the fidelity report and the hidden-object passes.
- **FR-009**: Sun shadow softness MUST follow the scene's measured light (penumbra and overcast share). Feet MUST stand in a contact shadow in every light.
- **FR-010**: The quality levels MUST stay:
  - low looks and costs as today;
  - standard has all effects of stories 1–3 and 5 in a form that keeps the frame-time target (SC-006);
  - high has every effect at full strength.
- **FR-011**: Every new switch MUST have UI texts in German and English through the viewer's translations. Settings MUST apply on selection, without a save button.
- **FR-012**: The fidelity report against the baseline MUST NOT get worse on any measure beyond its tolerance: positions, overlap, colour difference per body region, pitch.
- **FR-013**: All new assets (sky, noise patterns, hair and eye textures) MUST be procedural or made in the project. No purchased assets and no photographs of real places.
- **FR-014**: Images showing players (close-ups, comparison stills, clips) MUST stay in the git-ignored local folders. Only numbers go into docs and pull requests.

### Key Entities

- **Sky light**: the light from the whole sky around a scene: its brightness by direction and its colour, derived from the scene's measured light and backdrop. Used for shading and reflections.
- **Camera look**: per-scene settings of the picture formation: softness, focus distance and depth, shutter time, noise strength, glow strength, corner darkening. Defaults are tuned to the source camera; viewers can switch parts off.
- **Look comparison**: pairs of stills or clips of render and video at the same moments and views, kept locally, plus the numbers compared (sharpness, noise, blur, shadow edge width, skin colour) for the owner's judgement.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The owner rates the demo scene as clearly more realistic than before. The rating covers close-ups of 4 own players in the match view and broadcast-view stills at 10 moments the owner chooses, each shown next to the video. The owner prefers the new version in at least 8 of the 10 moments and in all 4 close-ups.
- **SC-002**: The fidelity report against the baseline shows no measure worse beyond its tolerance (positions, overlap, colour difference per body region, pitch).
- **SC-003**: The lit skin of the four own players with measured skin keeps its order from dark to light. Its average colour differs from the old shading under the same light by at most 3 colour-difference units: the effect changes how skin is lit, not its tone.
- **SC-004**: With the camera look on, sharpness and noise level of the render each lie within 25 % of the video at the 10 moments of SC-001 at the standard level. The motion-blur length lies within 25 % at the high level and in rendered clips.
- **SC-005**: In a scene with measured sun, the shadow edge width of players lies within 25 % of the measured penumbra. In the overcast demo scene, no player shows a sharp cast shadow.
- **SC-006**: Frame times on the owner's laptop for the demo scene, on its NVIDIA GPU, in full screen on the laptop's own display at its normal resolution: at standard below 33 ms (at least 30 frames per second), at high below 50 ms; low no slower than today. The frame-time measurement left open in feature 019 (SC-008) is done as part of this.
- **SC-007**: Old scenes without measured light open without errors and without black, white or noisy figures.

## Assumptions

- The owner's laptop is the reference device for frame times, measured in full screen on its own display. It is measured once at the start, at all three levels, before any change, so SC-006 has a baseline.
- The camera look is tuned once on the demo scene and the same source camera. Other cameras get their own values later; the defaults apply until then.
- "Before" for SC-001 and SC-003 means the state of main when this feature starts, including the skin tones of PR #51 once merged.
- The fidelity report keeps measuring without the camera look (FR-008). Its colour measure is not expected to improve: it compares with the video's colour-cast pixels, which this feature does not copy.
- Motion blur uses the motion the scene already has. No new motion data is needed.
- Stories are delivered in priority order. Each one is judged on its own before the next is started, so a story that does not convince the owner can be dropped without blocking the others.
- Matchspace is to be integrated into the club platform vereinsfunk later (owner, 2026-12-02). That platform is a responsive web app, also used on phones, and renders story and feed videos. This feature therefore keeps every effect a self-contained part of the scene rendering that degrades to "off" on weak devices, and it treats offline rendering of clips (no frame-time limit) as a use of the high level. The integration itself is a later feature.
- The play mode (`/play`, controlling a player) stays as it is in this feature: its own lights, no camera look, no new shading. It follows when the effects have been accepted in the match view.
- Out of scope: new measurements from the video, position or depth accuracy, new body or face models, hair geometry other than the existing cards, physics, and the calibration cube (`docs/calibration-cube/`, PR #51).
