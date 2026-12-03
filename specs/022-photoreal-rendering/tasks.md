---
description: "Tasks for feature 022: photorealistic rendering of the reconstructed scenes"
---

# Tasks: Photorealistic Rendering of the Reconstructed Scenes

**Input**: Design documents in `specs/022-photoreal-rendering/` (spec.md, plan.md, research.md, data-model.md, contracts/, quickstart.md)

**Tests**: Required by the project rules: every behaviour change gets tests in a file of its own (`*.test.ts` next to the module,
`tests/test_*.py` for tools).

**Organization**: Phase 2 is step 0 of the plan (frame-time baseline and judgement material). Each user story is one PR. The owner judges
it before the next story starts (plan: Delivery per Story).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on an unfinished task)
- **[Story]**: US1–US5 from spec.md
- Paths are repository-relative, in worktree `022-photoreal-rendering`

## Path Conventions

- Viewer modules: `web/app/lib/scene/`. Components: `web/app/components/`. Translations: `web/i18n/locales/{de,en}.json`.
- Tools: `tools/`. Python tests: `tests/`. Local judgement material: `data/work/look/<scene>/` (git-ignored, shows minors, never
  committed).
- Every render-based command runs in `nix develop` after `pnpm -C web generate`. The frame-time runs are the exception: they run
  outside the devShell (research R1).

---

## Phase 1: Setup

**Purpose**: Names, record file and links before any code.

- [ ] T001 Consult the graphify graph (`graphify-out/`) for existing candidates before naming the new modules and tools: sky-light,
  skin-light, hair-shading, eye-shading, camera-look, motion-blur, soft-shadows, `camera_look.py`, `look_compare.py`, `CameraLookPanel`.
  Record the outcome (extend an existing module or create the new one) at the top of `specs/022-photoreal-rendering/checks.md`.
- [ ] T002 Create `specs/022-photoreal-rendering/checks.md`. Sections: graphify outcome, frame-time baseline, one section per story
  (fidelity, frame time, story numbers, owner verdict). Numbers only, no pictures.
- [ ] T003 [P] Check that the worktree links `web/data`, `web/models`, `models`, `data/raw`, `data/work` and `.venv` point at the main
  checkout and are git-ignored. `git status` must stay clean.

---

## Phase 2: Foundational (step 0: baseline and judgement material)

**Purpose**: Frame time and judgement sheets of the unchanged viewer, so every story can be compared with them.

**⚠️ CRITICAL**: No story starts before T012 (baseline numbers recorded).

- [ ] T004 [P] Write `<html data-gpu>` in the stage. It holds the unmasked WebGL renderer string from `WEBGL_debug_renderer_info`, or
  `unknown`. Put it in `web/app/composables/useThreeStage.ts`, next to `data-frame-ms`, with the string helper in
  `web/app/lib/scene/gpu-name.ts`. Test it in `web/app/lib/scene/gpu-name.test.ts`.
- [ ] T005 [P] Add the frame-time readout to `web/app/components/viewer/SceneInfo.vue`. It shows the mean ms and the GPU when the
  address has `meter=1` (parse in `web/app/lib/query.ts`). Add i18n keys `viewer.meter.frameTime` and `viewer.meter.gpu` to
  `web/i18n/locales/de.json` and `en.json`. Tests: `web/app/lib/query-meter.test.ts`; the existing i18n catalogue test must pass.
- [ ] T006 Make `tools/viewer_shot.py --frame-time` also print the GPU string (`data-gpu`), and add `--headed` (a visible browser
  window, so the page runs on the GPU and the compositor the owner's browser uses). Test the printed line's parsing and the option in
  `tests/test_viewer_shot_gpu.py`.
- [ ] T007 Create `tools/look_compare.py` (contracts/cli.md):
  - `SCENE --label before|after-<story>|final [--moments FILE] [--build DIR] [--quality standard]`;
  - renders the owner's moments from the video lens through the fidelity hook (`fidelity_render.RenderSession`, which gets a `build`
    argument), so render and video have the same framing; close-ups are the four players' silhouette boxes from both;
  - puts each video frame of the same moment and region next to the render (`fidelity_video.read_region`);
  - writes PNG sheets to `data/work/look/<scene>/<label>/` and `numbers-<label>.json`;
  - at most 500 lines.
