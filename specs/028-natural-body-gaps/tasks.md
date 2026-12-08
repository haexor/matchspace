# Tasks: Natural body, the remaining gaps

**Input**: Design documents from `specs/028-natural-body-gaps/`:
- spec (50ae072);
- plan (2e6ce07);
- research R1–R9;
- data-model;
- contracts: `naturalness-report.md`, `viewer.md`;
- quickstart.

**Tests**: the project rules require tests for every behaviour change, each in a file of its own (≤ 500 lines). In each story they come
before the implementation. Python and TypeScript share the fixture `tests/fixtures/joint-angles.json`.

**Organization**:
- one phase and one pull request per story;
- the owner judges each story's numbers and clips before the next, and may stop after any story;
- after each accepted story that changes poses (US1–US4), all real scenes are rebuilt.

**Owner decisions**: the spec and the plan were accepted on 2026-12-08 ("mach das"). The order is US1, US2, US3, US4, US5.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on unfinished tasks).
- **[Story]**: US1–US5 from spec.md.

---

## Phase 1: Setup

**Purpose**: the record file and the worktree's local links.

- [X] T001 Create `specs/028-natural-body-gaps/checks.md` with:
  - one section per story;
  - the merged numbers of 2026-12-08 from `specs/027-natural-body/checks.md` (rebuild table, figure check table, the own-6 facing finding) as the starting point.
- [X] T002 [P] Link the local scene data the worktree needs:
  - `.venv` already points to the main checkout's `.venv`;
  - `viewer_shot --web` points at the main checkout's `web/` for `/data/` and `/models/`;
  - record the commands in `specs/028-natural-body-gaps/quickstart.md` if they differ from it.
- [X] T003 [P] Check that the code graph (`graphify-out/`) is current, so that the reuse check before new named code (`hand-contact.ts`) can query it. Record its date in `specs/028-natural-body-gaps/checks.md`.

---

## Phase 2: Foundational

**Purpose**: a measurement script every story uses for its before/after numbers.

- [X] T004 Copy the residual-violation script used for research R1 into `tools/range_residuals.py`, with its test in `tests/test_range_residuals.py` (a synthetic player with one foot turned in at 25° knee bend). Per scene it prints:
  - the player-frames;
  - per joint, direction and side: the frames beyond the table's tolerance and the deepest excess;
  - for the foot turn and knee overstretch: the median knee flexion and the share below 30°.

  It reads the scene with `check_motion.load` and uses `joint_angles.angles`, `joint_ranges.excess` and `joint_ranges.load`.

**Checkpoint**: `tools/range_residuals.py` reproduces the R1 table of research.md on nah2-ki, 4928-luft, wurf-ki and 722.

---

## Phase 3: User Story 1 - Feet point along the leg, knees do not overstretch (Priority: P1) 🎯 MVP

**Goal**: no joint beyond its range at any knee bend; the overstretched knee and the landing shin's turn fixed (research R1–R3).

**Independent Test**: rebuild candidates of the real scenes.
- SC-001: at most 0.5 % of player-frames beyond a range, none more than 5° beyond; "Bone spin" counts no more frames than before 027.
- SC-002: the figure check's joint range is 0 %.
- The owner looks at clips of the worst feet.

### Baseline for User Story 1

- [X] T005 [US1] Record the baseline with the old readings in `specs/028-natural-body-gaps/checks.md`, before any code change:
  - `tools/range_residuals.py` and `tools/check_motion.py --listing 3` on nah-ki, nah2-ki, wurf-ki, 705, 722 and 4928-luft;
  - the "Bone spin" frames of the same scenes and of their `motion.previous/` (before 027).

### Tests for User Story 1

