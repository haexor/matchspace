# Feature Specification: Team Kit as Garment Shells

**Status**: implemented; specification written retroactively on 2026-11-28 from the code

**Scope**: The coach wants every figure in the 3D viewer to wear a proper football kit: sharp shirt, shorts and socks
as separate garments with clean hems, the same for the whole team, instead of a blurred cloth texture that merges
shirt, shorts, socks and boots. One kit sheet per team is generated once by an image AI from the views of a player of
that team. Every figure of the team (also one without a video texture) wears it as garment shells over the body, with
its own shirt number, plus what that individual player wears (long-sleeved base layer, boots, gloves), read from his
video texture. Goalkeeper, referee and teams without a sheet wear plain-coloured shells of the same shape.

**Related**: [texture alignment log, experiments 31 to 35](../../docs/texture-alignment/README.md) (decisions and
measured results), [002 player identity](../002-player-identity/spec.md) (shirt numbers the kit prints),
[004 split large files](../004-split-large-files/spec.md) (why the avatar code is in several files),
[docs/play/README.md](../../docs/play/README.md) (clothing is a building block of the playable game). Boundary: the
per-player video texture, the skin colour and the image-AI views of a player come from the appearance group
(`tools/veo_looks.py`, `tools/photo_ai.py`, `tools/looks_from_photo.py`); the kit only reads them.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Every figure wears a clean team kit (Priority: P1)

The coach opens a scene and sees every player in the real colours and pattern of his team, each garment with a crisp
edge, plus the player's own number on the back; a player without a video texture looks as tidy as one with it.

**Why this priority**: This is the visible result. The earlier body texture made the shirt look spongy and ran the
socks into the boots (experiment 31).

**Independent Test**: Open a scene with a kit sheet for both teams; look at one player of each team in the T-pose and
in a running pose, then at a player without a video texture, a goalkeeper and a team without a sheet.

**Acceptance Scenarios**:

1. **Given** a scene with a sheet per team, **When** the viewer loads, **Then** every outfield figure of such a team
   wears shirt, shorts and socks shells textured from the sheet, and boots in the colour read for him (goalkeepers and
   referees as in scenario 4).
2. **Given** a figure without a video texture, **When** it is created, **Then** it still wears the shells.
3. **Given** a player whose shirt number was read from the video, **When** his shell is built, **Then** the number is
   printed on the back of his own copy of the sheet (light on dark fabric, dark on light fabric); a track carrying
   only a label gets no number (never invented).
4. **Given** a goalkeeper, a referee or a team without a loaded sheet, **When** the outfit is chosen, **Then** plain-coloured
   shells of the same shape and hem shadow are used, with the number printed by a shader if known.
5. **Given** the switch that turns shells off, **When** figures are built, **Then** the old body texture is shown.

---

### User Story 2 - Generate one kit sheet per team, once and cheaply (Priority: P1)

The operator names a team, the folder with the image-AI views of one or more of its players and the team facts
(colours, back lettering). The tool has the image AI draw one flat-lay sheet with six pieces on a light background
(shirt front and back, shorts front and back, left and right sock) and puts it into the scenes of the match.

**Why this priority**: Without a sheet nothing can be worn; each call costs money and the footage shows minors.

**Independent Test**: Run the dry run (no call), then generate twice with the same input (the second run costs nothing);
put the sheet into a second scene.

**Acceptance Scenarios**:

1. **Given** the same views, prompt and model as before, **When** the tool runs again without the force option,
   **Then** no call is made and no cost is booked.
2. **Given** a model whose listed image price is above the cost limit (default 0.5 USD), **When** the tool runs,
   **Then** it refuses before the paid call.
3. **Given** a sheet in which six pieces cannot be found, **When** it is put into a scene, **Then** the tool stops
   asking for a new sheet and writes nothing into the scene.
4. **Given** a scene with no `looks` section, **When** a sheet is put into it, **Then** the section is created.
5. **Given** a finished sheet, **When** it is put into another scene of the match, **Then** no image is generated;
   the measurements are recomputed from the stored sheet (this is also how changed measuring code is re-applied).

