---

description: "Task list for feature 019: photorealistic, measurable reconstruction of the videos"
---

# Tasks: Photorealistic, Measurable Reconstruction of the Videos

**Input**: Design documents from `specs/019-photoreal-recreation/` (spec.md, plan.md, research.md, data-model.md, contracts/, quickstart.md)

**Tests**: required (FR-020: every behaviour change has tests, in their own files). Python: `unittest` in `tests/test_*.py`; viewer: Vitest
next to the module (`*.test.ts`).

**Organization**: by user story (spec.md). Order of work (research R16, plan "Phases"): measurement (US1) → owner gate on the SC-003
targets → appearance (US2) → light and material (US3) → faces (US4) → origins page (US5). The origin data model (US5 core) is
foundational because every later tool records origins.

**Rules for every task**: worktree `../matchspace.worktrees/019-photoreal-recreation`, Conventional Commits, no agent attribution; English
code, docs, file names and data values; UI texts via `web/i18n/locales/{de,en}.json`; reports, crops, debug images and anything showing
minors stay under `web/data/<scene>/fidelity/` or `data/work/` and never go into git; only numbers go into `checks.md`; no Veo data or
match metadata; image-AI pictures (kit sheets, AI views, AI faces) are never recoloured; files ≤ 500 lines; query graphify before each new
module (plan, constitution check).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on an unfinished task)
- **[Story]**: US1 … US5 (spec.md)

---

## Phase 1: Setup

**Purpose**: a worktree that can render and measure the demo scene.

- [x] T001 Link the main checkout's git-ignored data into the worktree (`models` → main `models/`, `web/models` → main `web/models/`, `web/data` → main `web/data/`), as for feature 018; verify `ls web/data/veo-szene-nah-ki/meta.json models/yolo11x-seg.pt`
- [x] T002 Create `specs/019-photoreal-recreation/checks.md` with sections: test scene and inputs (`W=data/work/veo-2026-11-01`, camera, clip `data/raw/veo/2026-11-01/scenes/nah_1466.mp4`, detections `$W/nah/nah.det.json`), baseline, per-phase runs, owner decisions (plan "Owner decisions needed" 1–6, all open)
- [x] T003 [P] Add the empty i18n namespaces `fidelity`, `squad.origins`, `squad.face`, `scene.quality` to `web/i18n/locales/de.json` and `web/i18n/locales/en.json` (keys filled by the tasks that use them)

---

## Phase 2: Foundational (blocking prerequisites)

**Purpose**: render camera from the video lens, the viewer's fidelity hook and the origin data model. US1–US4 all need the camera and the
hook (report, calibration, grade fit); every tool from US2 on records origins.

**⚠️ CRITICAL**: no user story work before this phase is complete.

### Render camera (research R1)

- [x] T004 [P] Tests in `tests/test_fidelity_camera.py`: with a synthetic `veo_camera`-style camera (pinhole plus rational distortion, a kink row), a ray through any region pixel lands on the render pixel of its projected world point within 0.1 px; the render camera has no roll against the lens' up; the frustum covers the region's border rays plus 2 %; the render size is 1.25 × the region's lens pixels; `to_three` maps pitch (x length, y width, z up) to Three (x, y up, z −width)
- [x] T005 Implement `tools/fidelity_camera.py` (< 250 lines): `region_view(cam, lens, box, scale=1.25) -> RenderView` (position, quaternion, off-axis frustum at `near`, width, height), `remap_tables(cam, lens, box, view)` for `cv2.remap` (per region pixel `veo_camera.rays` → render pixel), `to_three(points)`; reuse `veo_camera.rays/project` and `scene_reference.region`; pure, no I/O

### Fidelity hook in the viewer (contracts/viewer.md)