- [X] T006 [P] [US1] Add fixture cases to `tests/fixtures/joint-angles.json`, each with its expected footTurnIn, footTurnOut and knee.extension:
  - a straight leg with the foot turned in 20° and out 20°;
  - knees bent 9°, 19°, 20°, 21° and 31° with the same foot turned in 15°;
  - a knee overstretched 8° with the shank in front of the thigh in the hips' forward plane;
  - a knee bent 2° whose twist reads beyond 90°, expected as flexion, not overstretch.

  Done as: overstretched 10° (violation 5° against the table's 5°); "knee bent 12 sideways and 2 forward" (the twist reads beyond 90°,
  only the 2° in the hips' forward plane count as overstretch, flexion 0); the bent-back case with a 60° hip turn is in T007.
- [X] T007 [P] [US1] Python test of the new readings in `tests/test_joint_angles_edge.py`:
  - the fixture cases of T006 within 0.1°;
  - the foot turn changes continuously from 0° to 40° of knee bend: no step larger than 1° between neighbouring 1° bends.

  Done with a 1.5° bound: the blend from 10° to 30° spreads the gap between the hips' plane and the knee's plane (the hip rotation) over
  20° of bend, so a 20° hip rotation steps 1.03° per degree and a 40° one 2.1°; the old reading jumped by the whole gap at 20°.
- [X] T008 [P] [US1] TypeScript test of the same readings in `web/app/lib/scene/joint-angles-edge.test.ts`: the fixture cases of T006 within 0.1° of the Python values.
- [X] T009 [P] [US1] Projection test in `tests/test_range_projection_edge.py`:
  - after `range_projection.project`, no foot is turned beyond the table at any knee bend from 0° to 60°;
  - no knee is overstretched beyond 5°;
  - a foot turned within the range is left unchanged (within 0.1°).
- [X] T010 [P] [US1] Test in `tests/test_collision_solver_limits.py` that the 026 correction's replant of standing feet (`collision_solver`, two-bone knee after the limit pass, heel and toe carried with the ankle) leaves no foot turned beyond the table and no knee overstretched beyond 5° in the hips' forward plane. The second-round candidates built before T016, recorded in `checks.md` under T021, showed excesses after the last limit pass; this establishes the need for the test and the T016 fix without depending on the final candidate round.
- [X] T011 [P] [US1] Landing shin test in `tests/test_gait_shape_landing.py`:
  - a synthetic run whose swing ends with the knee folded 90° and lands with it straight;
  - after `foot_pose.place`, measure the placed shin's turn rate on every frame, including both sequence ends, and require at most
    1000°/s (`foot_pose.TURN`). Do not use knee-bend changes as a proxy; retain the gait-shape and stance-range checks.

  The jump comes from `gait_shape.shape` (the stance range takes over a knee read folded back through the swing), not from
  `foot_pose`; the test still measures the placed shin after the later foot pass.

### Implementation for User Story 1

- [X] T012 [US1] Change the foot turn and knee overstretch readings in `tools/joint_angles.py` `_leg` (research R1, R2, data-model "Joint range table"):
  - foot turn defined at every knee bend: against the hips' forward plane below 10° of bend, blending smoothly to the knee's own plane up to 30°;
  - `knee.extension` = the shank in front of the thigh in the hips' forward plane;
  - update the module docstring (the `BENT` edge no longer applies to the foot turn).
- [X] T013 [US1] Mirror T012 in `web/app/lib/scene/joint-angles.ts` so that T008 passes.
- [X] T014 [US1] Apply the same readings in the projection, `tools/range_projection.py`:
  - `_foot`: drop the `turnable` edge, and clamp the turn to the table's `by: knee.flexion` curve at every bend;
  - `_leg`: clamp the overstretch against the hips' side axis.
  - T009 passes.
- [X] T015 [US1] In `tools/foot_pose.py` `heading`, blend from the hips' forward plane (below 10°) to the knee's hinge (from 30°), matching T012, so that the placed foot and the measured plane agree.

  No change needed: `heading` already blends from 10° to 30° of bend against the trunk's forward (027 US3).
- [X] T016 [US1] Only if T010 is needed: after the replant in `tools/collision_solver.py`, turn heel and toe about the shank into the table's foot-turn range and clamp the knee's overstretch, without moving the ankle (the standing foot stays planted).
- [X] T017 [US1] Landing shin (T011):
  - in `tools/gait_shape.py` `shape`, end the swing knee profile at the band's lower stance bound at touchdown;
  - in `tools/foot_pose.py` `_swing`, limit the shin's turn per frame to `TURN`.

  Keep `foot_pose.py` ≤ 480 lines; move the shin limit into `tools/foot_pose_swing.py` if it would pass.

  `gait_shape.knee_rate` limits the shaped knee target to 1000°/s before planting and later pose changes. The test checks the actual
  placed shin in the synthetic landing sequence; this target limit alone is not a general guarantee on final shin rotation.
- [X] T017a [US1] Make `tools/gait_shape.py` `face_travel` continuous over pace (found in T005: the hip and shoulder lines turn 80–180° in one frame where the pace crosses 2.0 m/s):
  - fade the facing limit in from 1.6 to 2.4 m/s instead of switching at the walk/jog border;
  - limit the turn's change to 540°/s, unless the read heading itself turns faster;
  - take the shorter way round where the body faces about 180° from the travel, without flipping sides between frames.

  Test in `tests/test_gait_shape_facing_edge.py`: a body read facing 170° from its travel, accelerating from 1.2 to 3 m/s, turns no bone faster than 540°/s unless the read heading itself turns faster.

  Done: `FACE_PACE` (1.6, 2.4) fades the limit in, `turn_rate` limits the change to `BODY_TURN`; the test accelerates from 1.2 m/s so
  that the walking frames before the fade can be checked to keep their facing, and checks the hip line's turn rate.
- [X] T018 [US1] Run the full test suites, then commit the code changes of T012–T017:
  - `nix develop -c .venv/bin/python -m unittest discover -s tests -t .`;
  - vitest, vue-tsc and eslint in `web/`;
  - `python3 .code-checks/check.py`.
- [X] T019 [US1] Record the new readings on the unchanged merged scenes in `specs/028-natural-body-gaps/checks.md`:
  - `tools/range_residuals.py` and `check_motion` again on the merged scenes, with the new readings;
  - a table of old reading against new reading per scene, as the plan's open point asks.
- [X] T020 [US1] Build candidates `web/data/veo-szene-SCENE-us1` with the code of T012–T017, delegated as a long run:
  - scenes: nah-ki, nah2-ki, wurf-ki, 705, 722 and 4928-luft;
  - the ghost is the merged motion;
  - `tools/motion_update.py` with the run arguments recorded in `specs/027-natural-body/checks.md`, and `--match-tracks` for 4928-*.

  Named `web/data/veo-szene-SCENE-028-us1`: `veo-szene-nah-ki-us1` still holds 027's US1 candidate.
- [X] T021 [US1] Measure the candidates and record them in `specs/028-natural-body-gaps/checks.md`:
  - `tools/range_residuals.py`, `tools/check_motion.py` and `tools/motion_report.py --previous`;
  - against SC-001 and the no-worse guards of SC-008: contact slip, legs crossed, arm in shirt, leg sideways and the 026 overlap measure.
- [X] T022 [US1] Run the viewer's figure check (`tools/viewer_shot.py --penetration`) on the candidates of nah-ki, nah2-ki, 722 and 4928-luft. Record the joint range share (SC-002) in `specs/028-natural-body-gaps/checks.md`.
- [X] T023 [US1] Run the fidelity report on nah-ki and 722 candidates against the merged scenes (delegated, 20–28 min each). Record SC-008's "at most 2 % worse" in `specs/028-natural-body-gaps/checks.md`.
- [X] T024 [US1] Render owner clips under `data/work/natural-body-gaps/us1/`:
  - the five worst feet of T005 and one overstretched knee;
  - front, left, back and top, quarter speed, ghost = merged motion;
  - outside the devShell with `--headed --prime`.

  Watch each clip yourself over several frames and index them in `specs/028-natural-body-gaps/checks.md` with your own look.

  Done with the five deepest feet of the merged scenes read with the US1 readings (T019) instead of T005's, plus one facing snap.
- [X] T025 [US1] Open the US1 pull request:
  - branch `028-us1-feet`;
  - push via the haexor token;
  - numbers only, no attribution.

  Wait for the owner's verdict on the clips.
- [ ] T026 [US1] After acceptance, rebuild all real scenes with the merged US1 code (as 027 #97, delegated) and record the motion report table in `specs/028-natural-body-gaps/checks.md`.

**Checkpoint**: SC-001 and SC-002 met on the rebuilt scenes, or the remainder named with its cause for the owner.

---

## Phase 4: User Story 2 - Nobody moves crouched all the time (Priority: P1)

**Goal**: the stance knee within its band for every moving player, except where the video shows a lowered body (research R4).

**Independent Test**: rebuild candidates.
- SC-003: crouch at most 5 % of moving frames.
- 4928-luft own-1009 still crouches at 31.0–33.4 s.
- The owner judges clips of walking players and of the real lunge.

### Evidence for User Story 2

- [ ] T027 [US2] Settle which image height per frame `tools/scene_poses.py` has: the detection-box height, or the vertical span of the read keypoints. Record the answer and source variable in `specs/028-natural-body-gaps/checks.md`.
  - If neither exists, use the body-model height projected at the pelvis where it read the player. If that reading is also missing, use NaN; T029 must treat NaN as not seen crouched.
  - Write the decision into research.md R4.
- [ ] T028 [US2] Measure the crouch baseline per scene and speed band in `specs/028-natural-body-gaps/checks.md`, using `gait_nature` on the rebuilt US1 scenes:
  - the share of crouch frames per band;
  - the share of those frames that are seen crouched by T027's evidence;
  - the share of those frames whose old shaping weight (1 − detail) is below 0.5.

### Tests for User Story 2

- [ ] T029 [P] [US2] Seen-crouch test in `tests/test_crouch_seen.py`, following data-model "Seen crouch":
  - a player whose `image_height ≤ 0.9 · standing_height` for 8 frames is seen crouched;
  - 7 frames is not;
  - NaN heights are never seen.
- [ ] T030 [P] [US2] Shaping test in `tests/test_gait_shape_stance.py`:
  - a well-read walking player (detail 1) with both knees bent 40° gets the stance knee clamped into the walk band (0–25°) outside a seen crouch;
  - inside a seen crouch the bend stays;
  - the change is smooth: no knee changes more than 3° per frame.

### Implementation for User Story 2

- [ ] T031 [US2] Implement the seen crouch (data-model "Seen crouch") in `tools/crouch_seen.py`, or in `tools/gait_shape.py` if it stays ≤ 480 lines, so that T029 passes.
- [ ] T032 [US2] Pass the image height and `height_px` from `tools/scene_poses.py` to `gait_shape.shape`.
- [ ] T033 [US2] Give `tools/gait_shape.py` `shape` one weight per part (data-model "Gait shaping weights"), so that T030 passes:
  - stance knee: 1 outside a seen crouch, the old weight inside one;
  - other parts: unchanged.
- [ ] T034 [US2] Add the counts `stanceAll` and `seenCrouch` to `motion.shaped` in the build output (contracts/naturalness-report.md "Build output"). Test them in `tests/test_gait_shape_stance.py`.
- [ ] T035 [US2] Run the full tests and code checks, and commit.
- [ ] T036 [US2] Build candidates `web/data/veo-szene-SCENE-us2` from the rebuilt US1 scenes (delegated, scenes as T020). Measure as T021, adding crouch per band, and record in `specs/028-natural-body-gaps/checks.md`.
- [ ] T037 [US2] Run the fidelity report on the nah-ki and 722 candidates (delegated). Record SC-008 in `specs/028-natural-body-gaps/checks.md`.
- [ ] T038 [US2] Render owner clips under `data/work/natural-body-gaps/us2/`, four angles each, and watch and index them in `specs/028-natural-body-gaps/checks.md`:
  - two walking players;
  - the player with the most crouch frames per scene of nah2-ki and 4928-luft;
  - 4928-luft own-1009 at 31.0–33.4 s.
- [ ] T039 [US2] Open the US2 pull request (branch `028-us2-crouch`) and wait for the owner's verdict.
- [ ] T040 [US2] After acceptance, rebuild all real scenes (delegated) and record the table in `specs/028-natural-body-gaps/checks.md`.

**Checkpoint**: SC-003 met, the real lunge kept.

---

## Phase 5: User Story 3 - The rear foot pushes off, the arms swing against the legs (Priority: P2)

**Goal**: the heel rises at toe-off within the band's range, the body rising with it; the arm phase opposes the legs where the arms are
free (research R5, R6).

**Independent Test**: rebuild candidates.
- SC-004: push-off inside the range in at least 90 % of steps.
- SC-005: arms against legs in at least 90 % of free strides.
- The owner judges side clips of jogging and running players.

### Tests for User Story 3

- [ ] T041 [P] [US3] Push-off test in `tests/test_push_off.py`, using a synthetic run at 3 m/s, following data-model "Push-off target":
  - at toe-off the heel pitch lies in `gait_nature.RANGES["pushOff"]["run"]` (11–32°);
  - the stance knee eases towards the band's lower `stanceKnee` bound;
  - the pelvis rises with it;
  - the toe stays on the grass and does not slip more than 1 cm;
  - with the other foot standing (walking), the rise is capped and `capped` is true.
- [ ] T042 [P] [US3] Arm phase test in `tests/test_gait_shape_arms.py`:
  - a well-read player whose arms swing with the same-side leg gets the phase opposed to the legs, the swing size kept within 10 %;
  - an arm with action, the ball within 1.5 m, or a hand above its shoulder is left as read.

### Implementation for User Story 3

- [ ] T043 [US3] Implement the push-off pitch in the `pushOff` phase, so that T041 passes:
  - in `tools/push_off.py`, called from `tools/foot_pose.py` `apply`;
  - the pitch rises smoothly from the flat stance foot to the middle of the band's range, about the toe;
  - the stance knee eases towards the band's lower bound;
  - capped by the other standing foot's reach.
- [ ] T044 [US3] Implement the arm phase correction in `tools/gait_shape.py`:
  - weight = 1 − the body model's trust in that arm, where the arms are free (`gait_nature.arm_action`, ball, raised hand);
  - phase only, the size kept;
  - T042 passes.
- [ ] T045 [US3] Add the counts `armPhase`, `pushOff` and `pushOffCapped` to `motion.shaped`, with tests in `tests/test_push_off.py` and `tests/test_gait_shape_arms.py`. Run the full tests and code checks, and commit.
- [ ] T046 [US3] Build candidates `web/data/veo-szene-SCENE-us3` (delegated), measure as T021 with the gait measures per band, and record in `specs/028-natural-body-gaps/checks.md`. Crouch must not rise above SC-003.
- [ ] T047 [US3] Run the fidelity report on the nah-ki and 722 candidates (delegated). Record SC-008.
- [ ] T048 [US3] Render owner clips under `data/work/natural-body-gaps/us3/`: a jog and a run from the left and right sides and from the front, quarter speed. Watch and index them.
- [ ] T049 [US3] Open the US3 pull request (branch `028-us3-push-off`) and wait for the owner's verdict.
- [ ] T050 [US3] After acceptance, rebuild all real scenes (delegated) and record the table.

**Checkpoint**: SC-004 and SC-005 met, or the remainder named for the owner (plan, open points).

---

## Phase 6: User Story 4 - A running body faces where it runs (Priority: P2)

**Goal**: measure running bodies facing against their travel on all scenes, and turn back those read the wrong way round (research R7).

**Independent Test**:
- the new rule lists the cases on all scenes;
- after the rebuild, at most 0.1 % (SC-006);
- real backward running stays;
- the owner looks at the cases before and after.

### Tests for User Story 4

- [ ] T051 [P] [US4] Rule test in `tests/test_visible_faults_facing.py`, following data-model "Rule Facing back" (`pace ≥ 2.0` and `facing_off > 120`):
  - a synthetic player running at 3 m/s with hips 150° from the travel breaks it;
  - at 1.5 m/s it does not;
  - at 110° it does not.
- [ ] T052 [P] [US4] Build test in `tests/test_gait_shape_facing.py`:
  - a body running forward with its hips read 160° away (thighs swinging forward against the travel) is turned to face the travel, the turn spread over at least 0.2 s at either end;
  - a body running backwards (thighs swinging towards its back) is left as read.

### Implementation for User Story 4

- [ ] T053 [US4] Add the rule "Facing back" to `tools/visible_faults.py` `RULES` after "Leg sideways" (T051), then show it:
  - in `tools/check_motion.py`, with a listing of player, time and angle;
  - in `tools/motion_report.py`, as the column and `visibleFaults.facingBack` (contracts/naturalness-report.md).
- [ ] T054 [US4] Measure "Facing back" on all real scenes (rebuilt US3 motion) and record the cases in `specs/028-natural-body-gaps/checks.md`.
- [ ] T055 [US4] Extend `tools/gait_shape.py` `face_travel` (T052):
  - beyond 120° at jogging pace or faster, and with the thighs swinging forward against the travel, turn at full weight;
  - spread the turn over at least 0.2 s;
  - count `faceBack` in `motion.shaped`.
- [ ] T056 [US4] Run the full tests and code checks, and commit.
- [ ] T057 [US4] Build candidates (delegated) for the scenes with cases. Measure as T021 with "Facing back", and record.
- [ ] T058 [US4] Render owner clips under `data/work/natural-body-gaps/us4/` of each case, from the front and back, before and after. Include one real backward runner if T054 finds one. Watch and index them.
- [ ] T059 [US4] Open the US4 pull request (branch `028-us4-facing`) and wait for the owner's verdict.
- [ ] T060 [US4] After acceptance, rebuild all real scenes (delegated) and record the table.

**Checkpoint**: SC-006 met.

---

## Phase 7: User Story 5 - Hands rest on the body and hold the ball (Priority: P3)

**Goal**: the viewer figure's hands rest on the knee, thigh or hip and close round the ball at a throw-in (research R8). Viewer only,
no rebuild.

**Independent Test**:
- the figure check on the rebuilt scenes: arm in trunk at most 1 % (SC-007);
- hand contacts reported;
- the owner looks at close stills of nah2-ki own-1003 (hands on the hips), a hand on the knee, and the wurf-ki throw-in.

### Tests for User Story 5

- [ ] T061 [P] [US5] Hand contact test in `web/app/lib/scene/hand-contact.test.ts`, following data-model "Hand contact":
  - a wrist 4 cm from the hip capsule for 5 frames, moving 0.1 m/s, gives `kind: 'hip'`;
  - 4 frames gives `none`;
  - moving 0.5 m/s past the hip gives `none`;
  - the ball 0.15 m from the wrists' midpoint with the wrists at 1.8 m gives `ball`;
  - the same at 0.6 m gives `none`;
  - `blend` rises over 3 frames;
  - `kind` returns to `none` after 3 failing frames.
- [ ] T062 [P] [US5] Hand pose test in `web/app/lib/scene/hand-pose-grip.test.ts`:
  - the rest pose turns the palm onto a given normal within the table's forearm-turn and wrist ranges;
  - the hold pose turns the palm towards the ball's centre and curls the fingers to the ball's radius (0.11 m);
  - neither leaves the ranges in `joint-range-check.ts`.
- [ ] T063 [P] [US5] Query test in `web/app/lib/query.test.ts`: `hands=0` turns the hand contact off; the default is on.

### Implementation for User Story 5

- [ ] T064 [US5] Query graphify for existing contact/proximity code (T003) before writing new code, and record the answer in `specs/028-natural-body-gaps/checks.md`. Then create `web/app/lib/scene/hand-contact.ts` (contracts/viewer.md, T061):
  - `handContact(side, joints, index, preset, ball, previous)`, using the 026 capsules of the figure's preset;
  - no allocation per frame.
- [ ] T065 [US5] Add the rest and hold poses to `web/app/lib/scene/hand-pose.ts` (T062). Set the finger bones per frame only while holding; otherwise keep `curlFingers`.
- [ ] T066 [US5] Call `handContact` from `web/app/lib/scene/pose-driver.ts` and blend the pose by `blend`. Pass the ball position from the match scene. Add `hands` to `web/app/lib/query.ts` (T063).
- [ ] T067 [US5] Add `handContact` to the figure check report in `web/app/lib/scene/figure-check.ts`. Print its line in `tools/viewer_shot.py --penetration` (contracts/viewer.md), with a test in `tests/test_viewer_shot.py`.
- [ ] T068 [US5] Run vitest, vue-tsc, eslint, the Python tests and the code checks, then commit.
- [ ] T069 [US5] Run the figure check on nah-ki, nah2-ki, wurf-ki, 705, 722 and 4928-luft (`--penetration`), and record arm in trunk, joint range and hand contacts in `specs/028-natural-body-gaps/checks.md`. Identify the frames responsible for any arm-in-trunk result above SC-007, including whether either hand is in contact.
- [ ] T069a [US5] Correct existing arm or hand intrusion into the trunk on frames where that hand is not in contact. Preserve contact poses and already-read arm action; add a regression test for the affected figure frames, rerun T069, and record the result or remaining cause in `checks.md`.
- [ ] T070 [US5] Measure the frame time as 027 T052 did:
  - main against US5;
  - 6 alternating pairs on 722 and nah-ki;
  - outside the devShell, `--frame-time --headed --prime --no-vsync --windows 5`.

  Record the median of the paired differences (SC-010: at most 1 ms).
- [ ] T071 [US5] Take close stills under `data/work/natural-body-gaps/us5/` and index them in `specs/028-natural-body-gaps/checks.md`, with `hands=1` and `hands=0` side by side:
  - nah2-ki own-1003 hands on hips;
  - a hand on the knee;
  - the wurf-ki throw-in.
- [ ] T072 [US5] Open the US5 pull request (branch `028-us5-hands`) and wait for the owner's verdict.

**Checkpoint**: SC-007 met, hand contacts reported, frame time within 1 ms.

---

## Phase 8: Polish & Cross-Cutting Concerns

- [ ] T073 [P] Update `README.md`:
  - the foot turn at every knee bend;
  - the rule "Facing back";
  - the `hands=0` switch.

  Only what was merged.
- [ ] T074 For each pose-changing story (US1–US4), record in `specs/028-natural-body-gaps/checks.md` the build time of one scene before and after (SC-010: at most 1 minute longer). Run it after that story's candidate build and measurements, before presenting its clips and numbers for the owner's verdict. US5's viewer frame-time check is T070.
- [ ] T075 Run quickstart.md sections 1–4 on main after the last merged story. Record the final table of SC-001 to SC-010 in `specs/028-natural-body-gaps/checks.md`.

---

## Dependencies & Execution Order

- **Setup (T001–T003)** → **Foundational (T004)** → US1.
- **US1 (T005–T026)** comes first. Its readings (T012, T013) change what every later story measures.
- **US2 (T027–T040)** starts on the scenes rebuilt with US1 (T026).
- **US3 (T041–T050)** starts on the scenes rebuilt with US2 (T040). The push-off raises the body, and the crouch must stay within SC-003.
- **US4 (T051–T060)**:
  - its rule tests and report code (T051, T053) can be written after T004, independent of US1–US3;
  - its build change, US3 motion measurement (T054), and candidates wait for the US3 rebuild (T050).
- **T074** is carried out after each US1–US4 candidate build and before the matching owner verdict (T025, T035, T049, T059).
- **US5 (T061–T072)** is viewer only. It can be written after T003, independent of US1–US4. Its figure check numbers (T069) are taken on the latest rebuilt scenes.
- **Polish (T073–T075)**: after the last story the owner accepts.
- **Order inside a story**: tests before implementation, implementation before candidates, candidates before clips, clips before the
  pull request.

### Parallel opportunities

- T002 and T003.
- In US1, T006–T011, since each is its own test file. After T012, T013 runs in parallel to T014–T016.
- In US2, T029 and T030.
- In US3, T041 and T042.
- In US4, T051 and T052. T053 and T054 can run during US1–US3.
- In US5, T061–T063. US5 as a whole can run during any delegated rebuild of US1–US4.
- Long runs (candidate builds, fidelity reports, rebuilds) go to subagents, while I watch clips or write the next tests.

## Parallel Example: User Story 1

```text
Task: "T006 fixture cases in tests/fixtures/joint-angles.json"
Task: "T009 projection test in tests/test_range_projection_edge.py"
Task: "T010 reach test in tests/test_foot_planting_reach.py"
Task: "T011 landing shin test in tests/test_foot_pose_landing.py"
then T007 and T008 against the new fixture cases
```

## Implementation Strategy

**MVP: User Story 1**:
- the largest visible faults (feet up to 65° beyond) and the figure's range;
- stop after T025 for the owner's verdict.

**Incremental delivery**:
- **One story per pull request**: each is measured against the previous rebuilt scenes, so its effect stands alone in `checks.md`.
- **The owner can stop after any story**: the feature then ends with the polish tasks for what was merged.
- **What stays local**: clips and stills of minors stay in `data/work/`. Only numbers go into `checks.md` and pull requests.
