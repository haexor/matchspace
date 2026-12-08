# Tasks: Natural body

**Input**: Design documents from `specs/027-natural-body/`:
- spec;
- plan;
- research R1–R11;
- data-model;
- contracts: `joint-ranges.md`, `naturalness-report.md`, `viewer.md`;
- quickstart.

**Tests**: The project rules require tests for every behaviour change, each in a file of its own. In each story they come before the
implementation. Python and TypeScript share the fixture `tests/fixtures/joint-angles.json`.

**Organization**: One phase per user story and one PR per story. The owner judges each story's numbers and clips before the next. The
method of US3 is fixed only after the US1 numbers (R8).

**Owner decisions**: on 2026-12-06 the owner accepted the plan and R10. The running patterns in `tools/motion_clips.py` stay as the
fill-in.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on unfinished tasks).
- **[Story]**: US1–US4 from spec.md.

---

## Phase 1: Setup

**Purpose**: The record file and the worktree's local links.

- [X] T001 Create `specs/027-natural-body/checks.md`. It holds numbers only (no images, no names of minors), one section each for:
  - the graphify outcome (copy of the research R1 table);
  - the run arguments of the real scenes (US2);
  - the baseline (US1);
  - the joint ranges (US2);
  - the gait (US3);
  - the viewer (US4).
- [X] T002 Check the worktree's local links, all git-ignored and none committed:
  - `.venv`, `web/data`, `web/models`, `data/raw` and `data/work`, pointing to the main checkout;
  - run `pnpm -C web install` inside `nix develop` if `web/node_modules` is missing.
  Check with `git status` that nothing new is tracked.
- [X] T003 Run graphify on the pieces of research R1, before writing new functions. Confirm that nothing in the graph already measures
  joint angles, ankle ranges or gait against norms; record the outcome in `specs/027-natural-body/checks.md`. If something is found,
  extend it and amend the tasks below.

---

## Phase 2: Foundational

**Purpose**: The table, the angles and the shared fixture. All stories need them.

- [X] T004 [P] Create `web/app/lib/scene/joint-ranges.json` from research R2, in the shape of [contract joint-ranges](contracts/joint-ranges.md):
  - `version` 1 and `tolerance` 3;
  - one entry per row of the R2 table, with `max`, `typical`, `source`, `scope` (`viewer` for `forearm` and `wrist`, else `scene`);
  - `by` for `ankle.footTurnOut` (`[[0, 25], [90, 45]]`), `ankle.footTurnIn` (`[[0, 10], [90, 25]]`) and `hip.flexion`
    (`[[0, 120], [90, 150]]`), all on `knee.flexion`;
  - the `sources` of the research list, each with authors, year, title and DOI or URL.
  Data-model rules, verbatim: "every entry has a source; `max ≥ typical ≥ 0`; a direction appears once per joint; left and right use the
  same entries, mirrored by the formulas."
- [X] T005 [P] Write `tests/test_joint_ranges_table.py`: it loads `web/app/lib/scene/joint-ranges.json` and checks the data-model rules of
  T004, that every `source` key exists in `sources`, and that `by` points rise in their first value.
- [X] T006 [P] Create `tests/fixtures/joint-angles.json`: a few hand-built poses of the 20-joint skeleton (x forward, y left, z up), each
  with the angles that can be worked out by hand:
  - standing straight: every angle 0 except the foot's resting turn;
  - knee bent 90° with the foot at 90° to the shank → ankle dorsiflexion 0;
  - toes folded onto the shin (dorsiflexion 60°) → an `ankle.dorsiflexion` violation with excess 30° (beyond `max` 30);
  - thigh 130° forward with the knee straight → a `hip.flexion` violation with excess 10° (the `by` limit is 120 at a straight knee);
  - the same thigh with the knee bent 90° → no violation (limit 150);
  - the shoulder line turned 30° against the hip line → `spine.rotation` 30, no violation;
  - the head turned 90° → a `neck.rotation` violation with excess 5° (beyond `max` 85);
  - the head turned 87° → excess 2°, within the tolerance: no violation;
  - knee straight → `hip.internalRotation`, `ankle.footTurnOut` and `ankle.footTurnIn` undefined (null).
  Each pose lists its expected angles (per `joint.direction` and side) and its expected violations.
