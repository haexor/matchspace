# Feature Specification: Player Appearance in the Viewer

**Status**: implemented; specification written retroactively on 2026-11-28 from the code

**Scope**: The coach wants every figure in the 3D viewer to look like its player, using only what the video
shows. This group covers a texture per player cut from the video and mapped onto the body mesh; its optional
sharpening through straight views (back, front, sides) that an external image AI generates from the best video
crops; team data read from the video; a model comparison tool; and the viewer code applying the result. The
footage shows minors, so what leaves the machine, and under which safeguards, is a requirement here (FR-014 to
FR-020). The kit sheet and garment shells (`tools/kit_sheet.py`, `tools/kit_player.py`, `web/garments.js`)
belong to another group.

**Related**: [005 Best scenes](../005-best-scenes/spec.md) (US4 and FR-016 whole-match textures, still open;
FR-021 "everything local", contradicted here), [004](../004-split-large-files/spec.md) (FR-001),
[001](../001-shirt-numbers/spec.md) and [002](../002-player-identity/spec.md) (source of the shirt number),
[experiment log](../../docs/texture-alignment/README.md), [README](../../README.md) (steps 6 to 9).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Every figure wears what its player looks like in the video (Priority: P1)

The coach sees each player with the shirt, shorts, sock, boot, skin and hair colours the player has in the video,
not two flat team colours; players never seen get their team's mean. It is the base: no paid service, all data
stays on the machine.

**Independent Test**: Run the video-texture step on a computed scene and open it; a scene without it shows team
colours.

**Acceptance Scenarios**:
1. **Given** a scene with poses, calibration and per-player keypoints, **When** the step runs, **Then**
   `looks.png` holds one 128 x 128 tile per player (plus one per team with two or more non-goalkeepers) and
   `meta.json` gets a `looks` entry (tile size, rectangles, player map, seen share).
2. **Given** a spot no frame showed, **When** the tile is filled, **Then** it takes the mirrored side, then
   (torso, thighs, calves) the team mean, then the player's row mean, then grey.
3. **Given** a scene without `looks`, **When** the viewer loads it, **Then** figures wear team colours.

### User Story 2 - Sharper figures through image-AI views, on a budget (Priority: P2)

The video texture is coarse (players 50 to 120 px tall). The coach starts one command that picks the best crop per
player and view, has an image AI generate straight views and lays them onto the avatars; a dry run first states
image count and cost, and nothing is generated twice.

**Independent Test**: Dry run, real run on a small scene, repeat: the repeat costs nothing and writes an identical
`looks.png`.

**Acceptance Scenarios**:
1. **Given** a scene, **When** the dry run starts, **Then** crops are chosen, image count plus estimated and upper
   cost are printed, and no image call is made.
2. **Given** a player without a crop for a view, **When** views are generated, **Then** it comes from his finished
   other views, or, if one side is missing, is mirrored from the other (free).
3. **Given** a photo without a person or confident pose, **When** it is mapped, **Then** only that player keeps
   the video texture and is listed as skipped.

### User Story 3 - Know and limit what leaves the machine (Priority: P2)

The images show minors. The coach wants to know which data goes to which service, see the cost before paying and
stop at a limit; this outranks any quality goal.

**Independent Test**: A dry run with the network blocked completes its local steps; a run with a low limit stops
and the ledger matches the reported cost.

**Acceptance Scenarios**:
1. **Given** a dry run, **When** it ends, **Then** no crop, image or API key was sent (the public model list is
   read without key).
2. **Given** spent cost at the limit, **When** the next view is due, **Then** the run stops; a restart generates
   only the rest.
3. **Given** a charged call with no usable image, **Then** its reported cost counts against the limit and is
   booked (tested).

### User Story 4 - Inspect a player and choose the model (Priority: P3)

The coach opens a single-player viewer, picks a figure and a pose frame and turns it to check texture, seams, face
and clothing; the owner compares image models in a report with automatic judgement and own star ratings.

**Independent Test**: Open the viewer for scenes with and without AI views; build a report from two models.

**Acceptance Scenarios**:
1. **Given** a scene, **When** the viewer opens, **Then** only players with poses are offered and the figure
   turns on a turntable.
2. **Given** a report served locally, **When** stars or weights change, **Then** the ranking updates and the stars
   are posted to the server, which stores them beside the report.

### Edge Cases

