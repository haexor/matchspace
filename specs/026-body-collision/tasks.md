# Tasks: Body collision

**Input**: Design documents from `specs/026-body-collision/`:
- spec;
- plan;
- research R1–R11;
- data-model;
- contracts: `body-model.md`, `self-collision.md`, `body-collision-cli.md`;
- quickstart.

**Tests**: The project rules require tests for every behaviour change, each in a file of its own. In each story they come before the
implementation. The Python and TypeScript formulas share the fixture `tests/fixtures/body-model.json`.

**Organization**: One phase per user story and one PR per story. The owner judges each story before the next.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on unfinished tasks).
- **[Story]**: US1–US3 from spec.md.

---

## Phase 1: Setup

**Purpose**: The record file and the worktree's local links.

- [x] T001 Create `specs/026-body-collision/checks.md`. It holds numbers only, one section each for:
  - the graphify outcome (copy of the research R1 table);
  - the fit of the body model per preset (US1, SC-007);
  - the baseline (US1);
  - the correction (US2);
  - the viewer (US3).
- [x] T002 Prepare the worktree for local runs (all links git-ignored, none committed):
  - `.venv` as a link to the main checkout's environment;
  - `pnpm -C web install`;
  - `web/data` and `web/models` as links to the main checkout's folders.
  Check with `git status` that nothing new is tracked.

---

## Phase 2: Foundational

**Purpose**: The test helper the removed module leaves behind, and the shared fixture.

- [x] T003 [P] Move the standing test pose `standing` from `tests/test_pose_selfcontact.py` into `tests/helpers.py`, and import it from
  there in:
  - `tests/test_pose_selfcontact.py`;
  - `tests/test_body_volumes.py`;
  - `tests/test_contact_measure.py`.
  This frees the removal of `pose_selfcontact` in US2.
- [x] T004 [P] Create `tests/fixtures/body-model.json` ([contract body-model](contracts/body-model.md), "Placing it on a player"). It
  holds a small body model with:
  - one tapered capsule per leg part;
  - one hand with `share` beyond 1;
  - the three trunk capsules;
  - the head sphere.
  It also holds joint sets of a few frames, and the expected `k`, end points, radii and pair depths. Choose the joints so that every
  expected value can be worked out by hand:
  - two parallel thighs 10 cm apart with radii 0.06 → depth 0.02;
  - crossing shins at a right angle;
  - a hand at the head sphere;
  - a forearm through the waist capsule.

**Checkpoint**: the shared fixture exists; both languages test against it.

---

## Phase 3: User Story 1 - See where body parts pass through each other (Priority: P1) 🎯 MVP

**Goal**: The body model per preset, fitted to the template figure, and one measurement over every pair that may not touch: in the build's
final check, as a tool on a built scene, and in the viewer's figure check. Baseline numbers on the demo scene.

**Independent Test**: build the templates, run `tools/body_collision.py web/data/veo-szene-nah-ki --measure` and the viewer's figure check.
Expected: every player is measured; the leg pairs are found; both places give the same counts; the fit reaches SC-007.

### Tests for User Story 1

- [x] T005 [P] [US1] Tests in `tests/test_template_body.py` on synthetic point clouds (the numpy part of `template_body.py`, no Blender):
  - a cylinder of radius 5 cm along a segment gives a capsule with radii 0.05 ± 0.002;
  - a cone gives a tapered capsule whose radii follow it;
  - an elliptic cylinder (half-width 0.16 m, half-depth 0.10 m) gives three trunk capsules of radius 0.10 ± 0.005 whose ends reach the
    sides;
  - points on a sphere give the head sphere;
  - the fit report gives `within1cm` and `outward95` as defined in [data-model](data-model.md) ("share ≥ 0.95, outward ≤ 0.01").
- [x] T006 [P] [US1] Tests in `tests/test_body_model.py`, against `tests/fixtures/body-model.json`:
  - `k` from the leg;
  - limb ends between the joints, and the hand beyond the wrist;
  - trunk ends from the hip line at the pelvis and the shoulder line at the chest, interpolated;
  - head centre and the head scale;
  - every pair depth equal to the fixture (1e-6);
  - the contact table: every pair of parts is either in `touch` or checked. The `touch` list is exactly the joints of research R10.
- [x] T007 [P] [US1] Tests in `tests/test_self_collision.py` on a small synthetic scene folder (`meta.json` and one pose chunk):
  - frames above the tolerance (0.01) and the deepest overlap per player and pair;
  - the totals;
  - a player whose preset has no body model is listed under `skipped` and not counted;
  - poses with no overlap give zero.
- [x] T008 [P] [US1] Tests in `web/app/lib/scene/body-model.test.ts`: the same fixture gives the same `k`, ends, radii and depths as in
  Python (1e-6). Read the JSON from `tests/fixtures/` relative to the repository root.