---

### User Story 3 - A player's own extras: base layer, boots, gloves (Priority: P2)

Some players wear a dark long-sleeved undershirt, and every player has his own boot colour. The tool reads these from
the player's video texture and leaves unreadable things empty.

**Why this priority**: It distinguishes players of one team, but works on tiles of a few pixels, so it is conservative.

**Independent Test**: Run it where one player has a dark forearm and another a bare one; check `baseLayer` (colour or null).

**Acceptance Scenarios**:

1. **Given** a forearm that is not skin-coloured and darker than lightness 75 (of 255), **When** read, **Then**
   `baseLayer` is a neutral dark of the forearm's lightness and the figure gets a long-sleeve shell under the shirt.
2. **Given** a bare forearm or a bright non-skin sleeve, **When** read, **Then** `baseLayer` is null.
3. **Given** no known skin colour, **When** a player is read, **Then** `baseLayer` and `gloves` are null and only
   the boot colour is written.

### Edge Cases

- The AI draws fewer or more than six separate pieces, or pieces touch: the sheet is rejected (FR-003).
- The shirt has no sleeve area (sleeveless or long-sleeved drawing): the tool stops; only short sleeves are supported.
- A small light or dark label on the shorts is painted out; a crest or print on the shirt, stripes and cuffs stay.
- At side seam, sleeve root and hem the front/back sheet and torso/sleeve mapping are chosen per triangle, not per
  vertex, so no sliver of the wrong region is stretched over the shoulder.

## Requirements *(mandatory)*

### Functional Requirements

**Kit sheet (`tools/kit_sheet.py`)**

- **FR-001**: The system MUST ask the image AI for one 1:1 sheet per team from the four views (front, back, left, right)
  of each named reference player, with a prompt built from the team facts: shirt, shorts and sock colours, the front
  design (default: plain, at most a tiny crest) and the back lettering (`backText`) if any.
- **FR-002**: The prompt MUST demand the six separate pieces on a plain light grey background, the shirt
  short-sleeved and flat with the sleeves spread, no person, undershirt, gloves or boots, and MUST forbid any shirt
  number; without back lettering it MUST demand a plain back even if the input views show a number. Covered by tests.
- **FR-003**: The system MUST find the six pieces as connected regions against the background (colour distance above
  18 from the median of the top-left corner, area above 800 pixels, no closing because the sleeves of the two shirts
  lie close together) and order them by row (shirt, shorts, socks) and left/right. Any other count MUST be an error.
  *Only the count is checked; the shape of the pieces is not verified beyond the row order.*
- **FR-004**: A generation with the same prompt, model and input views MUST NOT call the AI and MUST cost nothing
  (16-character digest stored beside the sheet); a force option overrides.
- **FR-005**: Before a paid call the system MUST refuse a model whose listed image price exceeds the cost limit.
  Every charged call MUST be booked in the ledger (`kosten.jsonl`), also without a usable image. A cost above the limit
  after the call only warns. A dry run makes no call. Covered by a test (refusal before the call).
- **FR-006**: From the shirt silhouette the system MUST derive, as shares of the shirt rectangle: torso edges and top
  (median over rows 55 to 75 % of the height), sleeve root (centre of the connected run of edge rows, so outliers at
  the hem do not count), cuff centre and sleeve width at root and cuff. The cuff is the shorter of the two outline edges
  at the outermost corner of the outline (simplified to 3 % of its length); the axis is the perpendicular from the
  root onto that edge. Fewer than 30 sleeve pixels give no shape and stop the tool. Covered by tests.
- **FR-007**: For each shorts piece the system MUST store left and right edge at 8 evenly distributed heights
  (`SHORTS_ROWS`) so the narrower waistband is not sampled beyond the fabric. Covered by tests.
- **FR-008**: The stored sheet MUST have the background beside each piece filled with the piece's own edge colours
  (inpainting radius 12 from a piece mask closed 5 x 5 and eroded 3 x 3), so mapping slightly beyond the edge never
  shows grey. Covered by tests.
