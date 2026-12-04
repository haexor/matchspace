# Feature Specification: Cloth motion

**Feature Branch**: `025-cloth-motion`

**Created**: 2026-12-04

**Status**: Draft

**Input**: User description (owner, 2026-12-03): "die Stoffphysik ist einfach noch nicht schön". Shirt and shorts look too stiff. The
shorts must always stay under the shirt and lift it. "In jedem Spiel werden Umhänge und Kleidung ordentlich dargestellt." The owner does
not want hand-built fixes and wants an existing cloth engine.

## Background

The players wear one kit, built once for every body type and fitted to each body ("Kit für alle"). Today shirt and shorts are bound to the
skeleton like a second skin. Each garment point follows the bones near it, so the fabric never swings, trails or settles.

The goal and the path were agreed with the owner on 2026-12-03 ("passt"). The goal:

- the shorts are never seen through the shirt, and the kit is built so that this holds by construction;
- hem, sleeves and shorts legs swing slightly, with follow-through when a player stops, turns or kicks;
- the kit is built once for all players and body types and fitted to each body;
- it runs in the browser viewer for about 22 players at once, and later on phones (integration into the club platform vereinsfunk, with
  every effect self-contained and switchable).

The path is the one games take:

- **Step 1** (done, merged on 2026-12-04): near its hem the shirt is partly bound to the thighs, so a rising thigh lifts the hem instead of
  the shorts coming through it.
- **Step 2** (this feature): limited cloth motion. Each garment point may move away from its bound place only by a small maximum distance:
  more at hem, sleeve ends and shorts legs, none at collar, shoulders and waistband. The body pushes the fabric out through simple body
  volumes, and the shirt lies over the shorts, so the shorts stay under it.

### Measured on main after step 1

Demo scene `veo-szene-nah-ki`, 20 players, garment check of the viewer on every 5th frame:

- **Shorts through the shirt**: 3 players, each in 1–2 of 50 checked frames, up to 4.2 mm deep. These spots sit at the hip crease. When
  the hip bends, the skeleton binding presses the outer layer into the inner one there; the shirt's weights alone cannot avoid this (three
  variants were tried and dropped).
- **Body through garments**: only at boots and socks, 4 players.
- **Shorts in front of the shirt hem while walking**: 0.9 % of the shorts points under the hem (player own-1008).

### Offline trial

A trial on player own-1008 (walking, 4 s) compared cloth engines:

| Engine | Result |
|---|---|
| NVIDIA NvCloth (maximum distance 2 cm, body volumes) | shorts over the shirt 1.1 %, fabric inside the body 0.5 %, distance from the bound place 1.3 cm (95th percentile), 0.3 s of computing for 4 s of one player |
| Blender cloth with a soft pin goal | lumps and holes |
| ContourCraft (learned cloth) | deferred |

With NvCloth at 2 cm the swing was hardly visible. Small slits came from degenerate edges of the remeshed trial mesh, not from the engine.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Measure the kit's motion (Priority: P1)

For a scene, the owner gets one report on the kit's motion: per player and for the whole scene.

For each region (hem, sleeves, shorts legs, and the held parts at collar, shoulders and waistband) the report gives:
- how far the fabric swings away from its bound place, and how quickly it settles after a stop or turn;
- how far any point lies from its bound place;
- how much the fabric stretches.

For the whole kit it gives:
- where and how deep the shorts come through the shirt, and in how many frames;
- where and how deep the body comes through the garments, and in how many frames;
- the computing cost per player.

The report is produced the same way with cloth motion off and on, so both can be compared.

**Why this priority**: Stiffness and layers coming through are seen by eye, but only numbers make a change comparable. They also tell
whether the cost allows 22 players today and phones later. The numbers with cloth motion off are the baseline for every later story.

**Independent Test**: Run the report on the demo scene with cloth motion off. It returns every listed number. The layer and body numbers
match the viewer's existing garment check for the same frames.

**Acceptance Scenarios**:

1. **Given** the demo scene with cloth motion off, **When** the owner runs the report, **Then** it lists:
   - for each player and region, swing, distance from the bound place and stretch;
   - shorts through the shirt and body through the garments (depth, frames);
   - the cost per player.

   Swing is close to zero with cloth motion off.
2. **Given** a report with cloth motion off and one with it on, **When** the owner compares them, **Then** each number is shown before
   and after.

---

### User Story 2 - The kit moves like fabric (Priority: P1)

The owner opens a player, on the player page or in a side-by-side clip, and switches cloth motion on and off:
- **Off**: the kit looks exactly as today.
- **On**: hem, sleeves and shorts legs trail and swing slightly when the player starts, stops, turns, kicks or jumps, and settle again.
  Collar, shoulders and waistband stay where they are.

The shorts stay under the shirt, and the shirt lies over them and lifts with them. In particular, they no longer come through at the hip
crease.

**Why this priority**: This is the visible improvement the owner asked for.