- [x] T009 [P] [US1] Extend `tests/test_template_preset.py`:
  - a figure stamped with a body model lists `bodyModel` in the listing;
  - one stamped without it lists none.
  Extend `fake_glb` with the extras.
- [x] T010 [P] [US1] Tests in `tests/test_check_motion_body.py`:
  - the rule "Body part in body part" counts a player-frame with crossing thighs;
  - it names the pair in the listing;
  - it ignores a frame with thighs 1 cm into each other (touching).

### Implementation for User Story 1

- [x] T011 [US1] Create `tools/template_body.py` (research R2, [contract body-model](contracts/body-model.md)):
  - **numpy fit functions**: tapered capsule chains for limb parts, trunk capsules, an upright head capsule chain and the fit report.
    Stations use the adopted 70th percentile (60th for the head) of the distance from the axis in a band around each station.
  - **Blender part**: the vertices weighted ≥ 0.5 to each part's bone; the template's rest joints as the 20-joint skeleton.
    - map the rig bones as `web/app/lib/scene/pose-driver.ts` `BONE` does: `lHip` = head of `thigh_l`, `lKnee` = head of `calf_l`,
      `lAnkle` = head of `foot_l`, `lShoulder` = head of `upperarm_l`, `lElbow` = head of `lowerarm_l`, `lWrist` = head of `hand_l`, and so on;
    - take heel, toe and the hand's end from the foot's and hand's vertices, and check them against how `pose-driver.ts` turns foot and hand.
  - **Output**: the object of the contract: `version` 1, `legLength`, `parts`, `touch`, `fit`.
  - Keep the file under 500 lines.
- [x] T012 [US1] Call `template_body` in `tools/template_blender.py` on the full body, before `template_garments.build` removes the covered
  faces. Print the fit per part and write the model to `SPEC["output"] + ".body.json"`.
- [x] T013 [US1] In `tools/template_build.py`:
  - unlink a stale `.body.json` before the build;
  - read it after the build;
  - stamp it into `asset.extras.bodyModel`;
  - return it from `describe`;
  - list it as `bodyModel` in `built_figures`.
  Add `template_body.py` to `FINGERPRINT_TOOLS` in `tools/template_preset.py`.
- [ ] T014 [US1] Rebuild the five presets into `data/work/player-body` (outside nix develop, absolute `--out` and `--work`). Record the fit
  per preset and part in `checks.md`. If a part misses SC-007, adjust the fit (percentile, bands) before going on.
- [x] T015 [US1] Create `tools/body_model.py` ([contract body-model](contracts/body-model.md), research R3, R8, R10):
  - `load(listing, preset)`;
  - `preset_of(meta, entity, listing)`, the same choice as `web/app/lib/scene/presets.ts`;
  - the contact table;
  - `place(model, joints, k)` for frames (T, 20, 3);
  - `depths(placed, pairs)`: the depth `r_a + r_b − d` per frame and pair, using `segment_geometry` and the largest radius sum among tied
    closest-point pairs.
- [x] T016 [US1] Create `tools/self_collision.py`: `measure(scene_dir, listing)` returns the self-collision measure of the data model
  (`tolerance` 0.01, `players[]`, `total`, `skipped`). Read the pose chunks as `tools/check_motion.load` does.
- [x] T017 [US1] Create `tools/body_collision.py` with `--measure`, `--players`, `--json` ([contract body-collision-cli](contracts/body-collision-cli.md)).
  - Exit 1 when no preset of the scene's players has a body model, with the hint to `tools/template_build.py`.
  - The correction mode follows in US2.
- [x] T018 [US1] In `tools/check_motion.py`, replace the rule "Arm in trunk" with "Body part in body part" ([contract self-collision](contracts/self-collision.md)):
  - a frame counts when any forbidden pair is deeper than 0.01;
  - the value is the deepest overlap in cm;
  - the listing names the pair;
  - players without a model are named once as skipped.
  Remove the import of `pose_selfcontact` there, and update the docstring.
- [x] T019 [P] [US1] Add `bodyModel` to the type of a built preset in `web/app/lib/scene/presets.ts`.
- [x] T020 [US1] Create `web/app/lib/scene/body-model.ts` with the same placing and depths as `tools/body_model.py`. Input: the figure's
  joints (the `P`, `J` that `setPose` receives) and `k` from the figure's fit.
- [x] T021 [US1] Create `web/app/lib/scene/self-collision.ts` and call it from `web/app/lib/scene/figure-check.ts`:
  - per figure and checked frame, the depths of every forbidden pair;
  - `selfCollision` per figure with frames above 0.01 and the deepest overlap per pair ([contract self-collision](contracts/self-collision.md)).
  Keep `figure-check.ts` under 500 lines (the measure lives in its own module).