- [x] T006 [P] Tests in `web/app/lib/scene/id-pass.test.ts`: region of a mesh by name (`Body` → skin, `Hair_*`/`Eyebrows` → hair, `Garment_shirt*` → shirt, `Garment_shorts` → shorts, `Garment_socks` → socks, `Garment_boots` → boots, rest → other); colour `r` = entity slot + 1 (ball = 255), `g` = region code, `b` = 0; legend round trip; materials restored after the pass; alpha test and the body's `cover` discard kept on the clone
- [x] T007 Implement `web/app/lib/scene/id-pass.ts`: flat unlit clone materials with the colour output replaced, legend (`entities`, `regions`), apply/restore; `RegionName = 'other' | 'skin' | 'hair' | 'shirt' | 'shorts' | 'socks' | 'boots'`
- [x] T008 [P] Tests in `web/app/lib/scene/fidelity-hook.test.ts`: `setView` sets position, quaternion, off-axis frustum and size (device pixel ratio 1); `shift(dx, dy)` moves players but not the ball, in pitch metres; `capture` of `ids`/`solo` decodes back to the legend; fidelity mode switches (paused, controls off, follow blending and trail off, ball spin reset per frame)
- [x] T009 Implement `web/app/lib/scene/fidelity-hook.ts`: `window.__fidelity = { frames, legend, setView, shift, setFrame, capture }` per contracts/viewer.md; `ids`/`solo` drawn into a non-multisampled RGBA8 target without post-processing, tone mapping, fog or colour-space conversion, background `0,0,0`, returned as base64; `background` = beauty with players and ball hidden; `setFrame` resolves only when poses of exactly that frame are sampled, every figure exists and its face texture is loaded; shadow camera fitted to the ground centre of the view
- [x] T010 Wire the hook into the match page: `fidelity=1` in `web/app/lib/query.ts` (+ `web/app/lib/query.test.ts`), deterministic fidelity mode in `web/app/lib/scene/match-scene.ts` (ball spin reset from `createBallRoller`, no trail, no follow blending), installation and removal in `web/app/pages/index.vue`; without `fidelity=1` nothing changes (test)
- [x] T011 Check in a headless run (`tools/viewer_shot.py` helpers) that an `ids` render of the squad layout keeps the hair cards' alpha test and the body's `cover` discard of every garment variant exactly (plan "Not verified while planning"); record the result in `checks.md`

### Origin data model (US5 core, research R15)

- [x] T012 [P] Tests in `tests/test_provenance.py`: `ATTRIBUTES` = `height, proportions, girth, hairStyle, hairColour, skin, shirt, shorts, socks, sleeves, baseLayer, gloves, boots, number, numberPrint, lettering, faceSkin, faceShape, hairline, faceDetail`; `SCENE_ATTRIBUTES` = `light, pitch`; `ORIGINS = ("measured", "image-ai", "default")`; `record` rejects an unknown attribute (`ValueError`) and an unknown origin; the TS list in `web/app/lib/scene/provenance.ts` equals the Python list (test reads the TS file)
- [x] T013 Implement `tools/provenance.py` helper API: `ATTRIBUTES`, `SCENE_ATTRIBUTES`, `ORIGINS`, `record(meta, player, attribute, origin, source)` writing `looks.origin = { version: 1, players: {…}, scene: {…} }` (data-model "Attribute origin")
- [x] T014 [P] Implement `web/app/lib/scene/provenance.ts` (+ `provenance.test.ts`): `ATTRIBUTES`, origins per figure from `meta.looks.origin` (a missing entry = `default` with source `unrecorded`, never silently measured), scene shares that add up to 100 % by construction

**Checkpoint**: camera, hook and origin model are tested; user stories can start.

---

## Phase 3: User Story 1 - A number for "how close to the video" (Priority: P1) 🎯 MVP

**Goal**: one command gives a stored, repeatable fidelity report per scene (players, ball, pitch, shadows), compared with the previous run
or the baseline, and an owner page with video | render | difference.

**Independent Test**: quickstart 1–4: baseline under 10 min; second run identical except `run`; `--shift 1,0` raises the position mean by
about 1 m and names moments; `/fidelity` shows the strips.

### Tests for User Story 1

