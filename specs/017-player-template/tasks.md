# Tasks: Player Template Figure and Squad Page

**Input**: Design documents from `specs/017-player-template/` (spec, plan, research, data-model, contracts, quickstart)
**Tests**: required (FR-018: every behaviour change with tests in their own files; image checks with `tools/viewer_shot.py`)
**Paths**: repository-relative; work happens in the worktree `../matchspace.worktrees/017-player-template`. Scene data
(`web/data`) and the legacy model (`web/models/player/player.glb`) come from the main checkout through a link folder
for screenshots (see project memory on `viewer_shot.serve`).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on unfinished tasks)
- **[Story]**: user story of spec.md (US1 to US6)

---

## Phase 1: Setup

- [x] T001 Add `data/work/template/` to the ignore rules if `data/work/` is not ignored already, in `.gitignore` (already ignored)
- [x] T002 [P] Add a link-folder helper for worktree screenshots (worktree build + main-checkout `web/data` and `web/models`) as option `--web DIR` of `tools/viewer_shot.py`, test in `tests/test_viewer_shot.py`

---

## Phase 2: Foundational (blocks all stories)

- [x] T003 Parse `figure` (`template` | `legacy`, default `template`) and `fx` (`0` | `1`, default `1`) for `/`, `/player`, `/play` and the new squad query (`match`, `turn` default `1`, `side` `front` | `back` default `front`) in `web/app/lib/query.ts`
- [x] T004 [P] Unit tests for T003 (defaults, invalid values fall back to defaults) in `web/app/lib/query.test.ts`
- [x] T005 Pass `figure` from the query into `useSceneAssets` and `loadAvatars` options (legacy path unchanged; `template` falls back to legacy while no template file exists, with a toast) in `web/app/composables/useSceneAssets.ts` and `web/app/lib/scene/avatar.js`
- [x] T006 [P] Add i18n keys for the squad page, the figure switch and the fx switch to `web/i18n/locales/de.json` and `web/i18n/locales/en.json` (identical key sets, guarded by the existing catalogue key-parity test or a new one in `web/app/lib/i18n.test.ts`)

**Checkpoint**: query and asset plumbing ready; nothing visible changes with the defaults.

---

## Phase 3: User Story 1 – Squad page (P1) 🎯 MVP