- [x] T022 [US1] Print the figures' `selfCollision` next to the garment check in the `--penetration` output of `tools/viewer_shot.py`.
  Extend its test in `tests/test_viewer_shot.py`.
- [x] T023 [US1] Baseline on the demo scene, with the templates of T014 (overlay as in 025):
  - `tools/body_collision.py --measure`, `tools/check_motion.py` and `tools/viewer_shot.py --penetration`;
  - record per pair the frames and the deepest overlap in `checks.md`;
  - check that the build check and the viewer agree within the frames the viewer samples.
- [x] T024 [US1] Run all tests, lint and typecheck. Open the PR for US1 with numbers only. After merging, rebuild the presets on main.

**Checkpoint**: one measurement over every pair, the same in the build and the viewer; the owner sees the baseline.

---

## Phase 4: User Story 2 - No body part through another in the built scene (Priority: P2)

**Goal**: The correction over a player's motion (research R4–R7), wired into the scene build and the girth step. It replaces
`pose_selfcontact`.

**Independent Test**: correct a copy of the demo scene and compare before and after. Targets:
- no player-frame over 1 cm;
- frame change ≤ 1 cm (99 %) and ≤ 3 cm;
- no extra foot slip;
- bone lengths < 1 mm, limits not more often hit;
- fidelity ≤ 2 % worse;
- under 1 minute.
Then the clips go to the owner.

### Tests for User Story 2

- [x] T025 [P] [US2] Tests in `tests/test_collision_solver.py` on synthetic motions of one player (25 fps), with the fixture's model:
  - **swing leg crossing**: a swing leg crossing through the standing leg for 0.4 s → no pair deeper than 0.01 afterwards; the frame change
    stays ≤ 0.01 m at the 99th percentile and ≤ 0.03 m everywhere;
  - **standing foot**: ankle, heel and toe of a standing foot keep one position during each stand;
  - **arms**: a forearm through the waist ends outside; a hand into the head ends touching;
  - **no overlap**: the motion comes back bit for bit;
  - **window ends**: the correction is zero at both ends of a window;
  - **bones and limits**: bone lengths change by less than 0.001 m; `pose_limits.limit_directions` holds afterwards;
  - **not removable**: an overlap the limits cannot remove is reported in `left`.
- [x] T026 [P] [US2] Tests in `tests/test_body_collision.py` on a small synthetic scene folder:
  - the correction writes the pose chunks and `meta.bodyCollision` (fields of the correction report in data-model);
  - a second run changes nothing;
  - `--players` limits it to those players;
  - `--dry-run` writes nothing;
  - exit status 1 without any body model, 2 for wrong arguments.

### Implementation for User Story 2

- [x] T027 [US2] Create `tools/collision_solver.py` (research R4–R6):
  - **Windows**: frames over the tolerance, widened by 1 s, merged.
  - **Unknowns**: corrections of every joint but the pelvis.
  - **Residuals with named weights**:
    - overlap `max(0, r_a + r_b − 0.01 − d)`;
    - bone length;
    - closeness, weighted higher at the trunk, neck and head;
    - first and second differences over time;
    - one correction per foot per stand (`foot_planting.contacts`), feet on the ground;
    - zero at the window ends.
  - **Solve**: an analytic sparse Jacobian and `scipy.optimize.least_squares(method="trf")`.
  - **Afterwards**: `pose_limits.directions_of`, `limit_directions` and `build` with the player's lengths; at most three rounds.
  - **Returns**: the poses and the numbers of the correction report.
  - Move the residuals into a module of their own if the file nears 500 lines.
- [x] T028 [US2] Add the correction mode to `tools/body_collision.py` ([contract body-collision-cli](contracts/body-collision-cli.md)):
  - per player: preset, model, solver;
  - write the pose chunks atomically;
  - write `meta.bodyCollision`: before, after, `jointChange`, `frameChange`, `footSlip`, `boneLength`, `limitsHit`, `left`, `seconds`;
  - print a summary.
- [x] T029 [US2] Wire it into the scene build:
  - remove `pose_selfcontact.keep_arms_out` from `tools/scene_poses.py`;
  - call the correction in `tools/scene_output.py` `finish_scene` after `meta.json` is written and before `report`, so `check_motion`
    reports the corrected scene;
  - `tools/motion_update.py` reaches it through the same path; check this and test it in `tests/test_motion_update.py`.
- [x] T030 [US2] In `tools/body_girth.py`, after writing `entities[].figure`, call the correction with `--players` for the players whose
  figure changed. Test it in `tests/test_body_girth.py`.
- [x] T031 [US2] Remove `tools/pose_selfcontact.py` and `tests/test_pose_selfcontact.py`:
  - take it out of the module list in `tests/test_atomic_write.py`;
  - replace the README's section on it (around line 217) with the body collision step.