**Independent Test**: For one player from the demo scene, the owner views the side-by-side clip with cloth motion off and on. The report
for that player shows swing at hem, sleeves and shorts legs, and shows no shorts through the shirt.

**Acceptance Scenarios**:

1. **Given** a player who stops after a run, **When** cloth motion is on, **Then**:
   - the hem and the shorts legs swing forward and settle within about half a second;
   - collar, shoulders and waistband do not move away from their bound place.
2. **Given** a player bending the hip (kick, sprint start), **When** cloth motion is on, **Then** the shorts do not show through the shirt
   in any frame.
3. **Given** cloth motion switched off, **When** the scene plays, **Then** the kit looks as it does without this feature.
4. **Given** any body type (youth slim, youth, youth broad, adult male, adult female), **When** cloth motion is on, **Then** the same kit
   moves on each of them without extra work per player.

---

### User Story 3 - The whole scene in real time (Priority: P2)

The owner plays the demo scene with all players and cloth motion on. The viewer stays smooth within the frame-time targets of the
rendering levels (feature 022).

Quality may scale down where it is not seen. For example, players far from the camera may move their kit at a lower rate, or not at all.
Such a player must not jump visibly when they come closer.

**Why this priority**: Without the whole scene, cloth motion is only a demo. The measured cost per player also decides how this can reach
phones later.

**Independent Test**: Measure the frame time of the demo scene with all players and cloth motion on, at each rendering level, on the
owner's laptop. Read the cost per player from the report.

**Acceptance Scenarios**:

1. **Given** the demo scene with 20 players and cloth motion on, **When** it plays on the owner's laptop, **Then** frame times stay within
   the 022 targets: standard below 33 ms, high below 50 ms.
2. **Given** a player moving from far to near the camera, **When** their kit goes to full quality, **Then** it does not jump or pop.

---

### User Story 4 - Robust under seeking, pausing and cuts (Priority: P2)

The owner seeks, pauses, plays backwards and frame by frame, switches scenes, and switches cloth motion on and off while the scene plays.

The kit never explodes, stretches wildly, disappears or jumps. After a seek it settles at once into a plausible state. While paused, it
stays still.

**Why this priority**: The viewer is used for analysis, with constant seeking and pausing. Cloth that breaks there would be worse than
stiff cloth (owner rule: nothing may disappear).

**Independent Test**: Run a scripted sequence of seeks, pauses, scene changes and on/off switches on the demo scene. Check every shown
frame for stretch beyond the limit, points beyond their maximum distance, and missing garments.

**Acceptance Scenarios**:

1. **Given** a playing scene, **When** the owner jumps to another time, **Then** the kit is shown in a plausible state in the first frame
   after the jump, within its limits.
2. **Given** a paused scene, **When** time stands still, **Then** the kit does not move.
3. **Given** a player whose motion has a gap or a sudden jump in the data, **When** cloth motion is on, **Then** the kit follows within
   its limits and does not fly away.

---

### Edge Cases

- A player falls, lies on the ground or gets up (existing motion of falling and lying): the fabric must not pass into the ground or the
  body, and must not stretch.
- Two players in contact: their kits may touch but do not need to collide with each other (out of scope). Neither kit may stretch or
  break because the other body is near.
- The goalkeeper wears long sleeves: the long-sleeved shirt moves like the short-sleeved one; the base layer and gloves stay bound.
- A player enters or leaves the scene or is filled in for a gap (scene filling): the kit starts in its bound place, without a visible jump.
- Very fast motion (a sprint start, a slide tackle): the maximum distance holds; the fabric never trails further than its limit.
- Weak device or low rendering level: cloth motion can be off, and the viewer then looks as it does today.

## Requirements *(mandatory)*

### Functional Requirements

**Motion**

- **FR-001**: Shirt and shorts MUST be able to move away from their skeleton-bound place, each point by at most its maximum distance.
  The maximum distance MUST be largest at hem, sleeve ends and shorts legs, and zero at collar, shoulders and waistband.
- **FR-002**: The fabric MUST respond to the player's motion with follow-through and settling (inertia and gravity), not only with a
  fixed offset.
- **FR-003**: No body part covered by a garment may come through it beyond today's measured state, per player and per garment. This
  acceptance requirement is independent of the collision method used to meet it.
- **FR-004**: The shirt MUST lie over the shorts in every frame: no shorts point covered by the shirt may come out through it. This
  includes the hip crease, where it fails today.
- **FR-005**: The fabric MUST NOT stretch or shrink beyond a fixed limit, so it does not look like rubber, and MUST NOT tear, show holes
  or slits, or turn inside out. The limit: an edge's length may differ from its rest length by at most 5 percentage points more than the
  same edge in the bound kit of the same frame. The bound kit already stretches by about 12 % (95th percentile) where the skeleton
  binding deforms it.
- **FR-006**: The kit MUST be prepared once per body type and garment from the shared kit, with maximum distances and collision geometry
  derived from the template. It MUST work for every player without per-player setup. For US2, the collision guard follows the skinned
  garment surface; body-volume capsules are deferred because the measured prototype destabilized the cloth (research R11).
