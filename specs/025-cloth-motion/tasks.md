# Tasks: Cloth motion

**Input**: Design documents from `specs/025-cloth-motion/`:
- spec;
- plan;
- research R1–R10;
- data-model;
- contracts: `template-cloth.md`, `viewer-switch.md`, `cloth-report.md`;
- quickstart.

**Tests**: The project rules require tests for every behaviour change, each in a file of its own. In each story they come before the
implementation.

**Organization**: One phase per user story and one PR per story. The owner judges each story before the next.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on unfinished tasks).
- **[Story]**: US1–US4 from spec.md.

---

## Phase 1: Setup

**Purpose**: The record file, the engine package, the worktree links.

- [x] T001 Create `specs/025-cloth-motion/checks.md`. It holds numbers only, with one section each for:
  - the graphify outcome (copy of research R10);
  - the benchmark (research R1 table);
  - the baseline (US1);
  - each story (report verdicts, garment check, frame time, owner verdict).
- [x] T002 [P] Link the worktree's git-ignored inputs to the main checkout, as in earlier features: `web/data`, `web/models`, `data/work`
  and `.venv`. `git status` must stay clean.
- [x] T003 [P] Add `jolt-physics` 1.1.2 (exact version) to `web/package.json` and update `web/pnpm-lock.yaml` with
  `pnpm -C web add jolt-physics@1.1.2`, inside nix develop. Check that `pnpm -C web generate` serves the `.wasm` file: Vite asset handling
  of `jolt-physics/wasm`.

---

## Phase 2: Foundational

**Purpose**: The shared pieces every later story needs.

**⚠️ CRITICAL**: US2–US4 need T004–T007. US1 needs T004 and T005.

- [x] T004 [P] Add the `cloth` effect to `QualityEffects` and `LEVELS` in `web/app/lib/scene/quality.ts`: high and standard true, low false
  (contracts/viewer-switch.md). Extend `web/app/lib/scene/quality.test.ts`.
- [x] T005 [P] Parse `cloth=0|1` into `cloth: boolean | null` in `web/app/lib/query.ts`, following `film`: null when the address does not
  say. Add the cases to the query tests in the existing test file of `query.ts`.
- [x] T006 [P] Create `web/app/lib/scene/cloth/cloth-time.ts` (research R6), a pure function
  `advance(state, sceneTime, playing): { steps: number, reset: boolean }`:
  - fixed rate 30 Hz;
  - at most 3 steps per frame;
  - reset on a jump of more than 0.1 s or on any backwards time;
  - no steps while paused or when the time is unchanged.

  Tests in `cloth-time.test.ts`: forward play, pause, single frame step, seek forward, seek backward, playing backwards, a long frame (cap
  of 3).
- [x] T007 [P] Create `web/app/lib/scene/cloth/cloth-world.ts` (research R1), a thin wrapper of Jolt:
  - load the WebAssembly module once;
  - one physics system;
  - per garment, a soft body created from a cloth mesh with `mUpdatePosition = false`, skinned constraints from the `_MAXDIST` and
    back-stop values, and inverse mass 0 where `_MAXDIST` is 0;
  - kinematic capsules per body capsule;
  - `skin(root, jointMatrices, hard)` with `SkinVertices`;
  - `step(dt)`;
  - `points(out: Float32Array)`, which reads the points through the heap, in the original vertex order: keep the map Jolt's `Optimize`
    applies;
  - `dispose()`.

  Tests in `cloth-world.test.ts`, running Jolt in Node on a synthetic tube with two joints:
  - a hard skin places the points exactly on the skinned places;
  - after steps, no point is beyond its maximum distance plus 1 mm;
  - points with maximum distance 0 stay on their skinned place;
  - edge length over rest length stays within 0.85–1.20 for a swinging joint;
  - dispose frees the bodies.

**Checkpoint**: the engine runs and is tested in Node; the switch and the time rules exist.

---

## Phase 3: User Story 1 - Measure the kit's motion (Priority: P1) 🎯 MVP

**Goal**: one report on the kit's motion per scene, with cloth off and on side by side (FR-013, FR-014). Its numbers with cloth off are
the baseline.

**Independent Test**:
- run `--cloth-report` on the demo scene with cloth off;
- every number of contracts/cloth-report.md is there;
- swing is about 0;
- `shortsInShirt` and `bodyThrough` match `--penetration` on the same frames.

### Tests for User Story 1

- [x] T008 [P] [US1] Tests in `web/app/lib/scene/cloth/cloth-report.test.ts` on synthetic point tracks:
  - the peak after a stop event is the swing;
  - settling is the time to below 20 % of the peak;
  - the 95th percentile and the maximum of the distance from the bound place;
  - stretch relative to the bound kit's edges;
  - the region split: hem, sleeves, shorts legs, held by `_MAXDIST` and garment.