**Goal**: all figures of a scene in the T-pose side by side, grouped by team, on turntables; click opens `/player`.
**Independent test**: `/squad?match=veo-szene-nah-ki` shows all 20 figures (count against the scene's entities); a click
opens `/player?…&player=<id>&tpose=1`.

- [x] T007 [P] [US1] Squad layout helper: rows own team, opponent, others; sorted by number, unknown numbers last by id; label = number else id; grid positions with spacing per row in `web/app/lib/squad/layout.ts`
- [x] T008 [P] [US1] Unit tests for T007 (grouping, sorting, labels, referee row, empty scene) in `web/app/lib/squad/layout.test.ts`
- [x] T009 [US1] `SquadStage.vue`: one renderer, all figures from the figure factory in the T-pose at the layout positions, turntable rotation, `side=back` turns all by 180°, orbit camera framing all rows, ray-cast click emitting the player id, ready signal via `useThreeStage` in `web/app/components/squad/SquadStage.vue`
- [x] T010 [P] [US1] `SquadBar.vue`: scene field (folder name under `web/data`, applied on Enter; the static build cannot list folders), turntable switch, front/back switch, figure switch (haex-ui controls, texts from the catalogue) in `web/app/components/squad/SquadBar.vue`
- [x] T011 [US1] Page `/squad`: query state written back with `router.replace`, click navigates to `/player?match=…&player=…&tpose=1&figure=…`, load errors as toasts in `web/app/pages/squad.vue`
- [x] T012 [P] [US1] Link from the single-player bar back to `/squad` (same match and figure) in `web/app/components/player/PlayerBar.vue`
- [x] T013 [US1] `--page squad` (and query passthrough) in `tools/viewer_shot.py`, test in `tests/test_viewer_shot.py`
- [x] T014 [US1] Screenshot check of `/squad` for `veo-szene-nah-ki` front and back with the legacy figure; count figures; measure the time until the ready signal (target ≤ 10 s, SC-001); note results in `specs/017-player-template/checks.md`

**Checkpoint**: US1 works with the legacy figure and becomes the yardstick for the following stories.

---

## Phase 4: User Story 2 – Template figure (P1)

**Goal**: one carefully made template per body preset (first `youth-14-male`), driven by the existing poses.
**Independent test**: head close-ups without facets, eyes with irises, eyelashes, eyebrows; demo scene plays with the
same poses; `template_build.py --check` lists the bones.

- [x] T015 [P] [US2] Pure helpers: age (years 1–90) and sex (`male` | `female`) → MakeHuman macros (age 1 → 0, 11 → 0.1875, 25 → 0.5, 90 → 1, piecewise linear), preset validation ("every `file` exists; `default` names a preset; regions do not overlap and lie inside `size`"), `presets.json` read/write in `tools/template_preset.py`
- [x] T016 [P] [US2] Unit tests for T015 in `tests/test_template_preset.py`, including the size budget check (download of a preset's GLB plus its textures ≤ 15 MB, FR-008) that `template_build.py --check` enforces with exit 1
- [x] T017 [US2] Initial `tools/template_presets.json` (committed; the build copies it to `web/models/player/presets.json`) with presets `youth-14-male` (age 14, male, default) `adult-male` (age 30, male, referee) and `adult-female` (age 25, female), hair map `short` → `short02`, `medium` → `short04` (later `short03`, see research R7), `long` → `long01`, and `source` pins (MPFB `d0a32e57a7f915cb2f2b95410e2117648c7bbb7e`, MakeHuman `1f508f6083b2f823dab15de924b3bde72e08d77c`, assets `sha256-Jd2A0PAHVdFMnDLq4Mu5wsK/E6A4QpKjUyv66ix1Gbo=`)
- [x] T018 [US2] `tools/template_build.py`: fetch MPFB and MakeHuman eyes by commit (GitHub archive, checksum recorded), asset pack by Nix hash (`nix build --impure --expr` fixed-output fetch), isolated Blender profile under `data/work/template/` (`BLENDER_USER_RESOURCES`, MPFB installed with `blender --command extension install-file`, user data linked to the assets), run `nix shell --inputs-from . nixpkgs#blender --command blender -b --python tools/template_blender.py -- …`; clear exit 1 when a pin cannot be fetched; `--check` mode
- [x] T019 [US2] `tools/template_blender.py` body: create human from the preset macros, `game_engine` rig, rename `head` → `Head`, pose arms horizontal and apply as rest pose (T-pose), eyes (`low-poly`, brown), eyebrows, eyelashes, three hair styles as separate meshes `Hair_short`, `Hair_medium`, `Hair_long`, GLB export to `web/models/player/template-<preset>.glb`
- [ ] T020 [US2] Skin maps in `tools/template_blender.py`: choose the young diffuse variant without the forehead patch (compare the three variants in renders), generate normal map (diffuse high-pass + procedural pore tile) and roughness map (lips and eye area glossier), textures downscaled so the GLB stays within the 15 MB budget (FR-008)
- [x] T021 [US2] Build `youth-14-male`; render front, profile, back with Cycles for a first look; the build writes `web/models/player/LICENSE.txt` (sources, CC0, build command); GLB stays local (git-ignored)
- [x] T022 [US2] `web/app/lib/scene/template.js`: load the preset GLB of a team (`presets.json`, `teams.<team>.figure`, default), skin as `MeshStandardMaterial` with normal and roughness maps, hair material with alpha test, eyes; return the same model interface as the legacy preparation (template object, skinned meshes, bone names) without `reshape` and `dress`
- [x] T023 [US2] `avatar.js`: with `figure=template` use `template.js` instead of `reshape`/`dress`/`garmentBases`; keep the pose driver (`BONE`, `DRIVEN`, finger curl) unchanged; legacy path untouched in `web/app/lib/scene/avatar.js`
- [x] T024 [US2] Screenshot checks: `/squad` template vs legacy, `/player` face camera `cam=1.33,0.6,0` for own-6, demo scene playback frames at 2 s, 5 s, 8 s (feet on ground, no stray limbs); results in `specs/017-player-template/checks.md`

**Checkpoint**: the template stands and moves (still without garments: plain body).

---

## Phase 5: User Story 3 – Garments with clean hems (P1)

**Goal**: shirt (short/long sleeve), base layer, shorts, socks, boots, gloves as shells with plane-cut hems in one atlas.
**Independent test**: close-ups of sleeve end, cuff, hem, sock top at device scale 3 show no zigzag; base layer
continuous; penetration < 1 % of frames per figure.

- [x] T025 [P] [US3] (superseded 2026-11-29: the kit sheet is mapped at run time by `garmentUv` of `garments.js`, as for the previous figure; no fixed atlas needed) Atlas layout (regions `shirtFront`, `shirtBack`, `sleeveL`, `sleeveR`, `baseLayer`, `shortsFront`, `shortsBack`, `sockL`, `sockR`, `boots`, `gloves`, `number`; size 2048×2048; no overlaps) as pure data in `tools/template_preset.py`, tested in `tests/test_template_preset.py`
- [x] T026 [US3] `tools/template_garments.py` (Blender): shells from the body faces per garment, offset per garment (shirt 0.018 m, base layer 0.009, shorts 0.016, socks 0.007, boots 0.012, gloves 0.006 as today), hems by bisect with planes perpendicular to the limb bones (sleeve end, base-layer cuff at the wrist, shorts hem, sock top, boot top, shirt hem around the hips), solidify with rim, one subdivision level, skin weights transferred from the body, UVs into the atlas regions
- [x] T027 [US3] `cover` vertex attribute on the body (bits: 1 shirt torso, 2 short sleeve, 4 long sleeve, 8 shorts, 16 socks, 32 boots, 64 gloves) written by `tools/template_garments.py`; export as custom GLB attribute `_COVER` (superseded: body faces under always-worn garments are removed in the build, `remove_covered`)
- [x] T028 [P] [US3] (superseded, see T025) `tools/kit_atlas.py`: warp the team kit sheet (`looks.kit.teams.<team>.boxes`, `shape`) into the atlas regions (piecewise affine), write `kit/<team>-atlas.png` and `looks.kit.teams.<team>.atlas` in `meta.json` (atomic write via `tools/atomic_write.py`)
- [x] T029 [P] [US3] (superseded, see T025) Tests for T028 with a synthetic sheet (known colour per box lands in the right region; sleeve orientation; no writes outside regions) in `tests/test_kit_atlas.py`
- [x] T030 [US4] Add `--figure PRESET` to `tools/kit_sheet.py --scene` (the atlas transfer is superseded, see T025) (sets `teams.<team>.figure`; unknown preset → exit 1 listing presets), tests in `tests/test_kit_sheet.py`
- [x] T031 [US3] Viewer: garments of the template get the team kit sheet (mapped by `garmentUv`, number printed by `looks.js kitFor`) instead of the team atlas texture with the number printed into `atlas.number` (unknown number: nothing printed); visibility per player from `looks.kit.players.<id>` (`baseLayer` → long base layer shown, `gloves`, boot colour); goalkeeper and referee: plain materials in their colours on the same meshes; body fragments discarded where `cover` bits of the visible garments are set, in `web/app/lib/scene/template.js` and `web/app/lib/scene/looks.js`
- [x] T032 [US3] Penetration check (done 2026-12-01: `web/app/lib/scene/figure-check.ts`, `figure-frames.ts`, `penetration.ts`, match page `check=1`; demo scene fails the target on 2 of 20 figures, see `checks.md`): page hook `window.__figureCheck(step)` that fits each figure on the player's first posed frame of the scene (as the viewer played from the start, independent of `step`), skins body and garments of the visible garments on every `step`-th frame (default 5) and counts a frame as a violation for a figure when any covered body vertex lies more than 2 mm outside every garment covering it, measured along the body normal; covering is determined in the rest pose (the ray outwards along the vertex normal meets the garment within 6 cm, or the vertex pokes through it by up to 2 cm) with the garment-part restriction (only garment triangles within 6 cm of the vertex's rest hit and not wholly more than 3 mm behind the vertex at rest count), as recorded in `checks.md`; returns per figure the fit frame and the violation share; a pose chunk that cannot be loaded or a figure without checked frames makes the result incomplete, not a pass; and `--penetration` in `tools/viewer_shot.py`; result for the demo scene in `specs/017-player-template/checks.md` (target < 1 %, SC-004)
- [x] T057 [US3] (done 2026-12-01: `tools/template_garments.py` `shorts_profiles`, `elbow_pad`, `BOOT_INFLATE`, tests in `tests/test_template_garments.py`; demo scene: 0 of 20 figures fail the check, see `checks.md`) Fix the garments behind the two demo-scene failures of T032: the shorts' side wedge on the `adult-male` preset (referee-1001: skin through the side of the trouser leg above the hem, at rest already, so in every frame) and own-15's left elbow through the base layer when strongly bent (frame 150); then rerun the T032 check on the demo scene (`tools/viewer_shot.py veo-szene-nah-ki … --penetration …`) and record the result against SC-004 in `checks.md`
- [x] T033 [US3] Rebuild `youth-14-male` with garments; run `tools/kit_atlas.py` on `web/data/veo-szene-nah-ki`; close-up screenshots (device scale 3) of sleeve end, cuff, hem and sock top for one player per team in `specs/017-player-template/checks.md` (done over the course of US3: rebuilt many times; close-ups in the entries below)

**Checkpoint**: US1–US3 complete = the owner's main complaints (faces, jagged sleeves) addressed.

---

## Phase 6: User Story 4 – Per-player adaptation (P2)

**Goal**: players differ only by measured values; missing values use the template.
**Independent test**: two players with different skin, hair colour or build differ in exactly these; a player without
measurements looks like the template in team kit.

- [x] T034 [P] [US4] `tools/hair_style.py`: hair mask by colour distance to the player's hair colour inside the head box of the image-AI back view (side views second); length = lowest hair row below the ear line relative to head height; thresholds to `short` | `medium` | `long`; write `looks.hair.<player>` = `{ style, length, colour, source: "ai-back" | "ai-side" | "default", reason }` with a reason when `source` is `default`
- [x] T035 [P] [US4] Tests for T034 with synthetic views (short, medium, long, no view → default with reason) in `tests/test_hair_style.py`
- [x] T036 [US4] Viewer adaptation in `web/app/lib/scene/template.js`: skin tint from `looks.skin` relative to the template's mean skin colour (keeps surface detail), hair style from `looks.hair` (default `short`), hair and eyebrow colour from `looks.hair.colour` or the existing `hairOf`; nothing set when not measured
- [x] T037 [US4] Build the `adult-male` (referee) and `adult-female` presets with the same command and garments; referee uses `adult-male`; show `adult-female` on `/squad` by setting `--figure adult-female` on a copy of the scene's meta (proof of FR-006a, no tuning); screenshots in `specs/017-player-template/checks.md` (both built; `presets.ts` picks a preset per team, referee `adult-male`; shown with `--figure adult-female` on the opponents; open: skin through the side of the shorts on both adult presets, the shirt is tight at the bust, 31 folded faces)
- [x] T038 [US4] Run `tools/hair_style.py` on the demo scene; squad page check of SC-005 (pairs of players with different skin, hair, build) in `specs/017-player-template/checks.md`

---

## Phase 7: User Story 6 – More realistic rendering (P2)

**Goal**: ambient occlusion, SMAA, physical skin and fabric; `fx=0` renders as before.
**Independent test**: same frame with `fx=1` and `fx=0`; ≥ 30 fps on the owner's laptop.

- [x] T039 [P] [US6] `web/app/lib/scene/postfx.ts`: composer with `RenderPass`, `GTAOPass` (half resolution; full resolution after checking, see checks.md), `SMAAPass`, `OutputPass`; resize and dispose with the stage; options from `fx`
- [x] T040 [P] [US6] Unit tests for the option handling and pass list of T039 in `web/app/lib/scene/postfx.test.ts`
- [x] T041 [US6] Use the composer in `web/app/composables/useThreeStage.ts` when `fx=1` (all pages)
- [x] T042 [US6] Physical materials in `web/app/lib/scene/template.js`: skin `MeshPhysicalMaterial` with sheen, fabric with a tiled knit normal map (generated by the build, CC0) and sheen (done differently: the knit is generated in the viewer, `web/app/lib/scene/fabric.js`, on box-projected coordinates `uv1`; no build step or asset)
- [ ] T043 [US6] Frame-time readout (average over 5 s) exposed as `data-frame-ms` on `<html>` and read by `tools/viewer_shot.py --frame-time`; measure demo scene with `fx=1` and `fx=0` on the owner's laptop (SC-006) in `specs/017-player-template/checks.md` (readout and `--frame-time` done; the measurement on the owner's laptop is open)

