---
description: "Task list: Own Reference Instead of Veo"
---

# Tasks: Own Reference Instead of Veo

**Input**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md),
[contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: The constitution requires tests with every behaviour change, in their own files. The tool is
`unittest`, invoked as `.venv/bin/python -m unittest discover -s tests`.

**Rules for all tasks**:
- Worktree `../matchspace.worktrees/003-eigene-referenz`;
- Conventional Commits without agent notes;
- no absolute paths;
- no images in checked-in files or under `web/data/`;
- Veo only with `--veo` and in the comparison run;
- screenshots and image excerpts only in the scratchpad.

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup

- [X] T001 In the worktree, check the links (`data`, `models`, `.venv`, `.specify`, `web/data`, `web/models`);
  `.venv/bin/python -m unittest discover -s tests` must be green.

---

## Phase 2: Foundational (blocks US1 and US2)

**Purpose**: The evaluation's assignment (which detection belongs to which player) exists as a file.

- [X] T002 [P] Extend `tests/test_own_scene.py`, `write_identity(path, players, events, numbers, fps)`:
  - **Shape**: The written file has the fields from [data-model.md](data-model.md) "Assignment of the evaluation"
    (`fps`, `players` with `team`, `keeper`, `number`, `detections` as [[frame, lens, box]] ordered by time,
    `events`, `numbers`, `stamp`).
  - **Stamp**: The stamp changes when a detection of a player changes, otherwise not.
  - **Content**: no image data, no ground positions.
- [X] T003 `tools/own_scene.py`:
  - `split_and_link` returns splits and merges as events (`{kind, frame, players, reason}`).
  - `with_numbers` writes `{det}.identity.json`; player names as in the viewer (`own-7`, `opponent-1003`).
  - **Check**: Re-evaluate both scenes. `tracks.bin` has the same checksum as before, no behaviour changes.
  - Commit `refactor(identity): write the player assignment of a scene`.

**Checkpoint**: `{det}.identity.json` exists for 705 and 722.

---

## Phase 3: User Story 1 – Decide disputed spots yourself (P1) 🎯 MVP

**Goal**: The tool finds the disputed spots and the check spots. The user decides them with a few keys, and the
answers stay saved.

**Independent Test**: For 705, decide all spots and time it. Every spot has an answer, and the reference file
contains no images and no names.

### Tests for User Story 1

- [X] T004 [P] [US1] `tests/test_reference.py` (pure logic), with artificial players made of detections:
  - **Segments**: A spot cuts the people involved into before and after.
  - **Answers**:
    - "as proposed": everyone remains his person;
    - "swapped": crosswise;
    - "other person": new person;
    - "unclear": segments after the spot do not count until a later answer links them;
    - track start: assigned to an ending track results in the same person.
  - **Persons**: Union-find across several spots; segments without an answer remain their own persons.
  - **Numbers**: A number entered by the user applies to the whole person.
  - **Re-finding**: After a new evaluation with different player names, an answer is re-found via its anchors (same
    frame, box overlap > 50%). Without a matching box it is orphaned.
  - **Contradictions (FR-015)**: same person in two places at the same time, same number for two persons of a team,
    one person in two teams.
  - **Repetition**: Answers with `repeat` do not count for the reference.
- [X] T005 [P] [US1] `tests/test_review_spots.py`, with artificial assignments:
  - **Occlusion**: Boxes of the same lens overlap by more than 30% of the smaller box, then there is a spot. Not at
    20% or in different lenses.
  - **Track end**: An end more than 1 m inside the lines gives a spot. Not at the edge of the pitch and not at the
    start or end of the scene.
  - **Merging**: Spots with shared players under 1 s apart become one.
  - **Events**: split, merge, "check number" (once per player with a number, at the best back reading) and "number
    uncertain" (confidence 0.5–0.9 from at least 2 windows).
  - **Check spots**: 5 per scene, only in segments without a reason, repeatable with a fixed seed.
  - **Order**: by `priority` descending.
  - **Extending**: A second run keeps existing answers, assigns them to the new spots and reports orphaned ones.
  - **Clip**: `from`/`to` lie 1.5 s before and after the spot; `crop` covers all those involved.

### Implementation for User Story 1

- [X] T006 [US1] `tools/reference.py` (pure logic) per [data-model.md](data-model.md):
  - `Spot`, `Answer` and `Person` as `dataclass`;
  - `segments(identity, spots)`, `persons(identity, spots, answers)`;
  - `refind(answers, identity)`, `conflicts(...)`.
- [X] T007 [US1] `tools/review_spots.py` per [contracts/cli.md](contracts/cli.md):
  - `find_spots(identity, det, cam, readings, fps)` with the reasons from [research.md](research.md) R1, plus
    `control_spots(..., seed, n=5)`;
  - **CLI**: writes or extends `{det}.reference.json` atomically and prints the number of spots per reason and open
    ones.
  - `--veo`: additionally spots "Veo sees differently". Without this option nothing is imported from Veo.
- [X] T008 [US1] Generate and count the spots for 705 and 722 (expectation 30–50 per scene).
  - If there are clearly more: adjust the occlusion thresholds in [research.md](research.md) R1 and justify it.
  - Commit `feat(reference): find contested spots for manual review`.

### Tests and implementation of the review tool

- [X] T009 [P] [US1] `tests/test_review_server.py`, server in a thread on a free port:
  - **Video**: `GET /video` with `Range: bytes=0-99` gives 206 with 100 bytes.
  - **Spots**: `GET /spots` returns spots and answers.
  - **Answer**: `POST /answer` saves, and the file is valid JSON afterwards.
  - **Errors**: A malformed answer gives 400; a path such as `/../data` gives 404.
  - **Reachability**: The server listens only on `127.0.0.1`.
- [X] T010 [US1] `tools/review_server.py` per [contracts/review-api.md](contracts/review-api.md) (standard library
  only; atomic writing via temporary file and rename).
- [X] T011 [US1] `/review` page: `web/app/pages/review.vue`, `web/app/components/review/`, `web/app/lib/review/`:
  - **Display**: List of the spots with reason and state. For each spot the clip plays in a loop; lens cropped and
    enlarged, boxes of those involved with letters, before and after.
  - **Keys**:
    - `Enter`: as proposed;
    - `V`: swapped;
    - assign per letter, `N` other person (the task first named `A`), `U` unclear;
    - digits: number;
    - `←`/`→` browse, space bar pause.
  - **Feedback**: Show warnings from the answer; progress "open n"; after reloading continue at the next open spot.
  - **Privacy**: no external resources (no CDN, no fonts).
- [X] T012 [US1] Check by hand:
  - Start the server for 705 and take a screenshot of a spot with headless Chromium (scratchpad only).
  - Look: Boxes sit on the players, letters are legible.
  - Commit `feat(reference): local review tool for contested spots`.
- [ ] T013 [US1] **User step, now voluntary** (the user wants to decide only unclear things, preferably nothing; clear spots are answered by the evaluation itself, research.md R14):
  - decide the disputed spots of 705 and 722, stop the time;
  - for each scene decide 5 spots a second time (repetition, SC-004).

  Result: duration, share of "unclear", agreement of the repetitions. Record in [research.md](research.md).

**Checkpoint**: An own reference exists for both scenes.

---

## Phase 4: User Story 2 – Measure against the own reference (P2)

**Goal**: All metrics come from the own reference. Veo appears only as a second column alongside.

**Independent Test**: The report for 705 is generated without and with `--veo`. Under `own` the values are the
same, only the second report has `veo` with a contradiction list.

- [X] T014 [P] [US2] Extend `tests/test_jersey_eval.py` (artificial assignment and reference):
  - **Metrics**: identities per person, wrong time, switches and numbers against persons of the reference;
    segments after "unclear" do not count.
  - **Coverage**: Open and orphaned spots are counted; the estimate from the check spots is the share with an error.
  - **Veo column**: Matching via the raw ground points without an offset; a contradiction is listed.
  - **Without Veo**: If `--veo` is missing, `veo_tracks` is not imported (test via `sys.modules`).
- [X] T015 [US2] `tools/jersey_eval.py` per [contracts/eval-report.md](contracts/eval-report.md) and
  [contracts/cli.md](contracts/cli.md):
  - new invocation form `DETECTIONS.json CAMERA.json [--veo …]`;
  - measurement per detection;
  - `depth_offset` and `shift_depth` are dropped; the tests from feature 002 for them are replaced by the new ones.
- [X] T016 [US2] Measure 705 and 722 without and with `--veo` (research.md R15; coverage thin, see there).
  - Reassess the values from features 001 and 002: wrong time, switches, identities and numbers according to the
    own reference against according to Veo.
  - Record in [research.md](research.md).
  - Commit `feat(numbers): measure against the own reference, Veo as second opinion`.

---

## Phase 5: User Story 3 – Check ground position without Veo (P3)

**Goal**: It is clarified which position source is right in depth. The finished scene is corrected if it is wrong.

**Independent Test**: The `lines` report for both scenes has at least 20 line spots and median and spread per
source.

- [X] T017 [P] [US3] `tests/test_line_check.py` with an artificial camera (from `veo_camera`, simplified lenses):
  - **Hit**: An ankle that falls on the projection of `touch+` is a line spot with the line point as the true
    position.
  - **Error per source**: A position 0.8 m farther from the camera gives a depth error of +0.8 and across 0.
  - **Exclusions**: A foot that moves by more than 2 pixels over 3 frames does not count; neither does a line point
    that is not bright in the background image.
  - **Limit**: at most 3 spots per player and second.
- [X] T018 [US3] `tools/line_check.py` per [contracts/cli.md](contracts/cli.md):
  - reused are `veo_camera.model_lines`, `project`, `to_ground` and `brightness`;
  - sources: scene (`tracks.bin`), box bottom edge, foot point from joint points, Veo with `--veo`.
- [X] T019 [US3] Check and evaluate both scenes:
  - **Control image**: View excerpts of some line spots in the scratchpad.
  - **Decision**: Does the scene, Veo or neither carry the offset of 0.9 m?
  - **Record** in [research.md](research.md).
  - Commit `feat(scene): check ground positions against pitch lines`.
- [X] T020 [US3] Dropped: The finished scene does not carry the error (research.md R5, result). Only if the finished scene carries the error:
  - Fix the cause in `tools/veo_scene.py` (presumably `feet_on_ground`) and secure it with a test in
    `tests/test_line_check.py`.
  - Re-evaluate both scenes. Afterwards run `line_check.py`, `review_spots.py` (answers must be re-found, FR-006)
    and `jersey_eval.py` again.
  - Commit `fix(scene): place players at their feet in depth`.

---

## Phase 6: User Story 4 – Operation entirely without Veo (P4)

**Goal**: A scene can be evaluated without Veo files, with the same position and clock as before.

**Independent Test**: The check run under `no_veo_check.py` runs through for both scenes. `tracks.bin` is the same,
and the clock is correct.

- [X] T021 [P] [US4] `tests/test_own_match.py`:
  - **Match folder**: A match description gives `meta.json` with periods including `videoStartS`, pitch dimensions
    from the camera, teams and without movement data.
  - **Rejection**: invalid colour, descending periods, personal names in fields that must not have any (only
    `name`, `teams.*.name`).
  - **Clock**: The clock of a scene from video second 705 is `clockStartS + (705 − videoStartS)`.
- [X] T022 [P] [US4] `tests/test_no_veo_check.py`:
  - A child process that opens a file in a forbidden folder aborts with an error.
  - An explicitly released file may be read.
  - Output folders with `veo-` in the name are not affected.
- [X] T023 [US4] `tools/own_match.py` per [contracts/match-description.md](contracts/match-description.md).
  - Also create `data/work/veo-2026-11-01/match.json`.
  - The user has confirmed the kick-off times (126 s and 3434 s).
- [X] T024 [US4] `tools/veo_scene.py`:
  - In operation without Veo read only match periods, clock, pitch, teams and source from the match folder, no
    movement data.
  - Determine the period via the last kick-off before the scene.
- [X] T025 [US4] `tools/no_veo_check.py` per [contracts/cli.md](contracts/cli.md) (`sys.addaudithook`,
  `--forbid`, `--allow`, runs the tool with `runpy`).
- [X] T026 [US4] `tools/veo_camera.py`:
  - **Start**: from a grid of camera positions (height 4–15 m, 2–20 m behind the touchline, along the line, view
    toward the centre); the best by hand-point error.
  - **Without Veo**: `read_veo` only for the lens data; `-` instead of hand points aborts with a clear message.
  - **Check**: The new camera lies at most 0.1 m and 0.1° from `camera.json`, with the same line error.
  - Commit `feat(camera): calibrate without Veo start values`.
- [X] T027 [US4] Comparison run:
  - Create the own match folder (`own_match.py`, `veo_ground.py`, `veo_backdrop.py`).
  - Evaluate both scenes under `no_veo_check.py --forbid web/data/veo-2026-11-01`.
  - Compare `tracks.bin` with the run against the Veo base match (same checksum); compare the clock in `meta.json`.
  - Commit `feat(scene): run scenes from an own match description`.

---

## Phase 7: Polish & Cross-Cutting

- [X] T028 [P] Write `docs/adr/0003-own-reference.md`:
  - Veo only as a second opinion;
  - truth from own answers at disputed spots, with check spots;
  - position from the pitch geometry;
  - lens data of the camera remain an input;
  - deliberate trade-off "only disputed spots".
- [X] T029 [P] `README.md`:
  - **Flow**: marking, measuring, position check, operation without Veo, `match.json`.
  - **Outdated statements**: reassess measured values "against Veo"; remove the note on Veo start values and clock.
- [X] T030 Checks:
  - unit tests green;
  - `git ls-files` without new image files;
  - `git grep -nE "/home/|~/" -- . ':!specs'` empty;
  - new modules under 400 lines;
  - the page loads nothing from outside (`grep -rn "http" web/app/pages/review.vue web/app/components/review web/app/lib/review`).
- [X] T031 Walk through [quickstart.md](quickstart.md) (result and missed goals: research.md R16).
  - Record measured values and missed goals in [research.md](research.md) and at the end of this file.
  - Commit `docs: record own reference results`.

---

## Dependencies & Execution Order

- **Phase 1 → Phase 2**: T003 needs T002.
- **US1**:
  - after Phase 2;
  - T006 after T004, T007 after T005 and T006;
  - T010 after T009, T011 after T010;
  - T013 (user) after T012.
- **US2**: after US1 including T013, because without answers there is nothing to measure.
- **US3**: needs only Phase 1. Can run while the user marks. T020 only if T019 shows an error of the scene.
- **US4**: needs only Phase 1. T027 after T023–T026.
- **Polish**: after all stories.

### Parallel Opportunities

- T004 ∥ T005 (different test files);
- T009 ∥ T006/T007;
- US3 and US4 ∥ T013 (user marks);
- T021 ∥ T022;
- T028 ∥ T029.

## Implementation Strategy

- **MVP**: Phase 2 and US1. After that you can mark.
- **While marking**: US3 (position) and US4 (without Veo), both independent of your answers.
- **Then US2**: measure against the own reference. If US3 has resulted in a correction of the scene, the measurement
  uses the corrected scene; the answers remain valid via their anchors.