- [x] T009 [P] [US1] A test in `tests/test_viewer_shot_cloth.py` for the result handling of `--cloth-report`, on a canned RESULT.json:
  - the table has both runs side by side;
  - the exit code is 0 or 1 by SC-001 and SC-004.

### Implementation for User Story 1

- [x] T010 [US1] Create `web/app/lib/scene/cloth/cloth-report.ts` (research R8). Per player and region it gives swing, settle, distance and
  stretch, measured on the garment's render vertices against their bound (skinned) places.
  - Stops and turns are taken from the root's track: speed falling by more than 1.5 m/s within 0.3 s, or heading changing by more than
    45° within 0.3 s.
  - Before the cloth meshes exist (US2), the regions are taken from the render garment's height above its hem.
  - It uses `runFrames` of `web/app/lib/scene/figure-frames.ts` with step 1.
  - Cost: the cloth step time (0 with cloth off) and the frame time from `frame-meter.ts`.
- [x] T011 [US1] Expose `window.__clothReport(options)` with `check=1` (as `__figureCheck`, `web/app/lib/query.ts` and the match page).
  It runs the cloth report plus the garment check on the same frames, and returns the JSON of contracts/cloth-report.md for the current
  `cloth` setting.
- [x] T012 [US1] Add `--cloth-report RESULT.json` to `tools/viewer_shot.py`:
  - run the report with `cloth=0` and `cloth=1`;
  - write both into RESULT.json;
  - print a side-by-side table per player and region, then the totals;
  - exit 0 or 1 by SC-001 and SC-004.

  Keep `viewer_shot.py` under 500 lines by putting the report handling into `tools/viewer_cloth.py` if needed.
- [x] T013 [US1] Run the baseline on `veo-szene-nah-ki` with cloth off (`data/work/cloth-report-base.json`). Record the numbers in
  `checks.md`. The garment check numbers must match `--penetration` on main: 3 players shorts through the shirt, at most 4.2 mm.
- [x] T014 [US1] Open the PR for US1 with the numbers only.

**Checkpoint**: the baseline exists; the owner has seen the numbers.

---

## Phase 4: User Story 2 - The kit moves like fabric (Priority: P1)

**Goal**:
- with cloth on, hem, sleeves and shorts legs trail and settle, and the held parts stay;
- the shorts stay under the shirt by construction;
- with cloth off, nothing changes (FR-001–FR-008, FR-012, SC-001–SC-004, SC-006, SC-007).

**Independent Test**:
- side-by-side clips of single players, cloth off and on;
- the cloth report for them: swing 1–4 cm at the hem, settling within 0.5 s, held parts within 3 mm, no shorts through the shirt, limits
  0.

### Tests for User Story 2

- [x] T015 [P] [US2] Tests in `tests/test_template_cloth.py` on synthetic meshes:
  - the maximum-distance ramp: 0 on held parts, rising along the geodesic distance to the hem value;
  - the covered flag: 1 above the shirt hem, 0 from TUCK_FADE below;
  - the capsule fit: the radius is the 80th percentile of the distances from the segment;
  - the degenerate-triangle check: no edge under 5 mm, no angle under 10°.
- [x] T016 [P] [US2] Tests in `web/app/lib/scene/cloth/cloth-binding.test.ts`:
  - a render vertex on the cloth mesh reproduces its rest position exactly;
  - moving the cloth mesh rigidly moves the bound vertices rigidly;
  - shorts covered by the shirt are bound to the shirt's cloth mesh with a negative offset of at least 3 mm;
  - over TUCK_FADE below the hem the two bindings blend;
  - the binding is cached per geometry pair.
- [x] T017 [P] [US2] Tests in `web/app/lib/scene/cloth/cloth-player.test.ts`, with Jolt in Node and a synthetic skeleton:
  - switching on resets to the bound place;
  - switching off gives the bound positions at once;
  - a stop of the root makes the free points swing forward and settle;
  - a seek resets.

### Implementation for User Story 2