- [ ] T008 [P] Tests for T007 in `tests/test_look_compare.py`:
  - sheet layout from synthetic images;
  - moments file parsing, default players own-15, own-5, own-1003, own-6;
  - skin colour difference computation against a `before` numbers file;
  - output paths stay under `data/work/`.
- [ ] T009 Build the viewer of the unchanged branch (`nix develop --command pnpm -C web generate`). Keep a copy of
  `web/.output/public` as the `before` build under `data/work/look/build-before/`, for `--build`.
- [ ] T010 Install the browser for the `.venv` Playwright client: `.venv/bin/python -m playwright install chromium`. Check with one
  `--frame-time --headed` run that `data-gpu` names the NVIDIA GPU; if it names the Intel GPU or a software renderer, find out why
  (hybrid graphics, launch flags) before going on. Record the GPU string in `checks.md`. Then the frame-time baseline, outside the devShell, at the laptop display's native size: three runs per level (low, standard, high)
  with `.venv/bin/python tools/viewer_shot.py veo-szene-nah-ki <out> --frame-time --headed --prime --width W --height H --query "quality=<level>&meter=1"`.
  Record the medians and the GPU string in `checks.md`.
- [ ] T011 Ask the owner to open `/?match=veo-szene-nah-ki&meter=1` in full screen at standard and high and to report the readout.
  Record it next to T010. The readout must name the NVIDIA GPU; if it names the Intel GPU, restart the browser with NVIDIA offload.
- [ ] T012 Ask the owner for the 10 moments (and to confirm the four close-up players). Write them to
  `data/work/look/veo-szene-nah-ki/moments.json` and run `python tools/look_compare.py veo-szene-nah-ki --label before --build
  data/work/look/build-before`. Record "before" in `checks.md`.

**Checkpoint**: Baseline numbers and before sheets exist. Open the PR for phases 1–2 (readout, GPU string, `look_compare.py`) and get
the owner's OK.

---

## Phase 3: User Story 1 - Natural light on every figure (Priority: P1) 🎯 MVP

**Goal**: The match view is lit by a sky with direction and colour from the measured light (FR-001, FR-002). The pitch irradiance
stays unchanged.

**Independent Test**: Close-ups in the match view and broadcast stills, `sky=0` against `sky=1`. Fidelity report `worse: none`. Frame
time within SC-006.

### Tests for User Story 1

- [ ] T013 [P] [US1] `web/app/lib/scene/sky-light.test.ts`:
  - overcast model: zenith/horizon ratio 3 : 1 (CIE, (1 + 2 sin θ)/3);
  - clear model: brighter around `sunDir`;
  - sky colour taken from `meta.pitch.backdrop.sky` when present, default otherwise;
  - ground bounce = turf colour × albedo;
  - `scale` keeps today's ground irradiance (`measuredIntensities` invariant) within 1 %;
  - no measured light → default sky without NaN.
- [ ] T014 [P] [US1] `web/app/lib/scene/lighting-sky.test.ts`:
  - with the sky light on, the match lighting has no hemisphere light and sets `scene.environment`;
  - the sun stays and casts shadows;
  - with `sky=0` or quality low, the lights are exactly today's;
  - studio pages are untouched.
- [ ] T015 [P] [US1] `web/app/lib/query-sky.test.ts`: `sky` parameter, default 1.

### Implementation for User Story 1

- [ ] T016 [US1] Create `web/app/lib/scene/sky-light.ts` (research R2):
  - the sky model (overcast, clear) as pure functions;
  - `createSkyEnvironment(renderer, light, backdrop, quality)`: builds the procedural sky scene and pre-filters it with
    `PMREMGenerator` into an environment texture;
  - returns `{ texture, scale, dispose }`;
  - at most 500 lines.