- [x] T015 [P] [US1] Tests in `tests/test_fidelity_measure.py` for the pure measures: `decode_ids` round trip with the legend; `silhouettes`; `base_point` (column mean of the lowest 6 % of rows at the lowest row); `position_error` split across/along the viewing ray; `iou`; `ciede2000` against the Sharma–Wu–Dalal (2005) reference pairs to 1e-4; `region_colours` (σ 1.0 px smoothing, rendered region eroded by 1 px ∩ video mask, < 12 px → `small`/None); `pitch_stats` (ΔE, contrast ratio, stripe correlation); `ball_error` in px and m, `notDetected`
- [x] T016 [P] [US1] Tests in `tests/test_fidelity_measure_status.py`: `measurable` reasons `cutOff`, `occluded` (solo visible share < 0.8 or another mask covers > 0.25 of the keypoint box), `noMask`, `noPose`, `camera`; a `notMeasurable` entry has no measures and never enters a mean; `assign_masks` uses keypoints with confidence ≥ 0.5 only, ties by overlap with the keypoint hull, never the render
- [x] T017 [P] [US1] Tests in `tests/test_fidelity_measure_scores.py`: `noise_floor` (median of twin values), `tolerances` (item = P90 of twin values, mean = 2 · sd / √n), `scores` (`100 · floor / max(floor, value)` for errors, `100 · min(1, value / floor)` for overlap, scene score = mean), `compare_reports` (change per measure, worse beyond the mean tolerance in the bad direction, `largestDrop = { frame, id, measure, change }` or null; the `run` block ignored)
- [x] T018 [P] [US1] Tests in `tests/test_fidelity_report.py`: moments (default 10 at `round((k + 0.5) · frames / 10)`, `--moments`, `--every`, frames unique, sorted, inside the scene, twin in the clip); video frame `round(f · videoFps / sceneFps)` and twin; `inputs.json` stored and reused (argument overrides); `--set-baseline` refuses an existing baseline without `--force`; `--shift` writes only to `fidelity/trial/`; history move; numbers rounded to 4 decimals; exit codes of contracts/cli.md
- [x] T019 [P] [US1] Tests in `web/app/lib/fidelity/report.test.ts`: `parseFidelityReport` validates and never trusts the file (missing or wrong fields → error), worst-first ordering of players per moment, change labels with tolerance

### Implementation for User Story 1

- [x] T020 [US1] Implement `tools/fidelity_measure.py` and `tools/fidelity_scores.py` (split from the start): all functions of T015–T017; CIEDE2000 in numpy (no scikit-image)
- [x] T021 [US1] Implement the video side in `tools/fidelity_report.py`: region crops of the moment and twin frames, YOLO person masks via `person_masks.segmenter()` (CPU, `imgsz` 1280), assignment, base points, region pixels, pitch statistics; cache in `fidelity/video.npz` keyed by a fingerprint of clip, detections, model file and moments
- [x] T022 [US1] Implement the render side in `tools/fidelity_report.py`: serve the built viewer with `viewer_shot`'s `serve`, `browser_options`, `viewer_url`, `state_problem`, `require_build`; open `/?match=SCENE&ui=0&labels=0&trail=0&fidelity=1&quality=…`; per moment `setView` (from `fidelity_camera.region_view`), `setFrame`, beauty screenshot, `ids`, `background`, `solo` for overlapping players; resample into the lens geometry with `remap_tables`
- [x] T023 [US1] Implement the camera self-check in `tools/fidelity_report.py`: rendered pitch lines of the `background` pass against the video's lines in the region (tracer as `veo_camera.trace`); above 1.5 px median exit 1 with "render camera does not match the video"; write `cameraCheck.lineMedianPx`
- [x] T024 [US1] Implement report assembly in `tools/fidelity_report.py`: header (`version`, `scene`, `inputs` fingerprints, `settings`), `noiseFloor`, `tolerances`, `summary` (per measure mean/median/n, colour per region and `all`, ball, pitch, shadows, `score`, counts incl. `uncertain`, `numberUnread`, origin shares from `looks.origin`), `moments`, `notMeasurable`, `comparison` (`--against previous|baseline`), `run`; atomic writes (`tools/atomic_write.py`); `report.json`, `history/<stamp>.json`, `baseline.json`, `moments.json`, `inputs.json`; the circularity note (research R3)
- [x] T025 [US1] Implement crops in `tools/fidelity_report.py`: `crops/<frame>/<id>.png` (video | render | ΔE00 heat map with render outline cyan and video mask outline magenta, 160 px high) and `crops/<frame>/region.jpg` (video and beauty side by side); console summary per measure with change and tolerance, worse list, largest drop, run time
- [x] T026 [US1] Implement `--shift DX,DY` (trial through `__fidelity.shift`, output only `fidelity/trial/report.json`, compared with the latest real report)
- [x] T027 [P] [US1] Implement `web/app/lib/fidelity/report.ts` (`parseFidelityReport`, ordering, change labels) to pass T019
- [x] T028 [US1] Implement the page `web/app/pages/fidelity.vue` with `web/app/components/fidelity/FidelitySummary.vue` and `FidelityMoment.vue`: query `match`, `run` (`latest`/`baseline`/stamp), `moment`, `player` (`parseFidelityQuery` in `web/app/lib/query.ts` + test); summary with changes and tolerances (worse marked), score, origin shares; moments strip; players worst first with strip and numbers; not-measurable with reason; standing circularity note; empty state naming the command; load errors as `toast.error`; texts `fidelity.*` in de and en; add `/fidelity` to the prerender list in `web/nuxt.config.ts`
- [x] T029 [US1] Run quickstart 1 (baseline with `--set-baseline`) on `veo-szene-nah-ki`; record run time, camera check, per measure mean/n/floor/tolerance and not-measurable counts by reason in `checks.md` (SC-001)
- [x] T030 [US1] Run quickstart 2 (repeatability: reports equal except `run` and `comparison`) and 3 (`--shift 1,0`: position mean up by ~1 m, overlap down, `worse` lists `positionM` and `iou`, `largestDrop` set, report/history/baseline untouched); record in `checks.md` (FR-004, SC-002)
- [x] T031 [US1] Check `/fidelity?match=veo-szene-nah-ki` with `tools/viewer_shot.py --page fidelity` (image under `data/work/`), then ask the owner to look (quickstart 4, FR-006)
- [x] T032 [US1] **Owner gate**: present the baseline summary and ask the owner to confirm or correct the SC-003 targets (−30 % colour difference, +15 points overlap) and decision 6 (moments: 10 evenly spread or their own 10); record the answers in `checks.md` and, if targets change, in `spec.md` SC-003. US2–US4 start only after this
- [x] T032a [US1] One comparison region per lens that shows the scene (`scene_reference.regions`, `fidelity_moment.merge`, tests in `tests/test_fidelity_regions.py`, `report-regions.test.ts`); baseline taken again with both lenses (the left-only one left out six players)

