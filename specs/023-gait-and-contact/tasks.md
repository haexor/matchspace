# Tasks: Gait and contact

**Input**: Design documents from `specs/023-gait-and-contact/` (spec, plan, research R1–R10, data-model, contracts/cli.md, quickstart)

**Tests**: Requested by the project rules: every behaviour change gets tests in a file of its own. They come before the implementation
in each story.

**Organization**: One phase per user story, one PR per story, each judged by the owner on `/compare` before the next.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on unfinished tasks)
- **[Story]**: US1–US4 from spec.md

---

## Phase 1: Setup

**Purpose**: Record file and the baseline scene state.

- [x] T001 Create `specs/023-gait-and-contact/checks.md` with sections: graphify outcome (copy of research R9), baseline (US1), one
  section per story (report verdicts, path bound, fidelity, balance, owner verdict). Numbers only.
- [x] T002 [P] Check that the worktree links `web/data`, `web/models`, `models`, `data/raw`, `data/work` and `.venv` point at the main
  checkout and are git-ignored. `git status` must stay clean.
- [x] T003 [P] Find the `tools/veo_scene.py` arguments of the demo and foul scenes' runs (`specs/018-natural-motion/checks.md`,
  `meta.motion`, `meta.source`) and write them into `checks.md`, so every rebuild uses the same run.

---

## Phase 2: Foundational

**Purpose**: The shared pieces several stories need.

**⚠️ CRITICAL**: US2 and US3 need T004 and T005.

- [x] T004 [P] Extract the two-bone leg solve from `plant_feet` in `tools/foot_planting.py` into `reach_leg(world, side, target,
  lengths)`, which returns the new knee and ankle. It keeps the rules: knee in front of the hip-ankle line, turned at most 45°, reach
  clamped. `plant_feet` calls it. The existing `tests/test_foot_planting.py` must pass unchanged; new edge cases (target out of reach,
  target at the hip) go in `tests/test_reach_leg.py`.
- [x] T005 [P] Create `tools/body_volumes.py` (research R5, data-model "Body volume"):
  - `capsules(joints, lengths)` returns per frame the end points and radii of the 12 parts (head sphere, 11 capsules). Radii come from the bone lengths, scaled by
    stature / 1.75 m.
  - `overlap(a, b)` gives, for two players' capsules in one frame, the deepest overlap (depth, parts, horizontal direction a → b).

  Tests in `tests/test_body_volumes.py`:
  - two players 1 m apart: no overlap;
  - shoulders 0.2 m apart: an overlap of the expected depth;
  - head in shoulder: parts `head` and `trunk`;
  - the radii scale with stature.

**Checkpoint**: shared pieces ready.

---

## Phase 3: User Story 1 - Measure gait and contact (Priority: P1) 🎯 MVP

**Goal**: The motion report gives gait and contact numbers per player and pair, before and after (FR-001 to FR-004).

**Independent Test**: The report on today's demo scene reproduces the baseline (SC-001) and is byte-identical on a second run.

### Tests for User Story 1

- [x] T006 [P] [US1] `tests/test_gait_measure.py`, on a synthetic jog (a path at 3 m/s with ankles that stand still for 38 % of each
  cycle and a pelvis that dips 6 cm at mid-stance) and a synthetic glide (ankles moving with the body):
  - planted share per foot and pace band;
  - slip;
  - bounce and its phase;
  - the share of steps whose cadence agrees within 15 %;
  - jitter, using `motion_signals.jitter` where it fits;
  - `null` for a band with fewer than 4 steps.
- [x] T007 [P] [US1] `tests/test_contact_measure.py`, on two synthetic players:
  - apart: no event;
  - crossing for 5 frames: one event with depth, parts, frames and video time;
  - events sorted deepest first.
- [x] T008 [P] [US1] `tests/test_motion_report_gait.py`:
  - the report has the `gait` and `contact` sections;
  - `--previous` shows before → after;
  - `--contacts N` limits the list;
  - the verdict lines name SC-002 to SC-006 with `ok` or `miss`;
  - `report.json` is byte-identical on two runs.

### Implementation for User Story 1

- [x] T009 [P] [US1] Create `tools/gait_measure.py` (research R7, data-model "Report additions"). It reads the stored motion through
  `check_motion.load` and uses the stance rule `foot_planting.contacts`. At most 500 lines.
- [x] T010 [P] [US1] Create `tools/contact_measure.py`: capsules from T005 for every pair closer than 1.5 m, events deeper than 0.01 m,
  video time from `meta`. It also reads `meta.motion.gait` (largest contact shift and step) when present.
- [x] T011 [US1] Extend `tools/motion_report.py` with the `gait` and `contact` sections, `--contacts N`, the verdict lines and the
  before/after comparison (contracts/cli.md). Keep it at most 500 lines; the printing may move to a helper module.