- [ ] T017 [US1] Extend `web/app/lib/scene/quality.ts` with the effect switches of research R8 (`sky`, `skin`, `hair`, `eyes`, `pcss`,
  `film`, `dof`, `motionBlur`), keeping the existing fields. Extend `web/app/lib/scene/quality.test.ts` for the matrix.
- [ ] T018 [US1] Use the sky environment in the match view in `web/app/lib/scene/lighting.ts` (`createLighting` option `sky`):
  - drop the hemisphere light;
  - scale environment and sun so the ground irradiance stays today's;
  - leave the studio stages (`PlayerStage.vue`, `SquadStage.vue`, `CompareStage.vue`) and `play-scene.ts` unchanged.
- [ ] T019 [US1] Parse `sky` in `web/app/lib/query.ts` and pass it through `web/app/lib/scene/match-scene.ts`. Dispose the environment
  with the scene.
- [ ] T020 [US1] Give boots and synthetic shirt fabric a faint environment reflection (`envMapIntensity` tuned) in
  `web/app/lib/scene/fabric.ts` (FR-002). Test the intensity bounds in `web/app/lib/scene/fabric-env.test.ts`.
- [ ] T021 [US1] Gates:
  - `pnpm -C web test`, typecheck, lint;
  - `nix develop --command pnpm -C web generate`;
  - fidelity report `--against baseline` (expect `worse: none`);
  - frame time as T010;
  - `look_compare.py --label after-sky`.

  Record everything in `checks.md`.
- [ ] T022 [US1] PR "feat(viewer): sky light from the measured light". Show the owner the after-sky sheets next to before and record
  the verdict in `checks.md`.

**Checkpoint**: The owner accepts US1, or it is reverted. Then US2.

---

## Phase 4: User Story 2 - Skin that looks like skin (Priority: P2)

**Goal**: Light enters the skin: soft warm shadow edges and red back-light glow at ears, nose and fingers. The tone is unchanged
(FR-003, FR-004, SC-003).

**Independent Test**: Close-ups of own-15, own-5, own-1003, own-6, front and back-lit, in the match view and on the player page.
`numbers-after-skin.json`: skin difference ≤ 3 ΔE, order kept.

### Tests for User Story 2

- [ ] T023 [P] [US2] `web/app/lib/scene/skin-light.test.ts`:
  - the wrapped diffuse integrated over a uniform sky equals plain Lambert within 1 % per channel (energy kept: albedo and tone
    unchanged);
  - the red wrap is wider than green and blue;
  - transmission is 0 when lit from the front and > 0 from behind;
  - transmission is scaled by thickness.
- [ ] T024 [P] [US2] `web/app/lib/scene/skin-thickness.test.ts`, on a synthetic skinned mesh:
  - vertices bound to finger bones → thickness ≈ 1;
  - ear-region vertices (head-local lateral distance beyond the cheek) → high;
  - torso → 0;
  - the attribute is computed once per template and cached.