- [X] T007 Write `tests/test_joint_angles.py` before T008: the angles of every fixture pose within 0.1°; undefined angles are `None`
  (knee bent < 20° for the hip's and the foot's turn, elbow bent < 20° for the shoulder's turn); mirrored left and right poses give equal
  angles; missing joints (NaN) give no angle and no error.
- [X] T008 Create `tools/joint_angles.py` (research R3): `angles(joints)` for an array (T, 20, 3) returns per `joint.direction` and side
  an array (T,) in degrees, NaN where undefined. Frames as R3: trunk (up = pelvis → neck, left = hip line square to up) and chest
  (shoulder line square to the trunk's up). Use the joint indices of `tools/pose_limits.py` (`I`). At most 500 lines.
- [X] T009 [P] Write `web/app/lib/scene/joint-angles.test.ts` before T010: the same fixture, within 0.1°, the same undefined angles.
- [X] T010 [P] Create `web/app/lib/scene/joint-angles.ts`: the formulas of T008 in TypeScript, on `Float32Array` joints of one player
  and frame, without allocations in the loop.

**Checkpoint**: Python and TypeScript read the fixture's angles within 0.1°.

---

## Phase 3: User Story 1 - See where bodies and gait are not natural (Priority: P1) 🎯 MVP

**Goal**: the motion check and the motion report show joint ranges and gait naturalness, before and after; the baseline on all real
scenes and on the 023 US2 motion set aside.

**Independent test**: run the motion check on the demo scene with the 023 US2 motion; it reports the folded feet and the crouch, while the
14 older rules report three violations there (SC-002).

### Tests for User Story 1

- [X] T011 [P] [US1] Write `tests/test_joint_ranges.py` (violations part): `violations(joints, table)` on the fixture poses gives the
  expected `joint`, `direction`, `side` and `excess`; an angle within `max` + `tolerance` is no violation; undefined angles are skipped;
  the `by` limits interpolate linearly between their points and hold the end values beyond them.
- [X] T012 [P] [US1] Write `tests/test_gait_nature.py`: synthetic players built with `pose_limits.build` and a speed track:
  - a natural walk at 1.4 m/s and a run at 4 m/s, with every measure inside its band's range;
  - a crouched walk (both knees at 40° throughout) → `crouch` fails;
  - toes folded at push-off → `pushOff` outside;
  - arms in step with the legs (same phase) → `armSwing` fails;
  - a band with fewer than 4 steps → `n/a`;
  - the same input twice → the same numbers (FR-005).
- [X] T013 [P] [US1] Write `tests/test_check_motion_nature.py`: the rules "Joint range", "Crouch" and "Gait range" in the line format of
  [contract naturalness-report](contracts/naturalness-report.md); the line `at least one rule violated` includes them; the exit status is
  unchanged.
- [X] T014 [P] [US1] Extend the tests of `tools/gait_measure.py` (`tests/test_gait_measure.py`): the four bands of R5 (`walk` 1–2 m/s,
  `jog` 2–3.5, `run` 3.5–5.5, `sprint` from 5.5) next to the old three, whose numbers stay unchanged.

### Implementation for User Story 1

- [X] T015 [US1] Create `tools/joint_ranges.py`: `load(path=None)` reads the table (default `web/app/lib/scene/joint-ranges.json` by its
  path in the repository); `limit(entry, angles)` gives the limit per frame, with `by`; `violations(joints, table)` returns per player-frame
  the joint, direction, side and excess beyond `max` + `tolerance`; `summary(...)` gives per joint and direction the count, share, median
  and largest excess, and the worst player-frames.
- [X] T016 [US1] Extend `tools/gait_measure.py` with the R5 bands as `band4_of(pace)`, shared with `gait_nature`; `band_of` and its
  numbers stay as they are (023 comparability).
- [X] T017 [US1] Create `tools/gait_nature.py` (research R5, data-model "Gait naturalness measures"): per moving player and step, from
  the touch-downs of `gait_measure.player_gait` and the stances of `foot_planting.contacts`:
  - `stanceKnee`, `landing`, `pushOff`, `swingKnee`, `armSwing` (phase against the legs, and size), `trunkLean`, `stepLength` and
    `stepRate` (scaled by body height), `crouch`;
  - per player and band in `report.json`: median, published range, share of steps inside; `n/a` with fewer than 4 steps. Keep the
    separate scene-pooled bands for the combined motion-check rule;
  - the ranges of the R5 table in one dictionary at the top of the module, with their source keys.
  At most 500 lines.
- [X] T018 [US1] Add the rules "Joint range", "Crouch" and "Gait range" to `tools/check_motion.py`, after `Body part in body part`, as
  [contract naturalness-report](contracts/naturalness-report.md) states: the logic stays in `joint_ranges` and `gait_nature`;
  `check_motion.py` only calls them and prints. It has 299 lines and must stay under 500.
- [X] T019 [US1] Add the sections "Joint range" and "Natural gait" with verdicts SC-001, SC-003, SC-004 and SC-005 to
  `tools/motion_report.py`, with `before → after` under `--previous`, and the `nature` section in `report.json` (data-model "Naturalness
  report"). The section lives in `tools/nature_report.py`, a sibling of `tools/gait_report.py`, so `motion_report.py` only calls it.
- [X] T020 [US1] Print the build line of the contract in `tools/scene_poses.py` (`Joint range: P player-frames beyond (S %), largest X°
  (joint.direction)`) and write the counts into `meta.motion.nature`. Information only: the run does not fail.
- [X] T021 [US1] Run the tests of T005, T007, T009, T011–T014 and the full Python and Vitest suites. The full Python discovery run
  (`unittest discover -s tests -t .`) ran 1,612 tests; the three failures that reproduced on `main` were test defects and are fixed:
  `tests.live.test_bench` expected 5 windows while `bench.run` adds the final partial one (6, and one more sensor reading);
  `tests.test_gait_measure` jogged at exactly `RUN_PACE` (3.0 m/s), so rounding put some steps under the walking bounce range (now
  3.2 m/s). All 1,612 Python and 529 Vitest tests pass.

### Baseline for User Story 1

- [X] T022 [US1] Baseline on all real scenes (quickstart §2): `check_motion.py --listing 3` and `motion_report.py` on
  `veo-szene-nah-ki`, `-nah-foto`, `-722`, `-705`, `-nah2-ki`, `-4928-luft`, `-wurf-ki` and every other real scene under `web/data/`.
  Record in `checks.md` per scene: player-frames beyond a range per joint and direction, the largest excess, and the gait measures per band.
- [X] T023 [US1] Measure the 023 US2 motion set aside, in place: `web/data/veo-szene-nah-ki/motion.023-steps/` is a complete motion
  folder (meta, poses, tracks), so both tools read it directly; record the numbers next to the current motion. SC-002: the folded feet
  (about 20 %) and the crouch show up as broken rules; the 14 older rules report three violations there and none on the 018 motion.
- [X] T024 [US1] From T022 and T023, fill the R8 decision in `specs/027-natural-body/research.md`: which gait measures fail where, and
  which US3 candidate follows. Amend Phase 5 below to match.
- [X] T024a [US1] Create the US1 owner clips from the worst and most typical measured cases (quickstart §4), with before/after, slow
  motion and several camera angles; keep footage under `data/work/`. Thirteen single-angle clips under `data/work/natural-body/us1/`,
  listed in `checks.md` ("Owner clips"); the demo's before/after uses a local scene copy with the 023 US2 motion and the 018 motion as
  the ghost. The compare page has one 3D view next to the original video and no camera choice, so T024a remains open until it can export
  multiple angles; add a camera parameter before recording the remaining angles in US2.
  Done after the rebuild: the compare page takes `view=front|left|right|back|top`; four cases from four angles each on the merged
  motion with the motion before 027 as the ghost, under `data/work/natural-body/angles/` (`checks.md`, "Camera angles").
- [X] T025 [US1] Commit, push and open the US1 PR (numbers only, no images of minors); the owner judges before US2. PR #76.
- [X] T025a [US1] Have the owner review the US1 numbers and clips and accept the measurement story before starting US2. Accepted on
  2026-12-06 after looking at the clips; the owner saw three faults no rule caught (T025b).
- [X] T025b [US1] Measure what the owner saw in the clips (FR-017, SC-011): `tools/visible_faults.py` with the rules "Legs crossed",
  "Arm in shirt" (forearm and hand against the trunk plus its garment) and "Gliding" (slip of standing feet, share of time a foot
  stands); in `tools/check_motion.py`, the motion report ("visible faults") and the build line; tests in
  `tests/test_visible_faults.py`; baseline in `checks.md`.

**Checkpoint**: the measurement shows what the owner saw; the US3 method is fixed.

---

## Phase 4: User Story 2 - Every pose stays within the human body's range (Priority: P1)

**Goal**: every built pose within the table; feet from the step phase; all real scenes rebuilt.

**Independent test**: rebuild the demo scene; SC-001 (≤ 0.5 % of player-frames beyond a range, none more than 5°), SC-006, SC-007 and
SC-010 hold; the clips show no folded feet.

### Run arguments

- [X] T026 [US2] Collect the `tools/veo_scene.py` arguments of the run each real scene came from: from `meta.json` of each scene, the run
  logs under `data/work/`, and `specs/*/checks.md` (the demo scene and 722 are in `specs/023-gait-and-contact/checks.md`). Record per scene
  in `specs/027-natural-body/checks.md` the arguments, or "not found → pose step only" or "left out", with the reason.

### Tests for User Story 2

- [X] T027 [P] [US2] `tests/test_range_projection.py` (the projection lives in its own module, T030): `project(directions, table)` leaves a pose inside the ranges
  unchanged (to 1e-9); a pose outside lands on the border (its angle equals `max` within 0.1°); the projection is continuous (a small
  change in → a small change out); bone lengths stay; NaN rows stay.
- [X] T028 [P] [US2] Write `tests/test_foot_pose.py`: phases from a synthetic walk (`landing` the first 15 % of a stance, `pushOff` at the
  latest the last 25 %, `swing`, `none` for a still player); the foot in `landing` toes up by the band's angle; flat in `stance`; in
  `pushOff` the heel rises when dorsiflexion would pass its `max`, so the ankle never passes it; relaxed in `swing`; standing feet stay
  planted (toe and heel within 1 mm of their place); the foot is never below the ground.
- [X] T029 [P] [US2] Write `tests/test_pose_limits_ranges.py`: `limit_directions` keeps every fixture pose within the table (through
  `joint_ranges.project`); its old cases still hold where the table agrees; the foot no longer turns as a rigid copy of the shank.

### Implementation for User Story 2

- [X] T030 [US2] Add `project(directions, table)` in `tools/range_projection.py` (research R7; its own module, so joint_ranges stays the table and the rule): per joint, move the child bone onto the
  border of each violated range, in the order hip, knee, ankle, spine, shoulder, elbow, neck; keep bone lengths.
- [X] T031 [US2] Make `pose_limits.limit_directions` use `joint_ranges.project` in place of its hard-coded leg, arm, shoulder-line and head
  limits, keeping its signature (the 026 `collision_solver` calls it). `pose_limits.py` has 464 lines; the new code goes into
  `joint_ranges.py`, so the file shrinks.
- [X] T032 [US2] Create `tools/foot_pose.py` (research R6): `phases(joints, positions, fps)` per leg and frame from
  `foot_planting.contacts` and the touch-downs of `gait_measure`; `apply(joints, phases, band, trust)` sets heel and toe against the shank
  by phase, keeps trusted body-model readings within the range, and turns the foot about the toe in `pushOff`.
- [X] T033 [US2] Stop `pose_limits.directions_from_h36m` and `pose_fit.follow_through` from setting the foot level and forward in the
  world; leave the foot to `foot_pose`. Done by order, not by removal: the level foot stays the starting value of the chain (foot
  planting and the limits need a foot), and `foot_pose.place` replaces it in every frame that neither the body model (trust ≥
  `FOOT_TRUST`) nor the image (`foot_fit`) read.
- [X] T034 [US2] Wire the order of research R7 in `tools/scene_poses.py`: the limits; foot planting; `limit_directions` with the table;
  `foot_fit`; then `foot_pose`; smooth the change of the projection over ±3 frames where it acts and check again. Keep the 026 correction
  at the end of the build.
- [X] T034a [US2] Keep forearms and hands out of the shirt and shorts (FR-017): the 026 body collision (`tools/collision_solver.py`,
  `tools/body_collision.py`) pushes forearm and hand apart from the trunk by the garment's distance (`visible_faults.COVER`), not only
  from the bare body; and the foot pose of T032 keeps the ankles from crossing while moving. Measure "Arm in shirt" and "Legs crossed"
  before and after.
- [X] T035 [US2] Run all tests; all pass.

### Rebuild and evidence

- [X] T036 [US2] Rebuild a candidate copy of the demo scene with `tools/motion_update.py` (quickstart §3); record SC-001, SC-006
  (fidelity against the baseline, foot slip), SC-007 (026 overlap) and SC-010 (build time) before and after in `checks.md`. Keep the
  candidate separate from the current demo. After owner acceptance and the US2 merge, rebuild the demo from the merged motion so FR-015
  remains true.
- [X] T037 [US2] Rebuild every other real scene of T026 the same way; record the same numbers per scene. The previous motion stays in
  `motion.previous/` (FR-013). Done for wurf-ki, 705, 722 and nah2-ki; 4928-luft cannot be rebuilt (its run gives other entities, also
  with main), open in `checks.md`.
- [X] T038 [US2] Clips for the owner (quickstart §4) under `data/work/natural-body/us2/`: the worst and most typical cases from the report
  (folded feet before, crouched walking, a kick, a turn), four angles, a quarter speed, the previous motion as a ghost. Done with the US1
  cases on one angle (the compare page has no camera choice, T024a); listed in `checks.md`.
- [X] T039 [US2] Commit, push and open the US2 PR (numbers only); the owner judges the clips before US3. PR #78, merged 06.12.; the owner
  found clip 02 fine and clip 11 (705 opponent-42) a zombie (`checks.md`), which US3 takes as its test case. The demo scene was rebuilt
  from the merged motion (FR-015).

**Checkpoint**: all real scenes within the ranges; the owner has seen the clips.

---

## Phase 5: User Story 3 - Walking and running look human (Priority: P2)

**Goal**: the gait measures reach their published ranges (SC-003–SC-005). The method is the one T024 fixes; the tasks below follow the R8
candidates and are amended by T024.

**Independent test**: the motion report on the rebuilt scenes shows SC-003, SC-004 and SC-005 as `ok`; the clips of walking and running
players look human to the owner.

- [X] T040 [P] [US3] Write `tests/test_gait_shape.py` for the chosen method: a crouched synthetic walk with low trust is lifted into the
  band's stance range; a trusted reading is not changed; arms in step with the legs at low trust swing opposite afterwards; the timing and
  place of the steps stay (touch-downs within one frame, feet within 1 mm).
- [X] T040a [P] [US3] Add eligibility tests so SC-005 excludes strides where the arms perform another action (for example reaching for
  the ball), even when their measured arm phase is finite.
  `gait_nature.arm_action`: the ball within 1.5 m or a hand above its shoulder (`armAction` per step); `gait_shape` leaves raised arms
  as read.
- [X] T040b [P] [US3] Add a per-step foot-alignment measure to the leg's bending plane; report its published range and share of steps
  inside for each speed band, as required by FR-004.
  `gait_nature.foot_align` (`footAlign`): at mid-stance against the knee's hinge (the hip line below 10° bend), range −10…25° from
  the table's foot turn at a straight knee (R2). 705/demo after the shaping: 69–91 % of steps inside, median 2–6° out.
- [X] T041 [US3] Create `tools/gait_shape.py` with the method of T024 (research R8 after the baseline: all three candidates, in this
  order: stance knee and crouch from the band's range where 018 trust is low; arm swing phase from the legs' phase where the arms are not
  read; trunk lean by speed through `max_lean`, after checking whether the limits or the readings cause the spread). Step rate and length
  stay as the video shows them and are reported but not included in SC-003 (FR-009). Gliding (FR-017, SC-011) is part of this task:
  the standing feet hold their place, with the 023 US2 lesson that a planted foot must stay within the joint ranges. T040a–T040b cover action eligibility and foot alignment
  and per-player reporting. Measure the gait again after US2 first: the feet change the touch-downs. At most 500 lines.
  Done without gliding: stance and swing knee, arm swing, trunk lean and head, weighted by `1 - detail` (T041a). Gliding: a stance
  carried on the toes counts (`foot_planting.stance`), a held foot out of the leg's reach rises instead of pulling the body down, the
  standing foot keeps its heading and rolls over heel and toe about a fixed point, the swinging foot clears the grass where the other
  foot is down, joints are stored relative to the rounded ground position; measured as `contactSlip` (gait_measure).
- [X] T041a [US3] From the owner's verdict on US2 clip 11: the detail a frame shows comes from the body height in the image and the
  share of detected keypoints of the 2D fit as well as from the body model's quality (at 60 px knees, arms and head are not readable);
  the swing knee and the head (in line with the trunk while moving) are shaped as well; clip 11 is the test case of the US3 clips.
- [X] T042 [US3] Wire `gait_shape` into `tools/scene_poses.py` before the final `limit_directions` pass, so the ranges still hold.
  The ball in the hand (`carry_ball`) keeps the hands without the shaping: shaped arms put a hand into the ball's viewing ray in 705.
- [X] T043 [US3] Run all tests; rebuild all real scenes (as T036–T037); record SC-003, SC-004, SC-005 and again SC-001, SC-006, SC-007,
  SC-010 in `checks.md`.
- [X] T044 [US3] Clips under `data/work/natural-body/us3/` of walking, running, turning and kicking players (FR-014).
- [X] T045 [US3] Commit, push and open the US3 PR (numbers only); the owner judges before US4. PR #83.
- [X] T045a [US3] From the owner's look at PR #83 (the legs move unnaturally seen from above; the arms still dip into the trunk; the
  video of clip 11 is too poor to judge its upper body): measure the legs from above with the rule `Leg sideways`
  (`tools/visible_faults.py`: a moving thigh more than 20° out, a bent knee's hinge more than 30° off the trunk's forward plane); a
  moving thigh stays within 10° of the hips' forward plane and the knee bends in it (`gait_shape.leg_plane`); a jogging or faster body
  faces within 20° of its path (`gait_shape.face_travel`); the foot points across the knee's hinge axis and a swinging foot stands
  square to the shank (`foot_pose`); a re-solved knee keeps the sideways turn read from the pose only where the pose shows one
  (`foot_planting.reach_leg`). Rebuild all real scenes and record the numbers in `checks.md` ("Seen from above").

**Checkpoint**: the gait measures in range; the owner no longer sees zombie-like walking (SC-009).

---

## Phase 6: User Story 4 - The viewer figure follows the same ranges (Priority: P3)

**Goal**: hands, head and feet of the viewer figure within the table; the figure check reports the rule (SC-008).

**Independent test**: `viewer_shot.py --penetration` on a rebuilt scene gives `jointRange.share` 0; the frame time is unchanged within the
noise.

- [X] T046 [P] [US4] Write `web/app/lib/scene/hand-pose.test.ts`: a relaxed arm gives the palm towards the thigh with a straight wrist;
  every forearm turn and wrist angle stays within the table's `forearm` and `wrist` entries; the elbow's bend and the arm's swing change the
  turn smoothly.
- [X] T047 [P] [US4] Write `web/app/lib/scene/joint-range-check.test.ts`: violations of a posed figure from `joint-angles.ts` and the
  forearm and wrist bones; the result shape `{ frames, share, worst: [{ joint, direction, side, excess, frame }] }`.
- [X] T047a [US4] Owner 2026-12-07 on the US3 clips: "die Arme verschwinden noch etwas im Oberkörper". The figure check measures
  body parts in each other only on the body model's capsules, not on the drawn mesh. Add `web/app/lib/scene/arm-trunk.ts` (test
  `arm-trunk.test.ts`): forearm and hand vertices of the drawn figure inside the rest-pose profile of shirt, shorts and trunk skin, per
  figure `armInTrunk: { frames, inside, share, worst }` in `figure-check.ts`; `tools/viewer_shot.py --penetration` prints it
  (`tools/viewer_body_lines.py`). Keep forearms and hands out of the drawn trunk in the pose driver (`trunk-clearance.ts`, test
  `trunk-clearance.test.ts`: the arm turns about the shoulder) and drop a forearm bend behind the upper arm's line (`straightElbow`).
  Measure before and after on the US3 scenes; record in `checks.md`.
- [X] T048 [US4] Create `web/app/lib/scene/hand-pose.ts` ([contract viewer](contracts/viewer.md)).
- [X] T049 [US4] Use `hand-pose.ts` in `web/app/lib/scene/pose-driver.ts` for template figures in place of copying the forearm's turn.
- [X] T050 [US4] Create `web/app/lib/scene/joint-range-check.ts` and add the rule `jointRange` to `web/app/lib/scene/figure-check.ts`
  (384 lines; the rule's logic stays in the new file).
- [X] T051 [US4] Let `tools/viewer_shot.py --penetration` write `jointRange` into its JSON and print its line, as for the other rules.
- [X] T052 [US4] Run the tests and lint (`vitest run`, `eslint`, `vue-tsc` in `nix develop`); measure SC-008 on the rebuilt scenes and the
  frame time before and after (`--frame-time --headed --prime`, outside the devShell); record both in `checks.md`.
  SC-008 on the rebuilt scenes: `checks.md`, "Rebuild of the real scenes". Frame time measured under load (the machine stays busy):
  six alternating pairs per scene, main costs a median of +0.2 ms (722) and +0.65 ms (nah-ki) over the build before US4.
- [X] T053 [US4] Clips of hands and heads under `data/work/natural-body/us4/`; commit, push and open the US4 PR (numbers only).

**Checkpoint**: viewer and build agree on the ranges.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T054 Check that the demo scene shows only merged motion (FR-015), and set `veo-szene-nah-ki-body` from the 023-steps motion to the
  merged one.
- [X] T055 [P] Update `README.md` where it describes `pose_limits` and `check_motion`: the joint range table, the foot from the step
  phase and the new rules.
- [ ] T056 [P] Run the quickstart end to end on the rebuilt demo scene and fix whatever it no longer matches. Steps 1, 2, 3 (including
  the fidelity report), 4 (clips) and 5 remain to be run; the baseline commands now read `motion.previous/` and `--match-tracks` is
  described.

---

## Dependencies & Execution Order

- **Setup (T001–T003)** → **Foundational (T004–T010)** → **US1 (T011–T025)**.
- **US2** needs US1 merged (the owner judges first) and uses `joint_ranges` and the measures of US1.
- **US3** needs US2 merged and the method fixed by T024.
- **US4** needs the table and `joint-angles.ts` (Phase 2) and the rebuilt scenes of US2; it may start after US2 if the owner wants it
  earlier than US3.
- Within a story: tests first, then the modules, then the wiring, then rebuild, numbers and clips, then the PR.

## Parallel Opportunities

- Phase 2: T004, T005 and T006 together; then T007/T008 (Python) next to T009/T010 (TypeScript).
- US1: T011, T012, T013 and T014 together; T015 and T016 next to each other before T017.
- US2: T027, T028 and T029 together; T026 (collecting arguments) next to the tests.
- US4: T046 and T047 together.

```text
# Phase 2, after T004 and T006:
Python:     T007 → T008
TypeScript: T009 → T010
```

## Implementation Strategy

1. **MVP = US1**: the measurement alone makes the problem visible in numbers (SC-002) and fixes the US3 method. Nothing in the built
   motion changes.
2. **US2**: the largest visible gain, the feet and every joint within range.
3. **US3**: the gait, by the method the numbers chose.
4. **US4**: the viewer's own detail.

Each story is its own PR. The owner judges numbers and clips before the next one starts.