- **FR-009**: Small compact specks on the two shorts pieces MUST be removed: brighter than the fabric median by more than
  `SPECK_BRIGHT` = 55 or darker by more than `SPECK_DARK` = 80, area at most `SPECK_AREA` = 0.8 % of the piece, fill
  ratio of the bounding box at least `SPECK_FILL` = 0.4, aspect ratio at most `SPECK_ASPECT` = 5, elongation at most
  `SPECK_ELONGATION` = 2.5 (a diagonal stripe stays). Shirt and socks are never cleaned. Covered by tests.
- **FR-010**: Putting a sheet into a scene MUST write the image to `kit/<team>.png` and the entry `looks.kit.teams.<team>`
  (file, size, six rectangles, shirt and shorts shape) into `meta.json` without disturbing other content, and MUST
  work without an AI call. Covered by tests.

**Player extras (`tools/kit_player.py`)**

- **FR-011**: The system MUST read, per player, the forearm tiles (rows 10 to 60 % of the tile) and foot tiles of the
  VIDEO texture (not the image-AI views, which show invented sleeves and boots) and write `baseLayer`, `gloves` and
  `boots` as `#rrggbb` or null into `looks.kit.players.<player>`.
- **FR-012**: `baseLayer` MUST be set only if the forearm is not skin (Lab chroma distance below `SKIN_CHROMA` = 16 from
  the player's skin colour, lightness difference below 70) and has lightness below `DARK_SLEEVE` = 75; the colour
  written is a neutral dark of that lightness, since grass and skin mix into a tile of a few pixels. Without a skin
  colour `baseLayer` and `gloves` MUST be null. Covered by tests.
- **FR-013**: `boots` MUST be the median colour of the foot tile without its light, colourless border (lightness above 205,
  chroma below 16), averaged over both feet; with 20 or fewer texels left, all texels are used. Covered by tests.
- **FR-014**: Glove detection (hand rows 80 to 97 %; a glove is a non-skin hand end, or one that differs from a dark
  sleeve by more than `GLOVE_DIFF` = 40) is off by default because the hand is a few pixels. *Partly met: the
  command-line entry never switches it on, so `gloves` is always null in practice; see gaps.*

**Garment shells (`web/garments.js`, `web/avatar.js`, `web/looks.js`)**

- **FR-015**: By default every figure MUST be dressed in shells (shirt, shorts, socks, boots, optional base layer and
  gloves) bound to the body's skeleton; a switch turns them off. Each shell is cut cleanly at the zero line of its
  clothing field (metres, positive = covered) and lifted along the normal by `PAD`: shirt 1.8 cm, base layer 0.9 cm,
  shorts 1.6 cm, socks 0.7 cm, boots 1.2 cm, gloves 0.6 cm. Precedence: shirt over shorts over boots over socks. In
  shell mode the body keeps no fabric padding under shirt and shorts.
- **FR-016**: The four clothing fields MUST be smoothed over the mesh neighbours (`EDGE_SMOOTHING` = 8 passes) once, before
  texture and shells read them, so shell edges and body colour share one smooth line; the boot field is the negation
  of the sock field, so socks and boots stay congruent. Boots end `BOOT_DROP` = 2.5 cm below the boot field.
- **FR-017**: With shells on, a known skin colour and a video texture, the body MUST take the player's skin colour from
  7 cm to 1.5 cm below a clothing edge (soft at both ends), because the video mixes fabric colour into the skin there.
- **FR-018**: Shirt, shorts and socks MUST be textured from the sheet by position in the rest pose: front or back piece per
  triangle by the normal; torso inside 4 % of the shirt rectangle's edge; sleeves along the measured axis from root to
  cuff, mirrored for the right arm, width limited to the measured sleeve width; shorts inside the measured outline with a
  4 % margin; socks from the left and right sock pieces. Torso or sleeve is chosen per triangle by its centre. A shape without
  `sleeveW` or without a shorts outline (older scenes) still maps, without width limit or outline.
- **FR-019**: The shirt MUST flare out by `HEM_FLARE` (1.2 cm over the lowest 5 cm) with a darker hem edge (factor 0.8 in the
  lowest 1.2 cm); the shorts MUST darken beneath the hem (by up to 40 % over 6 cm), so shirt and shorts of the same
  colour stay distinguishable.
- **FR-020**: Boots MUST be single-coloured in the player's colour (default `#202020`) with a protruding sole (2 cm high,
  0.8 cm lip), a dark stud plate (0.7 cm) and slightly lighter lacing; the sole is light for a dark boot and dark for
  a boot above linear luminance 0.63. The zones are computed per pixel from the rest pose.