- [x] T018 [US2] Create `tools/template_cloth.py`, which runs in Blender and is called at the end of `build` in
  `tools/template_garments.py`:
  - **Cloth meshes**: for `shirt`, `shirtLong` and `shorts`, cut from `surface(body, subdivide=0)` with the same fields and hanging
    profiles as `make_garment`, single layer, no solidify. Weights by the same transfer, with `template_hem` for the shirt and the shorts
    rule of `template_garments` for the shorts. Delete the loose points.
  - **`_MAXDIST`**: 0 at collar, shoulders and waistband; along the geodesic distance up to 4 cm at the hem, 3 cm at the sleeve ends and
    3 cm at the shorts legs (data-model).
  - **`_COVERED`** for the shorts: 1 where the shirt covers them at rest, 0 from TUCK_FADE below the shirt hem.
  - **Nodes**: hidden `Cloth_<garment>` nodes on the rig, exported with custom attributes (check the glTF exporter's attribute export).
  - **Capsules**: fitted per bone from the body (research R4), written for `template_preset.py`.
  - **Log**: the moving points per garment, at most 1000 each (data-model validation). Print the counts in the build log.
- [x] T019 [US2] Write the capsules into `presets.json` and add `template_cloth.py` to `FINGERPRINT_TOOLS` in `tools/template_preset.py`.
  Extend `tests/test_template_preset.py`. (Capsules dropped after the owner's review, research R11; the fingerprint input stays.)
- [x] T020 [US2] Rebuild the five presets in the worktree's `data/work/player` (outside nix develop). Check the glb nodes, the attributes
  and the presets capsules against contracts/template-cloth.md, and the point counts. Record them in `checks.md`.
- [x] T021 [US2] Create `web/app/lib/scene/cloth/cloth-binding.ts` (research R2, R3):
  - per pair of render geometry and cloth mesh, closest triangle, barycentric weights and normal offset, from the rest pose, using the
    grid of `penetration.ts`;
  - for the shorts, the source per vertex: shirt cloth mesh where `_COVERED` is 1, the shorts cloth mesh where it is 0, blended
    between;
  - `apply(binding, clothPoints, out)` for the CPU path;
  - the binding is cached like `tuckUnder`.
- [x] T022 [US2] Create `web/app/lib/scene/cloth/cloth-player.ts`, one player's cloth:
  - soft bodies for the worn shirt (or long shirt) and the shorts' legs;
  - capsules from the preset;
  - `update(sceneTime, playing, boneMatrices, root)` uses `cloth-time.ts`, then `skin` (hard on reset) and `step`;
  - it writes the cloth points into a float data texture per garment;
  - `bound()` and `simulated()` levels with a 0.3 s blend.
- [x] T023 [US2] Create `web/app/lib/scene/cloth/cloth-material.ts`. It patches the garment material (`onBeforeCompile`) so that, with
  cloth on, the vertex position and normal come from the binding applied to the data texture instead of skinning. With cloth off, the
  original shader runs unchanged. Test the shader text patch in `cloth-material.test.ts`, as earlier shader patches are tested.
- [x] T024 [US2] Attach the cloth per figure in `web/app/lib/scene/template.ts`, next to `tuckUnder`:
  - only when the template has cloth nodes and `QualityEffects.cloth` and the switch are on;
  - hide the `Cloth_*` nodes;
  - dispose with the figure (`figure-dispose.ts`).
- [x] T025 [US2] Drive the cloth from the scene loop (`web/app/lib/scene/match-scene.ts`) after the pose is set each frame, with the scene
  time and the playing state. Do the same on the player page and the compare page.
- [x] T026 [US2] Make `web/app/lib/scene/figure-check.ts` measure the cloth-moved garments through the CPU path of `cloth-binding.ts`
  when cloth is on. With cloth off its result must stay exactly as today (SC-007).
- [x] T027 [US2] Add the switch to the viewer's controls, following `CameraLookPanel.vue`:
  - a `ShadcnSwitch` labelled `viewer.cloth.label`, applied on selection and kept in local storage;
  - disabled with `viewer.cloth.unavailable` where the level does not offer it;
  - the address `cloth` wins over the stored choice.

  If the engine fails to load, show the toast `viewer.cloth.loadFailed` and keep the bound kit. Add the texts to the German and English
  locales.
- [x] T028 [US2] Add the MIT notices of Jolt Physics and JoltPhysics.js to the viewer's third-party licence information (research R9).
- [x] T029 [US2] Run the cloth report with the new templates (`data/work/web-cloth` overlay as in step 1). Record in `checks.md` against
  SC-001–SC-004 and SC-007.
- [x] T030 [US2] Tune `_MAXDIST`, the back stop and the iterations within the research R4 ranges, if the report misses SC-003. Rebuild,
  rerun, and record each round in `checks.md`.
- [ ] T031 [US2] Write side-by-side clips (cloth off and on) of 3–4 players with stops, turns and kicks under `data/work/`, via
  `--page compare --clip`. The owner judges them (SC-006); record the verdict in `checks.md`.
- [ ] T032 [US2] Open the PR for US2 with the numbers only, and rebuild the presets on main after merging.

**Checkpoint**: cloth for one player and the owner's verdict.

---

## Phase 5: User Story 3 - The whole scene in real time (Priority: P2)

**Goal**: all players with cloth on within the 022 frame-time targets; level of detail without visible jumps (FR-011, SC-005).

**Independent Test**: frame time of the demo scene with cloth on, at standard and high, on the owner's laptop (NVIDIA); the cost per
player from the report.

### Tests for User Story 3

- [ ] T033 [P] [US3] Tests in `web/app/lib/scene/cloth/cloth-lod.test.ts`:
  - the nearest-N ranking by size on screen;
  - hysteresis, so a player at the edge does not flip each frame;
  - the 0.3 s blend weights.

### Implementation for User Story 3

- [ ] T034 [US3] Create `web/app/lib/scene/cloth/cloth-lod.ts`: rank players by projected size each frame, simulate the nearest N (12 at
  standard; all at high when offline rendering), and blend the others to bound. Wire it into the scene loop.
- [ ] T035 [US3] Measure the frame time with `--frame-time --headed --prime --windows 3` at standard and high with `cloth=1`, and with
  `cloth=0`. Record in `checks.md`.
- [ ] T036 [US3] Only if the cloth step time exceeds 8 ms per frame or SC-005 fails: move `cloth-world` into a Web Worker
  (`web/app/lib/scene/cloth/cloth-worker.ts`). Bone matrices go in and cloth points come out as transferable buffers, with one frame of
  latency. Remeasure.
- [ ] T037 [US3] Record the cost per simulated player and an estimate for phones (×4 slower CPU) in `checks.md`. Open the PR for US3.

**Checkpoint**: the whole scene in real time.

---

## Phase 6: User Story 4 - Robust under seeking, pausing and cuts (Priority: P2)

**Goal**: the kit never explodes, leaves its limits, disappears or jumps while the owner seeks, pauses, steps, changes scenes or switches
cloth (FR-010, SC-004).

**Independent Test**: `--cloth-report --seeks` on the demo scene exits 0, with all limits 0 over the scripted sequence.

### Tests for User Story 4

- [ ] T038 [P] [US4] Tests in `web/app/lib/scene/cloth/cloth-player.test.ts` (extend):
  - a player entering or filled in starts bound;
  - a data jump of the root of more than 1 m resets;
  - switching cloth on and off repeatedly never leaves the limits.

### Implementation for User Story 4

- [ ] T039 [US4] Add the scripted sequence to `cloth-report.ts` and to `--seeks` in the report handling. The sequence is:
  1. seek forward and back;
  2. pause for 2 s;
  3. 10 single frame steps;
  4. play backwards for 1 s;
  5. a scene change and back;
  6. switch off and on.

  Check every shown frame for points beyond the maximum distance, stretch over the limit and missing garments.
- [ ] T040 [US4] Reset per player on entries, scene filling and root jumps in `cloth-player.ts`.
- [ ] T041 [US4] Run `--cloth-report --seeks` on the demo scene and the foul scene. Record in `checks.md` and open the PR for US4.

**Checkpoint**: robust in daily use.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [ ] T042 [P] Document the cloth (switch, report, build parts, licence) in `web/README.md` and in the template build's documentation.
- [ ] T043 [P] Check every new and changed file for 500 lines and for references to agents, and run the full test suites
  (`unittest`, `pnpm -C web test`, lint).
- [ ] T044 Update the project memory on cloth (engine, values, verdicts) after the last PR.

---

## Dependencies & Execution Order

- **Setup (T001–T003)**: no dependencies.
- **Foundational (T004–T007)**: after setup. T004, T005, T006 and T007 can run in parallel.
- **US1 (T008–T014)**: after T004 and T005. It does not need the engine (cloth off).
- **US2 (T015–T032)**: after Foundational and the owner's look at US1.
  - Order: T018–T020 (build) before T021–T026 (viewer), and T027–T028 alongside.
- **US3 (T033–T037)**: after US2 is judged.
- **US4 (T038–T041)**: after US2; it can run alongside US3, but is merged after it.
- **Polish**: after the stories.

## Parallel Example: User Story 2

```text
Together: T015 (build tests), T016 (binding tests), T017 (player tests)
Then:     T018 → T019 → T020 (build) while T027 (switch UI) and T028 (licence) go in parallel
Then:     T021 → T022 → T023 → T024 → T025 → T026
```

## Implementation Strategy

1. **MVP**: Setup, Foundational, US1. The baseline report goes to the owner.
2. **US2**: the visible change, with the owner's verdict on clips. If it misses SC-003, the values are tuned (T030) before US3.
3. **US3**: real time for the whole scene. The worker comes only if the measurement needs it.
4. **US4**: robustness, then polish.