- [x] T012 [US1] Run `.venv/bin/python tools/motion_report.py web/data/veo-szene-nah-ki --contacts 10` and record the baseline in
  `checks.md`. It must reproduce SC-001 within rounding; if a value differs from research R1, say why. Also note:
  - the contact events deeper than 2 cm with their video times (the moments for the owner);
  - the jitter split into path, legs and arms (input for US4).
- [x] T013 [US1] PR "feat(motion): measure gait and contact". Show the owner the baseline numbers and the contact moments.

**Checkpoint**: baseline recorded; the owner knows where to look.

---

## Phase 4: User Story 2 - Steps carry the body (Priority: P2)

**Goal**: Moving players are carried by their steps, with a planted share that fits the pace, still feet and a bounce in phase (FR-005
to FR-009).

**Independent Test**: Rebuild the demo scene. The report gives `ok` for SC-002, SC-003 and SC-004. The path bound holds (SC-007), the
fidelity report shows `worse: none`, and balance violations are at most 0.66 %. The owner judges a sprint, a jog and a walk on
`/compare`.

### Tests for User Story 2

- [x] T014 [P] [US2] `tests/test_footfalls.py`:
  - **schedule**: on a steady path at 1.4, 3 and 6 m/s, the step rate matches the pace's (research R2) and each foot's duty factor is
    0.60, 0.38 and 0.27 within 0.03;
  - **feet**: they alternate and their footfalls do not overlap;
  - **anchors**: a stance visible in the reading pulls the phase onto it; between two anchors the rate stays within 0.8–1.25 × the
    pace's;
  - **footprints**: on the path at mid-stance, offset sideways by half the step width; the reading's ankle is taken when within 0.25 m;
  - **slow and down**: below 1 m/s and on the ground, no footfalls.
- [x] T015 [P] [US2] `tests/test_footfalls_bounce.py`:
  - **phase**: running is lowest at mid-stance, walking highest at mid-stance;
  - **amplitude**: it grows with pace (3, 6 and 8 cm at 1.4, 3 and 6 m/s);
  - **reach**: the bounce yields where the stance leg cannot reach its footprint with the knee bent at least 5°, and the footprint stays;
  - **standing**: no bounce.
- [x] T016 [P] [US2] `tests/test_scene_feet.py`, on a synthetic moving player:
  - standing feet stay (the slower of heel and toe moves less than 0.01 m per frame; the heel rises about the toe) and the ankle is on
    its footprint while the foot lies flat;
  - swing ankles rise to the pace's lift and land on the next footprint;
  - the upper body keeps its directions;
  - the final limits and balance pass;
  - frames on the ground are left as the fall sequence made them.

### Implementation for User Story 2

- [x] T017 [US2] Create `tools/footfalls.py` (research R2, R3; data-model "Footfall", "Step phase and bounce"). It does the schedule,
  anchors, footprints, swing paths and bounce profile with the reach limit. Gait figures are constants with a source note (general
  knowledge). At most 500 lines.
- [x] T018 [US2] Create `tools/scene_feet.py` with the feet pass (research R4):
  - moving frames (faster than 1 m/s, not down): `footfalls` and `foot_planting.reach_leg`;
  - standing and slow frames: `plant_feet` as today;
  - then the final limits, `pose_selfcontact.keep_arms_out` and `foot_fit.apply`, moved from `scene_poses.py`.
- [x] T019 [US2] Split `tools/scene_poses.fit_poses` into a pose pass (as today up to before `plant_feet`) and a feet pass calling
  `scene_feet`. Keep each player's measured positions for the path bound (data-model "Pose result additions"), and print the gait and
  path-bound lines (contracts/cli.md). Write the counters into `meta.motion.gait`, and make `tools/motion_update.py` carry
  `meta.motion.gait` from the new run into the scene (it copies only `version` and `previous` today). Test that in
  `tests/test_motion_update_gait.py`.
- [ ] T020 [US2] Rebuild the demo scene with `tools/motion_update.py` (arguments from T003). Then run `motion_report --previous`,
  `check_motion`, `fidelity_report --against baseline` (quickstart §2) and the gap check of `tools/scene_fill.py` (no player or ball
  missing in a frame of its appearance, FR-013). Record everything in `checks.md`, including the time of the
  pose step (at most 1.5 × before).
- [ ] T021 [US2] Make `/compare` clips of a sprint, a jog and a walk (quickstart §3) under `data/work/motion/`. PR "feat(motion): steps
  carry the body". Record the owner verdict in `checks.md`.

**Checkpoint**: gliding gone, or the story is reverted.

---

## Phase 5: User Story 3 - Bodies touch but never pass into each other (Priority: P3)

**Goal**: No body part of one player inside another beyond 1 cm, corrected smoothly within the path bound (FR-010).