- **FR-007**: The cloth computation MUST come from an existing, maintained cloth engine, used as intended (maximum distance and layer
  order), and not from hand-built per-case corrections. Its licence MUST allow use and redistribution in this project and in the
  later vereinsfunk integration, and its required notices MUST ship with the viewer.

**Viewer**

- **FR-008**: The viewer MUST have a switch for cloth motion, with its texts in German and English. With it off, the kit MUST look and
  move exactly as before this feature.
- **FR-009**: The cloth motion MUST be a self-contained part of the viewer that can be left out, for example on weak devices or in the
  later vereinsfunk integration, without affecting the rest.
- **FR-010**: Seeking, pausing, stepping frame by frame, playing backwards, changing scenes and switching cloth motion on or off MUST
  never make the kit explode, stretch beyond FR-005, leave its maximum distance, disappear or jump visibly. After a seek, the kit MUST
  show a plausible state in the first frame.
- **FR-011**: Quality MAY scale down for players who are small on screen (lower rate, or bound only). Changes between levels MUST blend
  without a visible jump.
- **FR-012**: The textures of the garments (from the video or the AI images) MUST stay unchanged. Only the shape moves.

**Measurement**

- **FR-013**: A report MUST give, per scene, per player and per region (hem, sleeves, shorts legs, held parts):
  - swing amplitude and settling time;
  - distance from the bound place (95th percentile and maximum);
  - stretch;
  - shorts through the shirt and body through the garments (depth and number of frames, on the same frames as the viewer's garment
    check);
  - computing cost per player.
- **FR-014**: The report MUST run with cloth motion off and on, and MUST show both side by side.
- **FR-015**: The owner MUST be able to judge cloth motion on side-by-side clips (off and on) of chosen players. The clips and renders of
  minors stay local; only numbers go into docs and pull requests.

### Key Entities

- **Kit cloth setup**: per body type and garment (shirt, long-sleeved shirt, shorts), what the cloth motion needs:
  - the moving mesh;
  - the maximum distance per point;
  - how fabric points are tied to the bound mesh;
  - the collision geometry that keeps cloth outside the body;
  - the layer order.

  It is built once from the template.
- **Body-volume capsule**: a simple shape on a bone that cloth collision can use. Deferred in US2 after the measured prototype destabilized the cloth; the current implementation keeps cloth outside the skinned garment instead (research R11).
- **Cloth state**: per shown player, the current fabric positions and velocities. It is reset to the bound place on a seek, scene change
  or entry.
- **Cloth report**: the numbers of FR-013 for one scene, with cloth motion off and on.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: On the demo scene with cloth motion on, no shorts come through the shirt in any checked frame. Today: 3 players, up to
  4.2 mm.
- **SC-002**: Body through garments is no worse than today: the same or fewer players, frames and depth, still only at boots and socks.
- **SC-003**: With cloth motion on, hem and shorts legs swing visibly and settle:
  - after a stop or turn, they move 1–4 cm away from their bound place and settle within 0.5 s;
  - collar, shoulders and waistband stay within 3 mm of it.
- **SC-004**: No garment point is ever further from its bound place than its maximum distance plus 6 mm. The 6 mm are the engine's
  slack, measured in research R1: it clamps to the maximum distance before it restores the edge lengths. Edge stretch stays below the limit of
  FR-005 in every frame, during playback and during scripted seeks, pauses and scene changes.
- **SC-005**: Frame times with all 20 players and cloth motion on stay within the 022 targets on the owner's laptop (NVIDIA GPU): standard
  below 33 ms, high below 50 ms. The cost per player is measured and reported.
- **SC-006**: The owner, comparing side-by-side clips with cloth motion off and on, judges that the kit looks like fabric and no longer
  stiff.
- **SC-007**: With cloth motion off, the viewer's garment check gives the same result as today.

## Assumptions

- The kit stays as built in step 1, including shirt weights near the hem and shorts weights under the shirt. Cloth motion adds to it;
  with cloth motion off, step 1 is what is shown.
- The maximum distance on the hem has to be larger than the 2 cm of the offline trial to show visible swing. A few centimetres is
  assumed; the exact value is tuned with the owner on the clips.
- The kits of two players do not collide with each other; feature 023 handles bodies in contact.
- The frame-time targets apply to the owner's laptop with the NVIDIA GPU, as in feature 022. Phones are not a target of this feature. Their
  feasibility is judged from the measured cost per player.
- Offline rendering of clips may use the highest quality without a frame-time limit.
- Out of scope:
  - cloth motion for hair, boots, socks, the base layer and gloves;
  - wind;
  - cloth touching the ball;
  - learned cloth (ContourCraft);
  - changes to rendering (022) and to the players' motion (023).
- Depends on the step-1 templates (merged on 2026-12-04, built on main), on the viewer's garment check and frame-time measurement, and on
  the compare and player pages.