- Under 24 usable boot texels (`MIN_BOOT`) the foot tile is kept; an unknown shirt number keeps the print blob
  in the video texture and asks the AI for a plain back; a team missing in the team data aborts the AI step
  before any call; an answer that is no decodable image is never stored.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Each player with keypoints MUST get one tile (`TILE` 128, 8 per row) of twelve body-part
  rectangles; the angle around a part's axis counts 0 = front, +90 degrees = left, as in the viewer.
- **FR-002**: Each part MUST be shifted per frame by its offset to the detected keypoints; a frame does not
  count with fewer than 4 keypoints at `MIN_CONF` 0.5 or a median offset above `MAX_SHIFT` 10 px.
- **FR-003**: A spot counts only if it faces the camera (cosine above 0.15), is inside the image and not
  occluded in a depth buffer of all figures (`OCCLUDE` 0.06 m). Pixels within `BG_MIN` 14 of the empty pitch,
  or of its hue but darker (`SHADOW_TONE` 0.05), MUST NOT count.
- **FR-004**: The default tile is the weighted mean of all frames in two passes (second without values over
  `OUTLIER` 45 away). Optional, off by default: view texture (best frame per part and angle sector, outlier
  limit torso 400, head 110), person masks, rotation search, alignment.
- **FR-005**: Gaps MUST be filled mirror, team mean (torso, thighs, calves), row mean, grey; players not
  visible get the team tile (non-goalkeeper groups of two or more).
- **FR-006**: With a baked mesh (`avatar_bake.py`, `avatar_mesh.py`: bone matrices read from the running
  viewer) frames MUST be laid onto the viewer's own mesh; where it has no surface the cylinder model stays.
- **FR-007**: Clean-up (`looks_clean.py`, `boot_look.py`) MUST enlarge the atlas (default x4), repaint feet in
  one boot colour shared by both feet, erase the number blob only for players with a known number unless the
  print is kept, and refuse to run twice.
- **FR-008**: Per player and view (back, front, left, right) the best frame MUST be chosen from scene data
  without decoding video: facing at least `MIN_FACING` 0.8, height at least `MIN_HEIGHT` 60 px, head and feet
  in frame, at most `MAX_OVERLAP` 0.04 covered by others; margin 18 % of height; the one-command tool lowers
  the thresholds to 36 px and 0.7.
- **FR-009**: The prompt MUST be built from facts (view, shirt number from the player id if 1 or 2 digits,
  colours, sleeves, lettering); an unknown number without lettering gives a plain back.
- **FR-010**: Generation MUST run in stages: back, front (finished back as second image), views without crop
  from finished views, sides (front and back as references), missing side from the other or mirrored. Default
  model "sunburst", fallback "muse"; two attempts per model.
- **FR-011**: Results MUST be cached per player, view, model and a digest of prompt, crop and references, so a
  changed prompt regenerates only affected views. The one-command tool MUST chain all steps into a new scene.
- **FR-012**: Shirt, shorts and sock colours MUST be named from the video texture by hue and saturation; long
  black sleeves from the dark share (above 0.3, median over two or more crops) at the torso sides; the referee
  is excluded.
- **FR-013**: Back lettering MUST be read by a language model that reads only visible letters and be adopted
  only with confidence at least `MIN_CONFIDENCE` 0.7 and no `?`; otherwise the back stays plain.
- **FR-014**: A dry run MUST send nothing, and the team step MUST not call a model in it. *Met (the plan step
  may fetch the public model list).*
- **FR-015**: Network traffic MUST go only to the image-AI service (OpenRouter). *Met.* A generation call
  sends the crop, up to two earlier generated views of the player and the prompt; the comparison's judge and
  the lettering reader send crops and generated images to a language model.
- **FR-016**: The API key MUST come only from the environment, never be printed, and be sent only with paid
  calls. *Partly met: without the variable the code falls back to a git-ignored `.env` in the project folder;
  the key is not printed; a test checks that only paid calls carry it.*
- **FR-017**: The cost limit (3.0 USD AI step, 5.0 USD comparison) MUST be checked before every paid call,
  also second attempt and second model, and every charged call MUST be booked in a ledger in the output
  folder. *Partly met: the limit covers the current run only, a run can overshoot by one call, lettering
  reader and judge are not limited.*
- **FR-018**: Crops, views, ledgers and reports MUST live only in non-repository, access-restricted folders,
  checked before anything is sent. *Not met: the image-AI tools check nothing (`check_private_dir` in `tools/jersey_reader.py`
  guards only the shirt-number crops and reports); protection is the ignore rules for work folder, scene folder
  and `.env`.*
- **FR-019**: The first paid call MUST need an explicit owner decision. *Partly met: dry run and README
  warning exist, but a normal start sends at once; no consent or ADR is recorded.*
