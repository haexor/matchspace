# Implementation Plan: Photorealistic, Measurable Reconstruction of the Videos

**Branch**: `019-photoreal-recreation` | **Date**: 2026-12-01 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/019-photoreal-recreation/spec.md`

## Summary

First a number for "how close to the video": `tools/fidelity_report.py` renders the demo scene with the real viewer from the video's own
lens (a page hook on the match page sets a pinhole camera fitted to the scene's comparison region; Python resamples the render into the
calibrated lens geometry with `veo_camera.rays`) and compares it at chosen moments with the raw video frame: per visible player the ground
distance of the silhouettes' base points, the outline overlap against YOLO person masks, and ΔE00 of shirt, shorts, socks, skin and hair on
smoothed images; the ball against its detection; pitch colour, contrast, mowing stripes and shadows. Tolerances come from the twin video
frame 33 ms away. The report is stored with the scene, compared with the previous run or the baseline, and shown on a new `/fidelity` page
(video crop | render | difference). After the baseline and the owner's confirmation of the SC-003 targets, the figures get what the
video shows (girth class per player, skin and hair tints calibrated against the video, the measured number print, clean kit sheets on top
of the `kit-collar-and-patches` fix), the light is estimated from the players' shadows and applied (sun direction and share, softness,
grade), materials gain skin maps and joint creases with quality levels for the frame rate, faces get a video-only layer that can be
switched against the image-AI detail, and every attribute carries its origin (measured, image-AI, default) shown on the squad page.
Details and alternatives in [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12 (`.venv`), Blender 5.2.3 Python (template build only); TypeScript/JavaScript in the Nuxt 4 viewer
(three.js 0.170)

**Primary Dependencies**: existing only: numpy, scipy, OpenCV, ultralytics (`models/yolo11x-seg.pt`), Playwright via `tools/viewer_shot.py`,
MPFB/MakeHuman (build), three.js addons (`EffectComposer`, `ShaderPass`), `@nuxtjs/i18n`, `@haex-space/ui`. CIEDE2000 is implemented in
numpy (scikit-image is not installed and not added).

**Storage**: scene folders `web/data/<scene>/` (local, git-ignored): `meta.json` (new blocks `light`, `looks.origin`, `looks.faceVideo`,
`looks.kit.teams.<team>.number`, `entities[].build.girth*`, `entities[].figure`), new folder `fidelity/` (report, history, baseline,
moments, inputs, video cache, crops). Committed: `tools/template_presets.json` (girth class presets). See [data-model.md](data-model.md),
[contracts/files.md](contracts/files.md).

**Testing**: `unittest` (`tests/test_*.py`), Vitest (`web/app/**/*.test.ts`), headless renders through `tools/viewer_shot.py` helpers;
behaviour changes with tests in their own files.

**Target Platform**: Linux workstation (report and tools; Mesa llvmpipe in the devShell for deterministic renders); viewer in current
browsers on the owner's laptop (RTX A2000 8 GB).

**Project Type**: offline CLI tools (Python) + static web viewer (Nuxt).

**Performance Goals**: report for the demo scene < 10 min (SC-001; estimate 3-5 min for 10 moments); viewer ≥ 30 fps at `quality=standard`
on the owner's laptop (SC-008).

**Constraints**: the video is the only truth (no Veo data, no match metadata such as date or club); image-AI pictures unchanged; one
camera, so depth and hidden sides stay uncertain and are stated; footage, crops, faces and reports stay in the git-ignored scene data;
motion is out of scope (poses stay as they are).

**Scale/Scope**: demo scene `veo-szene-nah-ki` (250 frames, 20 figures, ball) tuned to the maximum; other scenes run the same pipeline
untuned.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

The Spec Kit constitution (`.specify/memory/constitution.md`) is the unfilled template. The operative rules are the spaex project
constitution (`.spaex/constitution.md`), `README.md` / `web/README.md` and the owner's standing decisions.

| Rule | Plan |
|---|---|
| Changes only in a linked worktree on a topic branch, PR to `main`, rebase or merge commit, no squash | worktree `../matchspace.worktrees/019-photoreal-recreation`, branch `019-photoreal-recreation` |
| Conventional Commits, no agent attribution anywhere | observed (no trailers, no tool lines) |
| Speckit workflow (`.specify/workflows/speckit/workflow.yml`) | specify → clarify → plan → tasks → analyze → implement |
| No local absolute paths, no secrets | repository-relative paths in docs and in `fidelity/inputs.json`; `.env` only read by `kit_sheet.py` as today |
| Files ≤ 500 lines (split or document) | new modules sized below 400 lines each (see structure); `template.ts` (403) gets no new responsibility: face layers go to `face.ts`, presets to `presets.ts`, creases to `creases.ts`; `veo_camera.py` (476) is not extended, the render camera lives in `fidelity_camera.py`; `template_garments.py` (638, over the limit since 017) is not touched |
| Tests in separate files, behaviour changes tested | one test file per new module (structure below) |
| graphify-first before new named artifacts | queried on the fork-point graph: no render-vs-video comparison, light estimate or origin model exists; reuse decided for `scene_reference.region`, `looks_observe.frames`, `person_masks`, `overlap.covered_share`, `veo_camera.rays/to_ground/project`, `appearance.metres_per_pixel`, `team_text` stacks, `viewer_shot` server/browser helpers, `useSceneAssets`, `postfx`, `lighting`; re-query before each new module at implementation |
| Ponytail (minimal code, no new dependency) | no new dependency; girth through the existing preset pipeline instead of new morph machinery |
| Phasing discipline | everything targets the demo scene that is in daily use; other scenes only run untuned |
| English code, docs, file names, data values; UI texts via i18n de + en; haex-ui; toasts for errors | `/fidelity`, origins sheet and quality hint use `fidelity.*`, `squad.origins.*`, `scene.quality.*` |
| Owner: video is the only truth, Veo at most a second opinion, no metadata | all measures and estimates from the clip and the own calibration; sun position from date/place rejected (research R11) |
| Owner: image-AI pictures unchanged | kit sheets, AI views and AI faces are never recoloured; only template tints and the scene-global light are fitted (research R10, R11) — see owner decision 2 |
| Owner: real textures, no purchased models | MakeHuman CC0 presets as today; no asset purchase |
| Owner: nothing may disappear; poses physically possible | poses unchanged; the penetration check (017 T032, `penetration-check` branch) stays a gate for garment changes (FR-011) |
| Owner: do not over-optimise one camera; few scenes, maximum quality | stop at the success criteria; girth only in three classes; no per-scene tuning outside the demo scene |
| Owner: no "everything local" rule | image-AI calls stay allowed (kit sheet regeneration, planned with `--dry-run`); reports and crops stay git-ignored because they are data, not because of a locality rule |

Gate: PASS. Post-design re-check: PASS (the design adds local files, one page, one page hook and helper modules; no rule touched).

## Project Structure

### Documentation (this feature)

```text
specs/019-photoreal-recreation/
├── spec.md  plan.md  research.md  data-model.md  quickstart.md
├── contracts/
│   ├── cli.md       # fidelity_report, provenance, body_girth, light_estimate, looks_calibrate, face_video; changed team_text, kit_sheet
│   ├── viewer.md    # window.__fidelity hook, /fidelity page, squad face/origins, quality levels, meta.light in the viewer
│   └── files.md     # fidelity/ files and meta.json additions
├── checklists/requirements.md
├── checks.md        # numbers of each run (implementation)
└── tasks.md         # /speckit-tasks
```

### Source Code (repository root)

```text
tools/
├── fidelity_camera.py       # new (~200): render camera fitted to the comparison region, remap tables (veo_camera.rays)
├── fidelity_measure.py      # new (~380): ids decoding, silhouettes, mask assignment, base points, IoU, CIEDE2000, region colours,
│                            #   pitch and shadow stats, ball error, measurability, noise floor, tolerances, scores, report comparison
├── fidelity_report.py       # new (~350): CLI: inputs, moments, video side + cache, browser passes, crops, report, history, baseline
├── provenance.py            # new (~180): ATTRIBUTES, record(), --derive for existing scenes, --summary
├── body_girth.py            # new (~250): girth from video masks (front width, side depth), split-half, class, preset per player
├── light_estimate.py        # new (~330): player and goal shadows → sun azimuth/elevation, sky share, penumbra; normalisation; grade fit
├── looks_calibrate.py       # new (~200): skin, hair, boots tints calibrated against the video on non-report frames
├── face_video.py            # new (~250): face skin, shape, hairline from the video with split-half check
├── team_text.py             # changed (+~80): --number: print colour, centre, height per team
├── kit_sheet.py             # changed (+~70): --check flatness/specks, prompt line (collar work: kit-collar-and-patches)
├── template_presets.json    # changed: girth class presets
├── template_blender.py      # changed: skin normal and roughness maps (017 T020)
└── scene_reference.py, looks_observe.py, person_masks.py, overlap.py, veo_camera.py, appearance.py, viewer_shot.py   # reused, unchanged
tests/
├── test_fidelity_camera.py  test_fidelity_measure.py  test_fidelity_report.py  test_provenance.py
└── test_body_girth.py  test_light_estimate.py  test_looks_calibrate.py  test_face_video.py  test_team_text_number.py  test_kit_sheet_check.py
web/app/
├── pages/fidelity.vue                         # new: owner view of the report
├── components/fidelity/FidelitySummary.vue, FidelityMoment.vue   # new
├── components/squad/SquadOrigins.vue          # new: origins sheet; SquadBar.vue changed (face switch, origins button)
├── lib/fidelity/report.ts (+ test)            # new: parse and validate the report, worst-first ordering, change labels
├── lib/scene/fidelity-hook.ts (+ test)        # new: window.__fidelity (view, frame, shift, capture), fidelity mode switches
├── lib/scene/id-pass.ts (+ test)              # new: flat id/region materials (clone + colour output), legend, restore
├── lib/scene/provenance.ts (+ test)           # new: ATTRIBUTES, origins per figure, scene shares
├── lib/scene/quality.ts (+ test)              # new: quality level → postfx, shadow size, physical materials, creases
├── lib/scene/creases.ts (+ test)              # new: bend-driven crease normals for garments
├── lib/scene/number-print.ts (+ test)         # new: number size, centre, colour from the team's measured print
├── lib/scene/lighting.ts, postfx.ts, meta.ts  # changed: meta.light, grade pass, light validation
├── lib/scene/match-scene.ts, pages/index.vue  # changed: fidelity mode, ball spin reset, frame-time hint
├── lib/scene/face.ts, presets.ts, template.ts, looks.js   # changed: face layers, per-player preset, number print from the team
├── lib/query.ts (+ test)                      # changed: quality, face, origins, fidelity, parseFidelityQuery
└── ../i18n/locales/de.json, en.json           # changed: fidelity.*, squad.origins.*, squad.face, scene.quality.*
```

`looks.js` is one of the nine scene modules that stay JavaScript (`web/README.md`). The number print gets a new TypeScript helper
`lib/scene/number-print.ts` (+ test: size, centre and colour from `looks.kit.teams.<team>.number`, today's constants as the default);
`kitFor` only calls it instead of its three constants (the module stays JavaScript and is not restyled; 017 changed `kitFor` the same
way for the sleeves).

**Structure Decision**: the existing layout: offline tools in `tools/` with pure helper modules separated from CLIs, viewer code in
`web/app/lib/**` (pure, tested) and pages/components; one new page and one page hook; no new package.

## Phases

Each phase ends with a report run against the baseline (`--against baseline`), its numbers in `checks.md`, and the owner's look.

1. **Measurement (US1, P1)**: `fidelity_camera`, `id-pass`, `fidelity-hook` (with ball spin reset and deterministic mode),
   `fidelity_measure`, `fidelity_report`, `/fidelity` page. Independent test: quickstart 1-4 (baseline, repeatability, 1 m shift, owner
   view). Output: baseline report.
   **Gate**: owner confirms or corrects the SC-003 targets (quickstart 5). US2-US4 do not start before.
2. **Origin data (US5 core)**: `provenance.py` (`record`, `--derive`), `provenance.ts`; every later tool records origins. Independent
   test: `--derive` + `--summary` on the demo scene, shares add up.
3. **Appearance (US2, P1)**: `body_girth` + class presets + per-player preset; `looks_calibrate` (skin, hair, boots); `team_text --number`
   and the print in `kitFor`; `kit_sheet --check` + prompt and, only after the `kit-collar-and-patches` merge, SC-004 close-ups and
   regeneration of failing sheets (paid, planned first). Independent test: squad page comparison, colour difference per player vs
   baseline, close-ups.
4. **Light and material (US3, P2)**: `light_estimate` (shadows, normalisation, grade), `lighting.ts`/`postfx.ts`, skin maps (T020),
   `creases.ts`, `quality.ts` and the frame-time hint. Independent test: shadow and pitch measures vs baseline, region side-by-sides,
   frame time on the owner's laptop.
5. **Faces (US4, P2)**: `face_video`, face layers in `face.ts`/`template.ts`, `face` switch. Independent test: quickstart 10, SC-007.
6. **Origins on the squad page (US5, P3)**: `SquadOrigins.vue`, summary, report shares. Independent test: SC-006.
7. **Acceptance**: final report vs baseline (SC-003), SC-004 close-ups, SC-005 owner rating of 10 moments on `/fidelity`, SC-008 on the
   laptop, other scenes untuned (FR-019), README and `web/README.md` (frozen interfaces: `createLighting`, `postfxOptions`, query parsers).

**Parallel work** after phase 1 (disjoint files): `body_girth` + presets ∥ `light_estimate` ∥ `quality.ts` ∥ `face_video` ∥ `team_text
--number`. Viewer changes to `template.ts`/`face.ts`/`presets.ts` are sequential (same figure code). Measurements against the baseline are
sequential so each change can be attributed.

**Dependencies on other branches**: `kit-collar-and-patches` (in progress elsewhere, uncommitted on 2026-12-01) covers FR-010's collar
rib (front and back), the front ring, the shoulder line and the collar staircase, cuff inset and armpit/width bands; this feature does not
touch `garments.js` collar code. `penetration-check` (017 T032, not merged) provides the FR-011 gate. Both should land on `main` before
phase 3's garment checks; phases 1-2 do not depend on them.

## Risks

- **Render camera mismatch** near the lens edge or across the kink row: guarded by the line self-check (stops above 1.5 px); the region
  of the demo scene lies in one lens.
- **Circularity**: positions, poses and the ball come from the same video; position and ball errors measure consistency, not truth; depth
  along the viewing ray is weak. Stated in every report and on `/fidelity`; a hand-marked truth reference is a follow-up, not part of this
  feature.
- **Colour target vs owner rule**: if the image-AI kit colours differ from the video under any plausible light, the global light and
  grade cannot close the gap and the SC-003 colour target may be out of reach without recolouring AI pictures (owner decision 2).
- **Measures not independent of the calibration**: `looks_calibrate` fits tints on frames near but not equal to the report moments;
  with only 10 s of footage the held-out frames are correlated; the report says which frames were used for calibration.
- **YOLO masks at 85-140 px** merge players in duels and include shadows at the feet; such cases fall to `occluded`/`noMask`, which can
  leave few measured players in the duel moments the owner cares about.
- **llvmpipe is what is measured**: a GPU render can differ slightly; frame rate can only be judged on the laptop (017 T043 still open).
- **Girth from one camera** may give "average" for almost everyone (split-half disagreement); then FR-008's visible difference is small,
  and stated.
- **Light**: a first probe of the demo clip (research R11) found only soft contact shadows (ground ≤ ~17 % darker, no shared direction):
  most likely overcast. Then no sun direction is measurable and stays default (marked); US3 scenario 1 is checked as shadow darkness and
  softness only, and the main US3 levers are the ambient light colour, the normalisation of the photo surfaces and the grade.
- **Work in other worktrees** may change `kit_sheet.py`/`garments.js` under this feature; rebase before phase 3.
- **Runtime**: `--every` or more moments can exceed SC-001's 10 minutes on llvmpipe.

## Owner decisions needed

1. Confirm or correct the SC-003 targets after the baseline (spec assumption).
2. If colour differences of the kits stay large: allow a marked per-team colour correction of the kit sheet, or a regeneration with the
   measured video colours in the prompt, or accept the gap (today's rule: AI pictures unchanged).
3. Video-only face: keep the template's generic eyes, brows and lips (marked default) or show a featureless face (SC-007 wording).
4. Girth in three preset classes (two more template builds, ~7 MB each, local) is acceptable granularity.
5. Paid regeneration of failing kit sheets (flat-lay prompt) and a long-sleeved sheet where a team wears long sleeves (plan and cost
   first with `--dry-run`).
6. Moments: default 10 evenly spread, or the owner's own 10 (SC-005) from the start.

## Not verified while planning

- That `ShaderPass`/clone-based `ids` materials keep the `cover` discard of every garment variant exactly (checked in phase 1 by an ids
  render of the squad layout).
- Mesa llvmpipe bit-identity across two runs with GTAO and SMAA (expected; tested by quickstart 2 first thing).
- The overcast reading of the demo clip rests on a quick numeric probe of three frames, not on the finished estimator.
- Frame time of the template scene on the owner's laptop.
- The state of `kit-collar-and-patches` at the time phase 3 starts (no commits on 2026-12-01).

## Complexity Tracking

None: no constitution violations.