**Checkpoint**: the baseline exists and the owner has confirmed the targets.

---

## Phase 4: User Story 2 - Each figure looks like its player (Priority: P1)

**Goal**: build, skin, hair, boots, number print and clean kit per player from the video (and image-AI views where the video has too
little), each with its origin.

**Independent Test**: squad page against the video crops; report `--against baseline` shows the colour difference per player dropping;
close-ups at device scale 3 show clean shirts and collars (SC-004, after `kit-collar-and-patches` is merged).

**Dependencies**: T032 (gate). PR #47 `kit-collar-and-patches` (collar rib, blotchy shirts; `kit_sheet.py`, `garments.js`) and PR #46
`penetration-check` (FR-011 gate) must be on `main` before T046–T048; rebase this branch onto `main` first.

### Tests for User Story 2

- [x] T033 [P] [US2] Tests in `tests/test_body_girth.py`: front frames (|cos yaw| > 0.8) give mask widths at chest, waist, mid-thigh; side frames (|sin yaw| > 0.8) give chest depth; widths in metres via `appearance.metres_per_pixel`, divided by shoulder-to-hip length; median per player relative to the median of all players; split-half disagreement → `average` and origin default; < 15 frames → image-AI views only with `--ai-dir` (origin image-ai), else default with reason; classes `slim | average | broad`
- [x] T034 [P] [US2] Tests in `tests/test_team_text_number.py`: on synthetic aligned backs with a printed blob, `--number` finds colour (median of pixels far from the fabric colour), centre and height as shares of the back box; no blob → nothing written (origin default)
- [x] T035 [P] [US2] Tests in `web/app/lib/scene/number-print.test.ts`: size, centre and colour from `looks.kit.teams.<team>.number`; missing → today's constants (centre 0.46, height 0.34, luminance rule)
- [x] T036 [P] [US2] Tests in `tests/test_looks_calibrate.py`: the tint is multiplied by the median video/render ratio in linear RGB per round; report moments ±2 frames are never used; < 8 measurable frames keeps the old value and origin; kit sheets, AI views and AI faces are never touched
- [x] T037 [P] [US2] Tests in `tests/test_kit_sheet_check.py`: `--check` flags a garment area with blotches (local lightness spread inside the dominant colour) and specks (small connected outliers), passes a flat area, exit 1 on failure; the new prompt line changes the cache checksum, existing sheets stay valid until `--redo`
- [x] T038 [P] [US2] Tests in `web/app/lib/scene/presets.test.ts`: `presetFor` takes `entities[].figure` before `teams.<team>.figure`; the viewer loads only the presets a scene uses