---

## Phase 8: User Story 5 – Image-AI face on the template (P3)

**Goal**: the AI front view, unchanged, aligned by landmarks into the face area of the skin atlas.
**Independent test**: own-6 and opponent-15 on the squad page: features in place, no double features, no seam.

- [x] T044 [US5] Add `mediapipe` (pinned version) and the Face Landmarker model (pinned by hash, downloaded to `models/`) to the Python environment setup documented in `README.md`
- [x] T045 [US5] Render a front view of the template with UV per pixel (build output `web/models/player/template-<preset>-face.json`: landmarks of the template face in atlas UV) in `tools/template_blender.py` (done differently: `tools/face_atlas.py` rasterises the head of the built GLB itself, about a second; Blender cannot render headless here and no build output is needed)
- [x] T046 [P] [US5] `tools/face_atlas.py`: landmarks on the AI front view, piecewise affine warp onto the template's atlas landmarks, feathered face mask; AI pixels not changed in colour; writes `faces/<player>.png` and `looks.face.<player>` = `{ file, landmarks, source: "ai-front", reason }`; no face → `file` null and reason
- [x] T047 [P] [US5] Tests for T046 with a synthetic face (known landmark positions map onto target positions; colours unchanged inside the mask; no-face case) in `tests/test_face_atlas.py`
- [x] T048 [US5] Viewer: per-player face texture over the skin atlas in the face mask in `web/app/lib/scene/template.js`; skin tint applies outside the mask only
- [x] T049 [US5] Run on the demo scene; squad page and face-camera screenshots for own-6 and opponent-15 in `specs/017-player-template/checks.md`