**Independent Test**: Rebuild the demo and foul scenes. SC-005 gives `ok`, and SC-007 and the fidelity report hold. The owner looks at
the screenshot moment and the three deepest former overlaps.

### Tests for User Story 3

- [ ] T022 [P] [US3] `tests/test_body_contact_volumes.py`, for `keep_bodies_apart`:
  - two players crossing: overlap at most 0.01 m afterwards;
  - shifts shared half and half;
  - no shift above 0.02 m per frame;
  - no player moved beyond 0.15 m (the overlap left at the bound is reported);
  - three crowding players are all apart;
  - players on the ground count too.
- [ ] T023 [P] [US3] `tests/test_selfcontact_other.py`: an arm in another player's trunk turns away at the shoulder by at most 30°; the
  own-trunk rule is unchanged.

### Implementation for User Story 3

- [ ] T024 [US3] Add `keep_bodies_apart` to `tools/body_contact.py` (research R5), using `body_volumes`. Keep the pelvis rule `keep_apart`
  as the first pass.
- [ ] T025 [US3] Extend `tools/pose_selfcontact.py` so the arm turn also works against another player's trunk.
- [ ] T026 [US3] Add the contact pass to `tools/scene_feet.py`, between the pose pass and the feet pass (research R4). Write the counters
  into `meta.motion.gait` and print the contact line.
- [ ] T027 [US3] Rebuild the demo and foul scenes. Run the gates as T020. Make clips of the screenshot moment and the three deepest former
  overlaps. PR "feat(motion): bodies touch but never pass into each other". Record the owner verdict in `checks.md`.

**Checkpoint**: contact accepted, or the story is reverted.

---

## Phase 6: User Story 4 - Steady motion without losing the quick moves (Priority: P4)

**Goal**: Jitter halved; the 018 quick share drops by at most 5 points (FR-011, SC-006).

**Independent Test**: Rebuild the demo scene. SC-006 gives `ok`; the 018 feint candidates are as large as before.

### Tests for User Story 4

- [ ] T028 [P] [US4] `tests/test_path_steady.py`:
  - **path**: a path with added frame noise loses at least half of its jitter;
  - **real moves**: a 0.3 m sidestep in 0.2 s and a stop from 6 m/s within 0.5 s keep their size within 10 %.
- [ ] T029 [P] [US4] `tests/test_wrist_lowpass.py` (only if T012 shows hand jitter above target after US2): noise above 6 Hz drops, a
  feint-like 3 Hz movement keeps its size.

### Implementation for User Story 4

- [ ] T030 [US4] Apply the low-pass of research R6 where the US1 split and the US2 rebuild still show jitter above target:
  - the path in `tools/track_limits.py`;
  - wrists and elbows in `tools/scene_feet.py`.

  If the US2 rebuild already meets SC-006, record that and skip.
- [ ] T031 [US4] Rebuild the demo scene and run the gates as T020, plus the 018 kept measures (`motion_report`). PR "feat(motion): steady
  motion without losing the quick moves". Record the owner verdict.

**Checkpoint**: feature complete.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [ ] T032 [P] README: describe the gait and contact sections of `motion_report`, and the new counters in `meta.motion.gait`, in the
  tools section of `README.md`.
- [ ] T033 Final owner judgement (SC-009): five moments on `/compare` (sprint, jog, walk, duel, screenshot moment); at least 4 of 5 more
  natural. Record it in `checks.md`.
- [ ] T034 Full checks before the last PR:
  - `.venv/bin/python -m unittest discover -s tests`;
  - every file at most 500 lines;
  - no images, clips or absolute paths in the diff.

---

## Dependencies & Execution Order

- **Phase order**: Phase 1 → Phase 2 → US1 → US2 → US3 → US4 → Phase 7. This order is by visible gain; the owner has no preference.
- US2 and US3 both change `scene_feet.py`. US3 inserts its pass between the two passes US2 creates, so it comes after US2.
- US4 depends on the US1 split and on the US2 rebuild. It may turn out unnecessary (T030).
- Inside a story: tests ([P]) first and failing, then modules, then wiring, then rebuild and gates, then PR.

## Parallel Opportunities

| Where | In parallel |
|---|---|
| Phase 2 | T004 and T005 |
| US1 | T006, T007 and T008; then T009 and T010; T011 after both |
| US2 | T014, T015 and T016; then T017 → T018 → T019 |
| US3 | T022 and T023; then T024 and T025; T026 after both |

## Implementation Strategy

- **MVP**: Phases 1–3 (the measurement). It already tells the owner where the motion fails and where the collisions are.
- **Incremental**: one PR per story with the report's before/after and clips. A story the owner rejects is reverted; the next one starts
  from main.
- **Path bound**: if a story needs more than 0.15 m to reach its target, it stops at the bound and `checks.md` says so. The video stays
  the reference.