- **FR-020**: Behaviour MUST agree with 005 FR-021 ("images and movement data of minors stay exclusively
  local"). *Not met.*
- **FR-021**: Each photo is mapped via pose points (shoulders, hips, knees, ankles, crown, confident eyes or
  ear), side views map depth to image width; only pixels inside the person mask and not grass-coloured count;
  a texel takes the most frontal photo (`FRONTAL_BIAS` 0.25), photos blend only within `SEAM` 0.08. A photo
  without person or pose skips only its player.
- **FR-022**: Generated views MUST be used unchanged (no averaging, no matching to video, no purchased
  models). *Partly met: texel colours are read unchanged, but face, neck, ears, garment errors, torso gaps and
  mesh-free texels are repainted or inpainted.*
- **FR-023**: The output scene MUST carry skin colour, photos used, a sharp back patch (`backs.png`, 256 x 256
  per player) and the flag that the face comes from the model.
- **FR-024**: The comparison (`photo_ai_bench.py`) MUST send the same crops and prompt to each model, have a
  judge model rate eight criteria and weigh them with adjustable weights (stars 4, number 3, identity 2.5,
  lettering 2); the local server binds to 127.0.0.1 and stores JSON stars up to 1 MiB. *Partly met: the
  docstring says cost enters the ranking, the code only shows it.*
- **FR-025**: The viewer MUST read the tile by part, polar angle and axis position from a per-point attribute
  computed once from the rest pose and fall back to team colours.
- **FR-026**: A shirt number MUST be printed only for an entity that has one and is no placeholder, and not
  twice when the texture keeps its print; never invented.
- **FR-027**: Clothing is worn as shells by default (kit group); the per-player texture then supplies face,
  skin and hair colour; body texture and back patch show only with shells off.
- **FR-028**: Hair is one of two styles picked by a hash of the id, coloured from the top of the head close to
  the skull (`HAIR_THICKNESS` 1.2 cm). The body is a free (CC0) base model reshaped into a teenager.
- **FR-029**: The single-player viewer MUST offer players with poses, frame slider, turntable, rest pose,
  layer choice, wireframe, a close-up camera preset and a link to the play view.

### Key Entities

- **Texture atlas** (`looks.png`, `meta.json` entry `looks`, later `skin`, `fromPhoto`, `backPatch`); **baked
  mesh** (pickle); **crop and AI folders** (PNG per player and view, index with model, cost, digest; cost
  ledger as JSON lines); **team data file**.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Number position across frames of one player: spread 16, 33, 29 degrees for three players, about
  3 texels (5.6 degrees per texel); rotation search (16.0 to 13.8), alignment (16.7 to 17.0) and smoothing
  gained almost nothing; the narrow number came from the outlier filter (110 against 400). Source: experiment
  log 1 to 9.
- **SC-002**: Baked mesh: hip and shoulder within 2 cm of the joints, spine 0.389 m against 0.414 m
  (experiment 7). Held-out measurement of texture variants (`looks_eval.py`) and a seen-share target: *Not
  measured* (no results kept, no target set).
- **SC-003**: Model comparison, 6 cases x 6 models: sunburst 92.5 points (5.0 stars), nano banana 90.0, flare
  87.3, muse 86.3 (cheapest, 0.010 USD per image), flux 81.6, grok 77.8; one model blocked a child's image
  (experiments 12, 13).
- **SC-004**: Cost per close scene: 17 images 0.32 USD plus 8 repeats 0.12 (mean 0.019 per image); 18 side
  views 0.41; the four-view pass 1.18; a dry run estimated 0.56, upper limit 0.92, for 17 images (experiments
  13, 15, 20, 21).
- **SC-005**: Close scene: 18 of 19 players get four views; head, arms, legs, feet 100 % and torso 92 to 95 %
  from photos; a run from the cache gave a byte-identical `looks.png` at cost 0 (experiments 15, 21).
- **SC-006**: Back lettering: confidence 0.3 to 0.35 and 0.15 to 0.2 for the two teams, 0.05 from a stack of
  all scenes; nothing reaches the 0.7 threshold, so legible lettering is not reached at this resolution
  (experiments 16, 17).
- **SC-007**: Resemblance, sharpness and seams in the viewer: judged by eye by the owner only. *Not measured.*
  Tests: 76 of the covered helpers passed on 2026-11-28.

## Implementation map

| File | Responsibility | Tests |
|------|----------------|-------|
| `tools/veo_looks.py` | Video texture: tiles, surface, visibility, gap filling, view texture | none |
| `tools/avatar_mesh.py`, `tools/avatar_bake.py` | Viewer mesh per frame at the texels; reads mesh and bones from the viewer | none |
| `tools/looks_clean.py`, `tools/boot_look.py` | Enlarge atlas, number blob, boot colour | `tests/test_looks_clean.py`, `tests/test_boot_look.py` |
| `tools/looks_eval.py` | Held-out measurement of texture variants | none |
| `tools/photo_candidates.py` | Best crop per player and view | none |
| `tools/photo_ai.py` | Prompts, stages, cache, cost limit, mirroring | `tests/test_photo_ai.py`, `tests/test_photo_ai_cost.py` |
| `tools/photo_ai_bench.py`, `tools/bench_server.py` | Service access, call booking, comparison, judge, report, local star server | `tests/test_photo_ai_cost.py`, `tests/test_bench_server.py` |
| `tools/looks_from_photo.py` | Views onto avatar, face, neck, ears, clean-up, back patch | `tests/test_photo_eyes.py`, `tests/test_photo_ai.py` (helpers) |
| `tools/looks_ki.py` | One command per scene | none |
| `tools/team_detect.py`, `tools/team_text.py` | Team colours, sleeves, lettering reading, rectified back area | `tests/test_photo_ai.py` (colour names only) |
| `web/looks.js` | Tile, back patch, skin, hair colour, outfit | none |
| `web/avatar.js`, `web/avatar-body.js`, `web/avatar-look.js` | Body on joints, reshape, hair, texture coordinates, shader, bake hook | none |
| `web/spieler.html`, `web/spieler.js` | Single-player viewer | none |
| `web/profile.js` | Player ratings and physics, not appearance (play group) | none |

## Known gaps and deviations

1. **Contradiction with 005 FR-021 and README.** Crops of minors, faces included, go to a third-party image
   service; generated views go again as references; judge and lettering reader receive crops too. 005 FR-021
   and the README sentence "no image leaves the machine" (shirt-number section) are unamended; only the
   image-AI paragraph says "decide deliberately". No ADR, no recorded consent; the local-model alternative is
   on the roadmap, not built.
2. **No private-directory or content check.** Any folder is accepted. Crops have an 18 % margin and tolerate
   0.04 overlap, so other players can be partly inside. No provider data-retention option is set.
3. **Cost control is per run; key from `.env` too.** The limit is checked against the spend so far (overshoot
   by one call, up to about 0.054 USD), the plan estimate is not enforced, `tools/team_detect.py` calls a
   model per team without limit or ledger, and `load_env` in `tools/photo_ai_bench.py` falls back to `.env`.
4. **Not fully "unchanged".** `tools/looks_from_photo.py` repaints face (skin median, lips), neck, mesh ears,
   garment errors, bare knees and inpaints torso gaps and mesh-free texels; added deliberately (experiments 22
   to 30) against "AI images unchanged".
5. **Generated number unverified.** For ids from 1000 the model printed numbers despite the prompt (experiment
   13); the prompt was tightened, results are never read back. Test teams only print a note. The back patch
   shows what the model drew.
6. **Default view hides torso work.** With shells on (default), per-player torso, shorts and back-patch
   textures (experiments 29, 30) are covered by the team kit.
7. **Comparison tool.** The report restores stars only from browser storage, so the stars file is write-only;
   cost is shown, not weighed; the judge was "very lenient" (experiment 12).
8. **Not built:** whole-match textures (005 US4, tasks T025 to T027), legible lettering, likeness.
9. **Tests and size.** None for video texture, mesh, bake, crop choice, one-command tool, team text,
   `looks_eval` or any viewer file; `looks_from_photo.main` untested end to end. `tools/veo_looks.py` (791
   lines) and `tools/looks_from_photo.py` (735) break the 500-line rule of 004 FR-001;
   `tools/photo_ai_bench.py` has 494.
10. **Dead code, stale names, one body model.** `tools/boot_look.py` names a missing `jersey_decal.py`;
    `fill_holes_median` and an `if False` branch are dead; metre constants fit the current reshaped mesh and
    nothing detects a stale bake; data values (`hinten`, `vorn`) are German.

## Assumptions

- Scenes already have poses, calibration, keypoints and ids carrying the shirt number; scene folders are not
  checked in. The owner accepts for now that crops go to the image service; generated views are plausible, not
  likenesses.

## Open questions

1. Is sending crops of minors permitted by club and guardians, and how is it recorded?
2. Should 005 FR-021 allow this opt-in step with safeguards, or should a local model replace it?
3. Should the default viewer show per-player AI torso textures instead of team shells?