- **FR-021**: The base layer MUST run from 1.5 cm inside the shoulder base to the wrist, gloves cover all beyond 1.2 cm
  inside the wrist (by position in the T-pose rest pose).
- **FR-022**: Per figure the viewer MUST make a copy of its team's sheet with the number printed on the back (font height
  34 % of the shirt rectangle, centred at 46 % of its height, at most half its width; light or dark by the fabric
  lightness in the middle of the back, threshold 150), only if the entity has a number that is not a label; the copy
  and the player's extras are cached per figure.
- **FR-023**: A goalkeeper or a team without a loaded sheet MUST wear plain shells: shirt from `teams.<team>.kit.shirt` else
  the team colour; shorts from `kit.shorts` else 40 % of the shirt colour; socks from `kit.socks` else the team colour.

### Key Entities / Data

- **Team facts file** (shared with the image-AI tool): per team colour words, optional `front` design, `backText` lines.
- **Kit sheet**: `<team>_kit.png`, `<team>_kit.json` (digest, model, cost, inputs, prompt), ledger `kosten.jsonl`.
- **Scene kit** (`meta.json`, `looks.kit`): `teams.<team>` with `file`, `size` [w, h] in pixels, `boxes` (`shirtFront`,
  `shirtBack`, `shortsFront`, `shortsBack`, `sockL`, `sockR`, each [x, y, w, h] in pixels) and `shape` (`body` left edge,
  right edge, top; `sleeveS` root, `sleeveC` cuff centre, `sleeveW` width at root and cuff; `shortsFront`/`shortsBack`
  eight left/right pairs; all shares of the piece rectangle); `players.<player>` with `baseLayer`, `gloves`, `boots`.
- **Read, not written**: `looks.skin.<player>` (RGB 0 to 255), the video texture with its segment table, `looks.players`,
  and `teams.<team>` colours and kit overrides.
## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A sheet costs about 0.04 to 0.08 USD per team; a repeat with the same input costs nothing (source:
  experiment 31; the price depends on the model; the repeat rule is tested).
- **SC-002**: 28 tests in `tests/test_kit_sheet.py` and `tests/test_kit_player.py` pass (run on 2026-11-28), plus the
  cost-limit test in `tests/test_photo_ai_cost.py`.
- **SC-003**: Experiment 31: "shirt (number per player), shorts, socks, boots and base layer separate, without jaggies at
  the hem and without a transition socks/boot; both teams with one sheet each" (visual check, no numeric measure).
- **SC-004**: Experiment 35: the opponent's sleeve in the T-pose shows "a closed white band all round instead of a
  sliver"; before, the measured sleeve axis was about 8 degrees where the sheet has 30 to 40 degrees (visual check).
- **SC-005**: The sheet is faithful in the measured colours: sleeve and torso of the home shirt differ by at most 1
  level per channel (229/15/31 against 230/14/30, experiment 34); the visible tone difference was shadow under the arm.
  Beyond that the sheet is only visually checked (SC-003).
- **SC-006**: Detection accuracy of base layer and gloves over a match, the frame-time cost of up to six extra skinned
  meshes per figure and the rate of unusable AI sheets were *not measured*.

## Implementation map