### Implementation for User Story 2

- [x] T039 [P] [US2] Implement `tools/body_girth.py` (< 300 lines) per contracts/cli.md: writes `entities[].build.girth`, `build.girthClass`, `build.girthFrames = { front, side }`, `entities[].figure` when the class preset is built (otherwise a warning naming `python tools/template_build.py <preset>`), origin `girth` via `provenance.record`; `--debug` only under `data/work/`
- [x] T040 [US2] Add the girth classes to `tools/template_presets.json` (MakeHuman `weight`/`muscle` macros, e.g. `youth-14-male-slim`, `youth-14-male-broad` next to each default preset) and build only the classes the demo scene uses with `tools/template_build.py` (local, ~7 MB each; owner decision 4)
- [x] T041 [US2] Per-player preset in `web/app/lib/scene/presets.ts` (`presetFor`) and its use in `web/app/lib/scene/template.ts` without new responsibilities in `template.ts`; squad page shows the girth class
- [x] T041a [US2] `tools/keeper_role.py` (tests in `tests/test_keeper_role.py`): a player whose shirt in the video is far from every team's colour gets `entities[].kit` (measured shirt, shorts, socks) and, on the pitch, `role: goalkeeper`; a goalkeeper role beside the pitch is removed; a goalkeeper's `team` is the team defending their goal (nearest outfield player, `tests/test_keeper_team.py`); `looks.js` dresses them in these colours (`looks-own-kit.test.ts`)
- [x] T042 [P] [US2] Extend `tools/team_text.py` with `--number` (+ `--scene` folders): writes `looks.kit.teams.<team>.number = { colour, centre, height, frames, source: "video" }` and origin `numberPrint`
- [x] T043 [US2] Implement `web/app/lib/scene/number-print.ts` and call it from `kitFor` in `web/app/lib/scene/looks.js` instead of the three constants (module stays JavaScript, not restyled)
- [x] T044 [US2] Implement `tools/looks_calibrate.py` (< 250 lines; built 307 with the keypoint video side and the plausibility check) per contracts/cli.md: render through the fidelity hook on non-report frames, measure region colours with `fidelity_measure.region_colours`, two rounds; writes `looks.skin`, `looks.hair.<p>.colour`, `looks.kit.players.<p>.boots` and their origins; the report states which frames were used for calibration
- [x] T045 [P] [US2] Extend `tools/kit_sheet.py`: `--check SHEET.png` (flatness and specks per garment area, exit 1 on failure) and the prompt line asking for a flat, evenly lit garment without folds, shading or labels; record origins `shirt`, `shorts`, `socks`, `sleeves` as image-ai (`kit-sheet`)
- [x] T046 [US2] (2026-12-02: both team sheets pass the check, no team wears a long-sleeved shirt (the own team's black sleeves are a base layer): no paid call needed, decision 5 moot) After PR #47 and #46 are merged: rebase onto `main`, run `kit_sheet.py --check` on every team sheet of the demo scene; for failing sheets and for a team in long sleeves show the plan and cost with `--dry-run` and ask the owner (decision 5) before any paid call
- [ ] T047 [US2] SC-004 close-ups: `tools/viewer_shot.py … --page player --scale 3` front and back of all 20 figures (images under `data/work/closeups/`), penetration check of the `penetration-check` work (FR-011); owner check on the squad page
- [ ] T048 [US2] Run `fidelity_report.py --against baseline`; record colour difference per region and player, overlap and worse list in `checks.md`; if kit colours stay far off under any plausible light, ask the owner decision 2 (marked per-team correction, regeneration with measured colours, or accept the gap)

**Checkpoint**: figures carry build, tints and number print from the video; colour difference vs baseline recorded.

---

## Phase 5: User Story 3 - Light and material like the video (Priority: P2)

**Goal**: light estimated from the video (or "diffuse, default" when overcast), grade, skin and fabric shading, quality levels for the
frame rate.

**Independent Test**: report `--against baseline`: pitch ΔE and contrast within tolerance, shadow measures; owner compares
`crops/<frame>/region.jpg`; frame time on the owner's laptop at `quality=standard` ≤ 33 ms.

### Tests for User Story 3

- [x] T049 [P] [US3] Tests in `tests/test_light_estimate.py`: synthetic ground with a shadow of known azimuth and length gives azimuth, elevation (tan e = h / L) and penumbra; sky share from contrast (A / (A + S · sin e) = c); fewer than 20 player frames with a shadow → `source: default`, `sun: null`, reason "no shadows found: overcast", no invented direction; validation (azimuth in [0, 360), elevation in (0, 90), shares in [0, 1]); grade fit only when the pitch ΔE after normalisation is above its tolerance
- [x] T050 [P] [US3] (done as `lighting-light.test.ts`; a block without a measured sun keeps today's lighting, which already is the overcast one) Tests in `web/app/lib/scene/lighting.test.ts` and `web/app/lib/scene/meta.test.ts`: valid `meta.light` sets sun direction from azimuth/elevation, colours, intensities, `shadow.intensity`, PCF radius from the penumbra; missing or invalid block → today's lighting, reported as default
- [x] T051 [P] [US3] (done as `postfx-grade.test.ts`; fx=0 has no post-processing and so no grade) Tests in `web/app/lib/scene/postfx.test.ts`: colour-grade pass after the OutputPass when `grade` is set, never at `quality=low`
- [x] T052 [P] [US3] (creases are T058; physical materials follow fx as before) Tests in `web/app/lib/scene/quality.test.ts` and `web/app/lib/query.test.ts`: `parseQuality` (`high | standard | low`, default `standard`, `fx=0` = `low`, `fx=1` = `high`); level → GTAO resolution, MSAA, SMAA, shadow map 4096/2048/1024, physical materials, creases (research R13)
- [x] T053 [P] [US3] Tests in `web/app/lib/scene/creases.test.ts`: crease weight near elbows, shoulders, hips and trunk computed once per preset from the rest pose; bend uniforms from the pose driver; crease bands perpendicular to the limb; zero bend → no crease

### Implementation for User Story 3

- [x] T054 [US3] Implement `tools/light_estimate.py` (< 350 lines) per contracts/cli.md and research R11: player shadows around the foot points against `background.png`, goal shadow cross-check, softness, sky share, normalisation, `--fit-grade` through the fidelity hook; writes `meta.light` (data-model "Light estimate") and origin `scene.light`; `--debug DIR` only inside `data/work/`
- [x] T055 [US3] Read `meta.light` in `web/app/lib/scene/meta.ts` (`parseMeta` validation) and `web/app/lib/scene/lighting.ts` (`createLighting`, `Lighting.grade`); add the grade pass to `web/app/lib/scene/postfx.ts`
- [x] T056 [US3] Implement `web/app/lib/scene/quality.ts` and the `quality` parameter on `/`, `/player`, `/squad`, `/compare`, `/play` (`parseQuality` in `web/app/lib/query.ts`, `postfxOptions` takes the level); standing hint `scene.quality.slow` after two 5 s windows above 33 ms (not a toast); texts in de and en
- [x] T057 [P] [US3] Skin normal and roughness maps in the template build `tools/template_blender.py` (017 T020: normal from the high-pass of the diffuse plus a tiled pore pattern, roughness by UV region); rebuild the presets in use
- [x] T058 [US3] Implement `web/app/lib/scene/creases.ts` and attach it to the garments (bend uniforms from `pose-driver.ts`); boots get a low-roughness upper; keep `fabric.ts` knit and `sheen`
- [x] T059 [US3] Check the turf-noise detail of `stadium.js` against the pitch measures (its contrast must not exceed the video's); adjust only if the report says so
- [ ] T060 [US3] Run `light_estimate.py` (and `--fit-grade`) on the demo scene, then `fidelity_report.py --against baseline`; record light source/reason, pitch and shadow measures and frame times (llvmpipe, relative only) in `checks.md`; ask the owner to compare `region.jpg` and to measure the frame time on his laptop (quickstart 9, SC-008, also 017 T043)

**Checkpoint**: light and materials measured against the baseline; quality levels in place.

---

## Phase 6: User Story 4 - Faces as close as the video allows (Priority: P2)

**Goal**: a video-only face layer (skin, shape, hairline from the video) that can be switched against the image-AI detail; neutral face
for unreadable faces.

**Independent Test**: `/squad?match=veo-szene-nah-ki&face=video` and `&face=ai`; with `video` no image-AI face texture is requested;
unreadable faces neutral in the measured tone, marked default (SC-007).

### Tests for User Story 4

- [x] T061 [P] [US4] Tests in `tests/test_face_video.py`: frames with nose direction against the viewing ray < 45° and head ≥ 12 px wide; skin = median Lab of the lower two thirds of the head without hair; shape = head width/height; hairline = share from the crown; split halves that disagree beyond their noise → value `null`; no usable face → `source: default` with reason
- [x] T062 [P] [US4] (done as `face-standard.test.ts`, `query-face.test.ts`; after owner decision 3 the head is not scaled across: the standard face is chosen by head shape; the hairline is not moved: measurable for few players) Tests in `web/app/lib/scene/face.test.ts` and `web/app/lib/query.test.ts`: `face=ai|video` (default `ai`); with `video` no image-AI face texture is loaded, skin tinted with the video skin, head scaled across by the shape (±6 % at most), hair moved by the hairline (±1 cm at most); unreadable face → template face in the measured skin (or the team's median skin)

### Implementation for User Story 4

- [x] T063 [US4] Implement `tools/face_video.py` (< 300 lines) per contracts/cli.md: writes `looks.faceVideo.<player> = { skin, shape, hairline, frames, source, reason }` and origins `faceSkin`, `faceShape`, `hairline`
- [x] T064 [US4] Face layers in `web/app/lib/scene/face.ts` and their use in `web/app/lib/scene/template.ts` (no new responsibility in `template.ts`), `face` passed through `useSceneAssets` so `/`, `/player` and `/squad` show the same layer
- [x] T065 [US4] Switch "image-AI face detail" in `web/app/components/squad/SquadBar.vue` (`squad.face` in de and en), query `face` on `/squad`
- [x] T066a [US4] Standard faces (owner decision 3, FR-016): research which CC0 template assets vary a face (MakeHuman face modifiers, its eyebrow and eye assets; nothing purchased, nothing modelled on a real person), then build at least six standard faces with `tools/template_build.py` (`tools/template_presets.json` lists them); `tools/face_standard.py` picks per player the nearest standard face by measured head shape (`looks.faceVideo`, else the team's median; skin tone only tints, never chooses features) and writes `looks.faceStandard.<player>` and origin `faceDetail: default, standard-face`; tests in `tests/test_face_standard.py`
- [x] T066b [US4] (the gate lives in `face_standard.py` and `looks.js`; `face_atlas.py` keeps making the image-AI faces so a later video can unlock them) Gate for individual faces (FR-016a): `tools/face_atlas.py` (and the viewer) use the image-AI face only when `looks.faceVideo.<player>` has at least six frontal frames; otherwise the standard face, with the reason shown on the squad page; tests in `tests/test_face_gate.py` and `web/app/lib/scene/face.test.ts`
- [ ] T066 [US4] Run `face_video.py` and `face_standard.py` on the demo scene, check both layers with `viewer_shot.py --page squad` (images under `data/work/`), record in `checks.md` (SC-007)

**Checkpoint**: both face layers work; invented detail can be hidden.

---

## Phase 7: User Story 5 - See what is measured and what is invented (Priority: P3)

**Goal**: every visible attribute of every figure shows its origin on the squad page, with scene shares that add up to 100 %.

**Independent Test**: `provenance.py --derive` and `--summary` on the demo scene; `/squad?…&origins=1` shows the same shares and, per
figure, each attribute with its origin (SC-006).

### Tests for User Story 5

- [x] T067 [P] [US5] Tests in `tests/test_provenance_derive.py`: `--derive` rules from existing fields (hair `source`, face `source`, `looks.fromPhoto`, `kit.players` null, entity `label`, build); never overwrites an entry a tool recorded; `--dry-run` writes nothing; `--summary` shares add up to 100 % and list `default`/`unrecorded`

### Implementation for User Story 5

- [x] T068 [US5] Implement `tools/provenance.py --derive [--dry-run]` and `--summary`
- [x] T069 [US5] Implement the origins sheet `web/app/components/squad/SquadOrigins.vue` (`ShadcnSheet`): scene summary, figure select (`UiSelect`), attributes with value (height in m, girth class, colour swatches) and origin badge, `default`/`unrecorded` shown as such; button in `SquadBar.vue`; query `origins=1`; texts `squad.origins.*` in de and en
- [x] T070 [US5] Run `--derive` and `--summary` on the demo scene, open `/squad?match=veo-szene-nah-ki&origins=1` (screenshot under `data/work/`), check that the report's `summary.origins` equals the page's shares; record in `checks.md`

**Checkpoint**: all user stories work on their own.

---

## Phase 8: Polish & Cross-Cutting Concerns

- [x] T071 [P] Docs: `README.md` (fidelity report, provenance, girth, light, faces tools) and `web/README.md` (`/fidelity`, `window.__fidelity`, `quality`, `face`, `origins`, `meta.light`, frozen interfaces `createLighting`, `postfxOptions`, query parsers)
- [x] T072 Other scenes untuned (FR-019, quickstart 11): run `fidelity_report.py` on `veo-szene-wurf-foto` (and `veo-szene-722` if its inputs exist); record numbers only
- [x] T073 Final report `--against baseline` on the demo scene; SC-003 against the confirmed targets; all numbers in `checks.md`
- [ ] T074 Owner acceptance: SC-005 (10 moments rated on `/fidelity`), SC-004 close-ups, SC-007, SC-008 on the laptop, SC-009 on the squad page and in the demo scene
- [x] T075 Full checks: `.venv/bin/python -m unittest discover -s tests -t .`, `nix develop --command pnpm -C web typecheck`, `lint`, `test`; rebase onto `main`
- [ ] T076 PR to `main` (push and PR with the haexor token, rebase merge, no attribution); the PR text holds numbers only, no images of players

---

## Dependencies & Execution Order

- **Setup (T001–T003)** → **Foundational (T004–T014)** → **US1 (T015–T032)** → owner gate T032 → **US2, US3, US4** → **US5 UI** → **Polish**.
- **US1** depends only on the foundational camera and hook (T005, T009, T010) and the origin model for `summary.origins` (T013, T014).
- **US2** depends on T032; T046–T047 additionally on PR #47 and #46 being merged.
- **US3** depends on T032 (baseline) and T009 (hook for `--fit-grade`); independent of US2 except that the final light judgement is fairer on
  US2's figures.
- **US4** depends on T032; `face.ts`/`template.ts` changes come after US2's `template.ts` change (T041) — same figure code, sequential.
- **US5 UI** (T067–T070) depends on the origin model (T012–T014) and is most useful after US2–US4 have recorded their origins.
- Measurements against the baseline (T048, T060, T066, T073) run one after another so that every change can be attributed.

### Within each story

Tests first (they fail), then the module, then the run on the demo scene and its numbers in `checks.md`.

## Parallel Opportunities

- Foundational: T004 ∥ T006 ∥ T008 ∥ T012 (tests, different files); T005 ∥ T007 ∥ T014.
- US1 tests T015–T019 in parallel; T027 (report parser) ∥ T020–T026 (Python).
- After T032: `body_girth` (T033, T039) ∥ `team_text --number` (T034, T042) ∥ `kit_sheet --check` (T037, T045) ∥ `light_estimate`
  (T049, T054) ∥ `quality.ts` (T052, T056) ∥ `face_video` (T061, T063) — disjoint files (plan "Parallel work").

### Parallel example: User Story 1

```text
T015 tests/test_fidelity_measure.py
T016 tests/test_fidelity_measure_status.py
T017 tests/test_fidelity_measure_scores.py
T018 tests/test_fidelity_report.py
T019 web/app/lib/fidelity/report.test.ts
```

### Parallel example: after the owner gate

```text
T039 tools/body_girth.py
T042 tools/team_text.py --number
T054 tools/light_estimate.py
T063 tools/face_video.py
```

## Implementation Strategy

### MVP first (User Story 1)

1. Phases 1–2 (setup, camera, hook, origin model).
2. Phase 3: report, baseline, repeatability, 1 m shift, `/fidelity`.
3. **Stop**: owner looks at the baseline and confirms the SC-003 targets (T032). This alone already makes every later change measurable.

### Incremental delivery

US2 (figures) → report vs baseline → US3 (light, material, quality) → report → US4 (faces) → US5 (origins page) → final report and
acceptance. Each step ends with numbers in `checks.md` and the owner's look; the report never blocks a change on its own.

## Notes

- Owner decisions still open (plan): 1 SC-003 targets (T032), 2 kit colour correction (T048), 3 video-only face (T066), 4 three girth
  classes (T040), 5 paid kit-sheet regeneration (T046), 6 choice of the 10 moments (T032).
- Stop at the success criteria (do not over-optimise one camera); other scenes untuned.