- [x] T032 [US2] Correct the demo scene through `tools/motion_update.py`, so the motion before stays as the ghost; on a copy, if the update
  needs the build inputs. Then:
  - record the correction report and the `check_motion` result in `checks.md` against SC-001–SC-005 and SC-010;
  - run `tools/fidelity_report.py veo-szene-nah-ki --against baseline` and record the change (SC-006).
- [x] T033 [US2] If a target is missed, tune the weights and the window margin in `tools/collision_solver.py` (named constants, each with
  its reason), and run T032 again. Record each try in `checks.md`.
- [ ] T034 [US2] Write the clips for the owner under `data/work/body-collision/`:
  - **what**: crossing steps, arms in front of the body, hands at the head (choose the players from the baseline listing);
  - **how**: `/compare` with the previous motion as the ghost, speed 0.25, four camera angles.
  The owner judges them (SC-009); record the verdict in `checks.md`.
- [x] T035 [US2] Run all tests, lint and typecheck. Open the PR for US2 with numbers only. After merging, correct the scenes on main with
  the tool.

**Checkpoint**: no part through another in the built scene; the owner's verdict on the clips.

---

## Phase 5: User Story 3 - The viewer shows what the build corrected (Priority: P3)

**Goal**: Template figures in the viewer without their own skull check of the arms; the figure check confirms the built correction.

**Independent Test**: the viewer's figure check on the corrected demo scene: no pair over 1 cm without the skull check, and the frame time
not higher.

### Tests for User Story 3

- [ ] T036 [P] [US3] Test in `web/app/lib/scene/template.test.ts` (or the existing template tests): a template figure is attached without
  a skull (`AttachOptions.skull` null). The previous figure (`avatar.js`, the fallback while no template is built) keeps its skull check:
  it has no body model.

### Implementation for User Story 3

- [ ] T037 [US3] In `web/app/lib/scene/template.ts`, stop measuring and passing the skull for template figures. Remove whatever is then
  unused in `pose-driver.ts`. Keep `head-clearance.ts` for `avatar.js`, and note that in research R7.
- [ ] T038 [US3] Run the viewer's figure check on the corrected demo scene (`tools/viewer_shot.py --penetration`) and measure the frame
  time before and after on the same machine. Record both in `checks.md` (SC-008).
- [ ] T039 [US3] Run all tests, lint and typecheck. Open the PR for US3 with numbers only.

**Checkpoint**: the viewer draws the corrected body without a second correction.

---

## Phase 6: Polish & Cross-Cutting Concerns

- [ ] T040 [P] README: a section on the body model and the body collision tool:
  - where it runs in the scene pipeline (end of the build, the girth step);
  - how to measure a scene;
  - the rule "Body part in body part" of `check_motion`.
- [ ] T041 Check that every new or touched file stays under 500 lines, that no file holds local absolute paths, and that `specs/026-body-collision/`
  records all numbers.

---

## Dependencies & Execution Order

- **Setup (T001–T002)** first.
- **Foundational (T003–T004)**: both [P]. T004 is needed by T006, T008 and T025.
- **US1 (T005–T024)**:
  - tests T005–T010 [P] before the implementation;
  - template part T011 → T012 → T013 → T014;
  - tools T015 → T016 → T017 → T018;
  - viewer T019 → T020 → T021 → T022;
  - T023 needs T014, T018 and T022; T024 last.
- **US2 (T025–T035)**: after the owner has seen US1. Tests T025–T026 [P] first; then T027 → T028 → T029–T031 → T032 → T033 → T034 → T035.
- **US3 (T036–T039)**: after US2 is merged (the viewer check needs corrected scenes).
- **Polish (T040–T041)**: alongside the last story.

## Parallel Example: User Story 1

```text
Together: T005 (fit tests), T006 (model tests), T007 (measure tests), T008 (viewer model tests), T009 (listing test), T010 (check rule test)
Then:     T011 → T012 → T013 → T014 (template)  while  T015 → T016 → T017 → T018 (tools)  and  T019 → T020 → T021 → T022 (viewer)
Then:     T023 → T024
```

## Parallel Example: User Story 2

```text
Together: T025 (solver tests), T026 (tool tests)
Then:     T027 → T028 → T029, T030, T031 → T032 → T033 → T034 → T035
```

## Implementation Strategy

1. **US1 (MVP)**: the body model and one measurement. The owner sees, for the first time, every pair (leg against leg included), and every
   later step has its baseline.
2. **US2**: the visible change, judged by the owner on clips; tuned until the targets hold.
3. **US3**: the viewer drops its own correction for template figures.

Each story is its own PR; the owner judges each before the next.