| File | Responsibility | Tests |
|---|---|---|
| `tools/kit_sheet.py` | Prompt, paid sheet call with cache and cost limit; finds the six pieces; shirt, sleeve and shorts shape; edge continuation; speck removal; writes sheet and `looks.kit.teams` | `tests/test_kit_sheet.py`, `tests/test_photo_ai_cost.py` (limit) |
| `tools/kit_player.py` | Base layer, gloves (off) and boot colour per player from the video texture tiles into `looks.kit.players` | `tests/test_kit_player.py` |
| `web/garments.js` | Field smoothing, cutting at the zero line, padding, hem flare, sole, texture coordinates from the sheet, shading, boot material, dressing a figure | none |
| `web/avatar.js` (kit parts) | Clothing fields, switch for shells, smoothing call, shell creation per figure, number shader for flat shirts, skin band under hems | none |
| `web/avatar-look.js` | Video-texture coordinates and shader of the body (no kit logic of its own; the skin band reads its texture) | none |
| `web/looks.js` (kit parts) | Loads sheets, per-player sheet copy with number, outfit choice (sheet or flat) | none |

## Known gaps and deviations

- **Gloves never detected in practice.** `tools/kit_player.py` supports glove detection and its text says "gloves only
  with an option", but the command-line entry offers no such option and `main` never passes it. The glove shell in
  `web/garments.js` is reachable only from hand-edited data.
- **Base layer only if dark.** A light or coloured long-sleeved base layer is not shown, and the dark colour is replaced
  by a neutral one (a test fixes "bright sleeve is no base layer").
- **No automated test for any web file.** Mapping, cutting, number printing and the fallbacks were checked only
  visually; the tests do not cover `main` of `kit_player.py` either.
- **Stale comment.** The docstring of `shirt_shape` still names the old cuff rule (outermost 6 % along the principal axis);
  since experiment 35 the code uses the perpendicular to the cuff edge.
- **Fragile sheet reading.** Hard-coded thresholds (distance 18, area 800 pixels, background from a 20 x 20 patch at the
  top-left corner, which fails if a piece reaches the corner). A rejected sheet means another paid call.
- **Open visible defects (log).** Sawtooth edge at the armpit between torso and sleeve (mapping switches per triangle;
  blending both in the shader was not done), seams at the body sides, shoulder cap, isolated light points at the shorts
  hem, no cloth movement.
- **Goalkeeper has no own sheet**: plain shells in the team colour although his real shirt differs; figures without a
  photo keep the model's default skin and hair (experiment 33).
- **Two number paths**: a sheet shirt gets its number in a canvas copy, a flat shirt via a shader (different font and size).
- **README out of date.** Its viewer section says that without a video texture the kit is one colour per body region;
  every figure now wears shells (its kit paragraph further down is correct).
- **Per-scene copy by hand**: nothing keeps the copies of a sheet in step after a regeneration. German leftovers remain in
  view file names, console warnings and the switch label.

## Non-goals (dead ends and decisions, with the reason)

- **Boots per player from an AI sheet**: boots are about 8 pixels in the video, the AI would invent them; only the colour
  comes from the video.
- **Hairstyles per player**: the model has two hair shapes, nearly all players have mid-length hair (colour comes per player
  from the AI views), and video tiles of the head are smeared.
- **Face shape per player**: the measured proportions vary by only 1.7 to 3 % (noise level); the AI draws every face alike.
- **Foot sliding** (solved by foot planting, `tools/foot_planting.py`) and **cloth simulation** (shells follow the skin
  weights only; physics belongs to the later simulation goal) are not part of the kit.
- **Names on the back**: the video gives no name per player; only the team's back lettering goes into the sheet.
- **Extras from the AI views**: they show what the model invents, so only the video texture is read.

## Assumptions

- The body model stands in a T-pose in its rest pose with the arms along the x axis; the shell mapping depends on it.
- The image-AI views and `looks.skin` exist before the kit tools run; the extras tool needs the scene with the photos
  (skin) and the one with the video texture (tiles).
- Plain colours are linear values (three.js converts a hex colour once); converting twice renders all colours too dark.