- [ ] T025 [P] [US2] `web/app/lib/scene/face-skin-light.test.ts`: the face shader keeps `faceSkinShift` (PR #51 recolouring) when the
  skin-light extension is added. Both are injected and in order.

### Implementation for User Story 2

- [ ] T026 [US2] Create `web/app/lib/scene/skin-light.ts` (research R3):
  - per-channel wrap constants (R 0.35, G 0.15, B 0.10, normalised);
  - the transmission term (back light, warm scattering colour);
  - `thicknessWeights(geometry, skeleton)`;
  - `withSkinLight(material)`, an `onBeforeCompile` extension that chains with existing extensions.
- [ ] T027 [US2] Hook `withSkinLight` into the physical skin material in `web/app/lib/scene/fabric.ts` (`skinMaterial`) and into the
  face material in `web/app/lib/scene/template.ts`. Only on skin, only when `quality` has `skin`. Keep `template.ts` ≤ 500 lines and
  move code out if needed.
- [ ] T028 [US2] Add the thickness attribute to template figures at load in `web/app/lib/scene/template.ts` (call into `skin-light.ts`),
  cached per template.
- [ ] T029 [US2] Gates as T021 with `--label after-skin`. `numbers-after-skin.json` must show the SC-003 limit and order. Record in
  `checks.md`.
- [ ] T030 [US2] PR "feat(viewer): skin with light that enters it". Owner verdict in `checks.md`.

**Checkpoint**: US2 accepted or reverted. Then US3.

---

## Phase 5: User Story 3 - Hair and eyes (Priority: P3)

**Goal**: Hair with a highlight along the strands, a second tinted lobe and darker roots. Eyes with a wet highlight and depth (FR-005,
FR-006).

**Independent Test**: Close-ups of short dark, light and long hair from three angles. Eye close-ups. A 3 s match clip without
flicker.

### Tests for User Story 3

- [ ] T031 [P] [US3] `web/app/lib/scene/hair-shading.test.ts`:
  - anisotropy direction follows the card's v axis, as checked per asset by T033;
  - root-to-tip darkening is monotone in v;
  - alpha-to-coverage and the cut-out stay set;
  - the id pass still finds hair (region code unchanged).
- [ ] T032 [P] [US3] `web/app/lib/scene/eye-shading.test.ts`:
  - clear coat 1 and roughness ≤ 0.1 on the eye material;
  - the iris colour uniform is kept;
  - the parallax offset is 0 when looking straight on and grows with the view angle.

### Implementation for User Story 3

- [ ] T033 [US3] Check the UV orientation of every hair asset in `web/models/player/` (root at v = 0 or v = 1). Write the result as a
  per-style table in `web/app/lib/scene/hair-shading.ts` and in `checks.md`.
- [ ] T034 [US3] Create `web/app/lib/scene/hair-shading.ts` (research R4):
  - physical hair material with `anisotropy` along the strand;
  - a second shifted, tinted lobe in the shader;
  - root-to-tip darkening by v;
  - density-based self-shadowing.
- [ ] T035 [US3] Use the hair shading for the template figure's hair cards in `web/app/lib/scene/template.ts`, when `quality` has
  `hair`. Leave the old `avatar.js` figure as it is.
- [ ] T036 [US3] Create `web/app/lib/scene/eye-shading.ts` (research R5): clear coat, limbal ring, iris parallax. Wire it in place of or
  inside `eyeMaterial` in `web/app/lib/scene/template.ts`, when `quality` has `eyes`.
- [ ] T037 [US3] Gates as T021 with `--label after-hair-eyes`, plus a 3 s clip `viewer_shot.py --clip` checked for flicker. Add a
  moment where figures overlap: hair and eye effects of a figure behind must not show through the one in front. Record in `checks.md`.
- [ ] T038 [US3] PR "feat(viewer): hair highlights and wet eyes". Owner verdict in `checks.md`.

**Checkpoint**: US3 accepted or reverted. Then US4.

---

## Phase 6: User Story 4 - The picture of a real camera (Priority: P4)

**Goal**: The broadcast view looks filmed by the source camera. Each part can be switched. The look is off in close-ups, studio pages,
fidelity and the id passes (FR-007, FR-008, FR-011).

**Independent Test**: `camera_look.py` within 25 % (SC-004). `film=0/1` and each `film.*` part. The fidelity report is unaffected.

### Tests for User Story 4

- [ ] T039 [P] [US4] `web/app/lib/scene/camera-look.test.ts`. Reading `meta.cameraLook` clamps every field to the data-model ranges,
  verbatim:
  - `softness` 0 … 2;
  - `noise` 0 … 0.1;
  - `bloom.threshold` 0.8 … 1.5, `strength` 0 … 1, `radius` 0 … 1;
  - `vignette` 0 … 0.5;
  - `shutter` 0 … 1/fps;
  - `focus` ≥ 0.

  Also: a missing block gives the defaults; `auto` follows the level (R8); `ui=0` ignores local storage; `fidelity=1` forces every
  part off.
- [ ] T040 [P] [US4] `web/app/lib/scene/postfx-look.test.ts`: pass plan order. Render, AO, DoF, bloom, output, grade, SMAA, softness,
  grain, vignette. Parts that are off are absent. Low has none. A stage created without the `film` option (player, squad, comparison,
  play pages) has none of the look's passes at any level.
- [ ] T041 [P] [US4] `web/app/lib/scene/motion-blur.test.ts`: K sub-frame times spread evenly over `shutter` and centred on the frame
  time. `mbSamples` clamped to 2 … 16. Off below high unless the address asks for it.
- [ ] T042 [P] [US4] `tests/test_camera_look.py`:
  - sharpness and noise measures on synthetic images (known blur and noise are recovered within 10 %);
  - blur length from a synthetic moving bar;
  - corner falloff;
  - candidate choice within 25 %;
  - `source: default` and exit 2 with too few spots;
  - `--dry-run` writes nothing.

### Implementation for User Story 4

- [ ] T043 [US4] Create `web/app/lib/scene/camera-look.ts`:
  - look options: meta clamping, defaults, `auto` per level, address overrides `film` and `film.*` (the existing `look` parameter chooses the figure display), local storage;
  - the softness, grain (seeded per frame) and vignette shaders.
- [ ] T044 [US4] Insert the look's passes into `web/app/lib/scene/postfx.ts` (`passPlan` and `createPostfx`): BokehPass and
  UnrealBloomPass before output, softness, grain and vignette after SMAA. Add them only when the stage asks for them: a new `film`
  option of `web/app/composables/useThreeStage.ts` that only the match view (`web/app/pages/index.vue`) sets. All pages share this
  stage. `fidelity=1` forces them off. Keep `postfx.ts` ≤ 500 lines.
- [ ] T045 [US4] Create `web/app/lib/scene/motion-blur.ts`: accumulate K sub-frames with the poses sampled at the sub-frame times
  through the match scene's frame sampling. Wire it in `web/app/lib/scene/match-scene.ts` for high and offline clips (`mbSamples`).
- [ ] T046 [US4] Create `web/app/components/viewer/CameraLookPanel.vue` with haex-ui switches. Behaviour:
  - each switch applies on selection, with no save button and no success message;
  - errors show as a toast;
  - parts the level lacks are disabled, with a hint.

  Add i18n keys `viewer.film.*` to `web/i18n/locales/de.json` and `en.json`. Mount it in the match view's settings.
- [ ] T047 [US4] Parse `film`, `film.*` and `mbSamples` in `web/app/lib/query.ts`. Test it in `web/app/lib/query-film.test.ts`.
- [ ] T048 [US4] Create `tools/camera_look.py` (contracts/cli.md, research R6). It measures video and render (look off) at frames away
  from the report moments, picks values within 25 %, and writes `meta.cameraLook` with `measured` and `source`, backing up the meta
  first. At most 500 lines.
- [ ] T049 [US4] Run `nix develop --command bash -c ".venv/bin/python tools/camera_look.py veo-szene-nah-ki"`. Record video, render and
  chosen values in `checks.md` (SC-004).
- [ ] T050 [US4] Gates as T021 with `--label after-look`. The fidelity report must be unchanged against the state before US4 (look off there).
  Add a moment with a player close to the camera at the high level: depth of field and motion blur must not smear them into the
  background. Check that the player, squad and comparison pages show no look. Record in `checks.md`.
- [ ] T051 [US4] PR "feat(viewer): camera look tuned to the video". Owner verdict in `checks.md`.

**Checkpoint**: US4 accepted or reverted. Then US5.

Owner, 2026-12-03: US4 delivered without motion blur (T041, T045 and the `motionBlur` switch deferred); depth of field off by
default. US3, US5 and the polish phase are deferred behind feature 023 (gait and contact). See `checks.md`.

---

## Phase 7: User Story 5 - Soft shadows as measured (Priority: P5)

**Goal**: The sun shadows' edge width follows the measured penumbra. Feet always have a contact shadow (FR-009, SC-005).

**Independent Test**: The edge width in a scene with measured sun is within 25 % of `penumbraM`. The overcast demo scene shows no
sharp cast shadows.

### Tests for User Story 5

- [ ] T052 [P] [US5] `web/app/lib/scene/soft-shadows.test.ts`:
  - light size from `meta.light.softness.penumbraM` and the sun elevation;
  - default without a measured sun;
  - samples 16 on high and 8 on standard;
  - low keeps PCF (no chunk override).

### Implementation for User Story 5

- [ ] T053 [US5] Create `web/app/lib/scene/soft-shadows.ts`: a PCSS shadow-chunk override (blocker search plus a variable-radius
  filter) with the light size uniform. Wire it in `web/app/composables/useThreeStage.ts` and `web/app/lib/scene/match-scene.ts` when
  `quality` has `pcss`.
- [ ] T054 [US5] Find a scene with measured sun (`meta.light.source == "measured"` and `sun` set). If none exists, make a local test
  copy of the demo scene with a sun light from `tools/light_estimate.py` output under `web/data/` (git-ignored). Measure the shadow
  edge width against `penumbraM` with `look_compare.py` (SC-005).
- [ ] T055 [US5] Gates as T021 with `--label after-shadows`. Record in `checks.md`.
- [ ] T056 [US5] PR "feat(viewer): soft shadows from the measured light". Owner verdict in `checks.md`.

**Checkpoint**: All stories delivered or dropped by the owner.

---

## Phase 8: Polish & Cross-Cutting Concerns

- [ ] T057 [P] Old scenes (SC-007): open at least two scenes without `meta.light` and without `cameraLook` at all three levels. No
  console errors and no black, white or noisy figures. Record in `checks.md`.
- [ ] T058 [P] README: describe `quality` effects, `sky`, `film`, `film.*`, `meter`, `mbSamples`, `tools/camera_look.py` and
  `tools/look_compare.py` in the viewer and tools sections of `README.md`.
- [ ] T059 Final owner acceptance (SC-001): `look_compare.py --label final`. The owner rates the 10 moments and the 4 close-ups against
  `before` (≥ 8 of 10 and 4 of 4). Record the result in `checks.md`.
- [ ] T060 Full checks before the last PR: `.venv/bin/python -m unittest discover -s tests`, `pnpm -C web test`, typecheck, lint, every
  file ≤ 500 lines, no images or absolute paths in the diff, and no new binary or downloaded asset: sky, noise and shading are generated
  in code (FR-013).

---

## Dependencies & Execution Order

- **Phase 1 → Phase 2 → US1 → US2 → US4 → US3 → US5 → Phase 8.** The stories are technically independent; the order is the owner's
  wish (judge each before the next). Owner, 2026-12-02, after US2: the camera look (US4) moves before hair and eyes (US3), because sky
  and skin light changed little under the overcast sky and the too clean image is the larger gap.
- US2 and US3 look best under the US1 sky light but work under studio light too, so they stay testable if US1 is dropped.
- US4 depends on nothing in US1–US3. Its `camera_look.py` measures the render with the look off, so run it after the last accepted
  shading story. With US4 before US3 it runs on the US2 state; after US3 run it once more and keep the new values only if they move
  by more than their rounding.
- US5 is independent. Its PCSS also affects the studio pages' sun, if one casts shadows there.
- Inside a story: tests ([P]) first and failing, then modules, then wiring, then gates, then PR.

## Parallel Opportunities

- Phase 2: T004, T005 and T008 in parallel; T006 after T004.
- US1: T013, T014, T015 in parallel; then T016 → T017 → T018 → T019. T020 in parallel with T018.
- US2: T023, T024, T025 in parallel; then T026 → T027/T028.
- US3: T031, T032 in parallel. The hair (T033–T035) and eye (T036) tracks are independent of each other.
- US4: T039–T042 in parallel. The viewer track (T043–T047) and the tool track (T048) are parallel; T049 needs both.

## Implementation Strategy

- **MVP**: Phases 1–2 plus US1 (sky light). It has the largest visible gain and is judged on its own.
- **Incremental**: one PR per story, each with the fidelity report, frame time and before/after sheets. A story the owner rejects is
  reverted and the next one starts from main.
- **Frame-time budget**: if a story pushes standard over 33 ms, its effect moves to high only (R8 matrix) before the PR, and
  `checks.md` says so.