---

## Owner findings on the squad page (2026-11-29)

- [x] T055 [US3] Sleeve ends of the previous figure zigzag, front and back, also on plain shirts: the sleeve plane of the shirt field was computed before `dress()` smoothed and padded the body, so on the final points it was no longer flat; evaluate the sleeve plane on the final points in `web/app/lib/scene/garments.js`
- [x] T056 A forearm passes through the head (referee, last frames of `veo-szene-nah-ki`): `keep_arms_out` knew only the trunk; add the head as a sphere around the middle of the ears in `tools/pose_selfcontact.py`, tests in `tests/test_pose_selfcontact.py`, re-run on the demo scene (poses backed up in `poses.before-head`). Not enough on its own: the figure has its own skull, hair and a head scaled up for small players, so the arm still passed through the drawn head → the viewer keeps upper arm, forearm and hand out of the skull of the figure (ellipsoid of head and hair in the head bone's space, `web/app/lib/scene/head-clearance.ts` with tests, called at the end of `setPose` in `avatar.js`)

---

## Phase 9: Polish and acceptance

- [x] T050 Documentation: README (squad page, `figure`, `fx`, template build commands), `web/README.md`
- [x] T051 [P] Run all checks: `pnpm -C web lint`, `typecheck`, `test`, `generate`; `.venv/bin/python -m unittest discover tests`
- [ ] T052 Owner acceptance on `/squad` and in the demo scene (SC-002, SC-003, SC-007); record the decision in `specs/017-player-template/checks.md`
- [ ] T053 After acceptance: remove the legacy figure (`web/models/player/player.glb`, `build.py`, reshaping in `web/app/lib/scene/avatar-body.js`, run-time cutting in `web/app/lib/scene/garments.js`, `figure=legacy`), update docs and tests
- [x] T054 Refresh the graphify graph (`graphify-out/`) and open the PR (Conventional Commits, rebase merge, no agent attribution) (PR opened; `graphify-out/` is git-ignored and refreshed on `main` after the merge)

---

## Dependencies

- Phase 1 → Phase 2 → US1 (Phase 3).
- US2 needs Phase 2 (figure switch); US1 is the place where US2 is judged but does not block its code.
- US3 needs US2 (body, rig, build script). US4 needs US3 for garments (T036 skin/hair only needs US2).
- US6 is independent of US2–US4 in code (T039–T041) but its materials (T042) need US2.
- US5 needs US2 (atlas, face render) and US4 (skin tint).
- Polish after all stories; T053 only after T052.

## Parallel examples

- Phase 2: T004 and T006 next to T003/T005.
- US1: T007+T008 and T010 and T012 in parallel, then T009 → T011 → T013 → T014.
- US2: T015+T016 in parallel with T018; T022 can start against the spike GLB while T019/T020 are tuned.
- US3: T028+T029 in parallel with T026/T027.
- US6: T039+T040 in parallel with any US3/US4 work.

## Implementation strategy

1. MVP: Phase 1–3 (squad page with the legacy figure), shown to the owner.
2. Then US2 + US3 (template with garments) as the main increment, judged on the squad page.
3. Then US4 and US6, then US5; acceptance and removal of the legacy figure last.
