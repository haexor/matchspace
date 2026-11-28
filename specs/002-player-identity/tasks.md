---
description: "Task list: One identity per player across the whole scene"
---

# Tasks: One Identity per Player across the Whole Scene

**Input**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md),
[contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: The constitution requires tests with every behaviour change, in their own files. The tool is
`unittest`, invoked as `.venv/bin/python -m unittest discover -s tests`.

**Rules for all tasks**: The same rules apply as in `specs/001-shirt-numbers/tasks.md`:
- worktree `../matchspace.worktrees/002-spieler-identitaet`;
- Conventional Commits without agent notes;
- no absolute paths;
- no images in checked-in files or under `web/data/`;
- Veo only in `tools/jersey_eval.py` and `track_players.compare_veo`.

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup

- [X] T001 In the worktree, check the links (`data`, `models`, `.venv`, `web/data`, `web/models`).
  Also check that DINOv2-small is located under `models/hf` (`HF_HOME` relative to the repo, see T004);
  `.venv/bin/python -m unittest discover -s tests` must be green.

---

## Phase 2: Foundational (blocks all stories)

**Purpose**: Extend the measurement, record the state before the feature, provide features per detection.

- [X] T002 [P] Extend `tests/test_jersey_eval.py`, both functions with artificial assignments:
  - `wrong_time_share(matched)`: A player with 80 frames of main person and 20 frames of another person
    gives 0.2.
  - `switches(matched, fps)`: Switches under 1 s do not count.
- [X] T003 `tools/jersey_eval.py`: functions `wrong_time_share` and `switches` and fields
  `wrongTimeShare` and `switches` in the report, according to [contracts/eval-report.md](contracts/eval-report.md).
  - Then measure the state before the feature for 705 and 722 and store the report under
    `data/work/…/scene_S.identity-before.json`.
  - Expected: wrong time about 6.5 % and 5.7 %, identities 2.24 and 2.17.
  - Commit `feat(numbers): report wrong-person time and identity switches`.
- [X] T004 [P] `tests/test_appearance.py`:
  - **Output**: `describe(crops)` returns vectors of length 1, shape (n, 768). For this the model is
    replaced by a small stand-in network via `unittest.mock`, without a download.
  - **Cache**: `load_or_compute` reads a matching stamp, recomputes if it is outdated, and writes no
    image data (only `frame`, `lens`, `box`, `embedding`, `height`, `stamp`).
- [X] T005 `tools/appearance.py` according to [contracts/appearance-cache.md](contracts/appearance-cache.md) and
  [data-model.md](data-model.md):
  - **Model**: `MODEL_ID = "facebook/dinov2-small"`, `HF_HOME` relative to the repo (`models/hf`).
  - **Features**: `describe(crops)` yields the pooler output and the mean of the image parts, normalised.
  - **Scene**: `read_scene(video, det_path)` processes all detections on the pitch in every 2nd frame,
    with a box crop of 112×224. The height (shoulder to ankle) comes from `{det}.keypoints.npz`. The
    result is `{det}.appearance.npz`; the video is read once.
  - **Without model or on GPU error**: a notice and `None`; the caller then works without appearance.
  - **Scaffold**: image access like `jersey_reader.read_scene`.
  - Commit `feat(identity): describe player appearance per detection`.

**Checkpoint**: Measurement with wrong time is in place, features are in the cache per scene.

---

## Phase 3: User Story 1 – Follow one player across the whole scene (P1) 🎯 MVP

**Goal**: Pieces with a gap are linked when exactly one candidate clearly fits (path, number, height,
appearance).

**Independent Test**: `jersey_eval.py` for 705 and 722. The identities per player decrease, the wrong
time does not rise above the state from T003.

### Tests for User Story 1

- [X] T006 [P] [US1] `tests/test_identity_link.py` (linking), with artificial pieces as
  `{Bild: (x, y)}` plus features:
  - **One candidate**: A gap of 2 s and 4 m with a single reachable candidate is linked.
  - **Not reachable**: 40 m in 1 s are not linked (scenario P1/2).
  - **Simultaneous**: Being visible at the same time for longer than 0.5 s is never linked (scenario
    P1/3).
  - **Two similar candidates**: A distance to the runner-up below the ratio 2 means separate (scenario
    P2/1).
  - **Prohibitions**: Different reliable numbers prohibit (P2/2), likewise a different team (P2/3),
    goalkeeper with outfield player, and two referees with each other.
  - **Numbers**: The same reliable number also links across a long gap, provided it is reachable.

### Implementation for User Story 1

- [X] T007 [US1] `tools/identity_link.py`, linking part (pure logic):
  - **Data types**: `Piece`, `Look` and `Link` as `dataclass` according to [data-model.md](data-model.md).
  - **Costs**: `link_cost(a, b, fps)` for the end of a and the start of b. From the running direction of
    the last 0.5 s the expected position at the start of b is computed. Its uncertainty is 1.5 m plus
    2 m/s × gap, capped at 8 m/s × gap. Cost = distance ÷ uncertainty, plus appearance
    (1 − cosine, weight `LOOK_WEIGHT`) and height (relative difference, weight `HEIGHT_WEIGHT`).
    The same reliable number subtracts `NUMBER_BONUS`. Prohibitions yield `inf`.
  - **Linking**: `link(pieces, looks, numbers, fps) -> list[list[str]]`, greedy by cost, only with
    `margin ≥ MIN_MARGIN` (2) in both directions (best end for a start and vice versa).
  - **Comment**: `ponytail:` with ceiling (greedy instead of network flow).
- [X] T008 [US1] `tools/own_scene.py`:
  - **Flow**: In `with_numbers`, before number assignment, load features (`appearance.read_scene`),
    turn the tracks into pieces, call `identity_link.link` and form players from linked pieces. The
    return shape stays the same (frames of the pieces united under one key).
  - **Without features**: Linking happens only with path and number.
  - **Console**: reports the number of links.
- [X] T009 [US1] `tools/identity_link.py`, CLI according to [contracts/cli.md](contracts/cli.md): output contacts,
  splits (from US2) and links with cost and distance to the runner-up; for checking.
- [X] T010 [US1] Evaluate and measure scene 705. Tune the weights (`LOOK_WEIGHT`, `HEIGHT_WEIGHT`,
  `NUMBER_BONUS`, `MIN_MARGIN`) on 705, then check 722. Commit
  `feat(identity): link track pieces of the same player` with measured values.

**Checkpoint**: Gaps are bridged cautiously.

---

## Phase 4: User Story 2 – Better apart than swapped (P2)

**Goal**: Detect identity switches at contact points and split (FR-011), then re-link.

**Independent Test**: `wrongTimeShare` and `switches` in the report decrease compared with T003.

### Measurement checkpoint (before building it in)

- [X] T011 [US2] Decision on the switch check, with `tools/identity_link.py` and Veo only as a reference:
  - **Candidates**: all contact points (under 1.5 m, same team) in 705 and 722.
  - **Evidence per contact**:
    - Motion: extension of the running direction, straight versus swapped;
    - Number: vote before versus after;
    - Appearance: features per 1 s before and after, against the counterpart in the same time.
  - **Evaluation**: against the known switches from T003.
  - **Criterion**: at least 5 of 7 switches detected, at most 1 false split per scene.
  - **Result**: Which evidence meets the criterion goes into [research.md](research.md) R3. If appearance
    does not carry, it stays only for linking, or `appearance.py` is removed entirely if it brings
    nothing there either.

### Tests for User Story 2

- [X] T012 [P] [US2] Extend `tests/test_identity_link.py` (splitting):
  - **Contacts**: `contacts(pieces, fps)` finds approaches under 1.5 m of the same team, not across
    teams.
  - **Swap**: Two tracks swap their paths at a contact (straight lines that cross and continue
    swapped). Both are split and re-linked crosswise (edge case "Identity switch in both directions").
  - **Passing by**: Two tracks run close past each other without a swap, nothing is split (edge case
    "Brief contact without a switch").
  - **Number**: A switch with number evidence (reliable 7 before, reliable 9 after) is split.

### Implementation for User Story 2

- [X] T013 [US2] `tools/identity_link.py`, splitting part:
  - **Contacts**: `contacts(pieces, fps)`.
  - **Check**: `swap_evidence(contact, pieces, looks, readings)` with the evidence that met the
    criterion in T011.
  - **Splitting**: `split(pieces, contacts) -> pieces` creates pieces `{track}/{k}`.
  - **Readings**: The back readings are split along with the pieces.
- [X] T014 [US2] `tools/own_scene.py`: flow split → link → numbers. The console reports contacts,
  splits and links.
- [X] T015 [US2] Evaluate and measure scenes 705 and 722 (`wrongTimeShare`, `switches`, identities).
  Thresholds of the switch check on 705, check on 722. Commit
  `feat(identity): split tracks at identity switches` with measured values.

**Checkpoint**: less wrong time, no regression in the identities.

---

## Phase 5: User Story 3 – More players with a number (P3)

**Goal**: Numbers are voted per player over all pieces.

**Independent Test**: The correct numbers per scene are at least 7, the wrong ones at most 5 %.

- [X] T016 [P] [US3] Extend `tests/test_jersey_identity.py`: A player made of three pieces with two
  windows each of the same number gets the number, each piece alone does not (scenario P3/1).
- [X] T017 [US3] `tools/own_scene.py` and `tools/jersey_identity.py`: The readings of a player are
  combined under one name, then `vote`, `assign` and `merge_by_number` run at player level. No new voting
  code: The assignment of reading → player happens via `readings_for_tracks` with the player name.
- [X] T018 [US3] Evaluate scenes, run `veo_looks.py` and measure. Then the spot checks in the viewer:
  10 former break points per scene (SC-004), screenshots only in the scratchpad. Commit
  `feat(identity): vote jersey numbers over all pieces of a player`.

---

## Phase 6: Polish & Cross-Cutting

- [X] T019 [P] Write `docs/adr/0002-identity-without-third-party-data.md`:
  - path and number before appearance;
  - image features only local and per scene;
  - measured values from R1 and T011;
  - outlook to several cameras (cross-bearing, higher resolution).
- [X] T020 [P] `README.md`: section "Identity without Veo" with flow, CLI, measured values and limits;
  plus the licence note on Ultralytics YOLO (AGPL-3.0) among the tools.
- [X] T021 Checks:
  - unit tests green;
  - `git ls-files` without new image files;
  - `git grep -nE "/home/|~/" -- . ':!specs'` empty;
  - new modules under 400 lines.
- [X] T022 Go through [quickstart.md](quickstart.md). Record measured values and missed targets in
  [research.md](research.md) and at the end of this file. Commit `docs: record identity results`.

---

## Dependencies & Execution Order

- **Phase 1 → Phase 2** (T003 needs T002; T005 needs T004).
- **US1 (T006–T010)**: after Phase 2.
- **US2**:
  - T011 after T005 and T009 (CLI for evaluating);
  - T012–T015 after T011, because the checkpoint decides which evidence is built in.
- **US3 (T016–T018)**: after US1. Sensible after US2, because split pieces have their own readings.
- **Polish**: after all stories.

### Parallel Opportunities

- T002 ∥ T004 (different test files);
- T006 ∥ T005;
- T012 ∥ T011 evaluation;
- T016 ∥ T013;
- T019 ∥ T020.

## Implementation Strategy

- **MVP**: Phase 2 and US1. Gaps are linked cautiously; the measurement shows how much that brings on its
  own.
- **Then US2**: the checkpoint T011 first. If it turns out negative, splitting happens only with number
  evidence, and SC-002 is openly reported as missed.
- **Then US3**: numbers per player, then viewer spot checks.

---

## Results

Deviations from the plan:
- **Measurement**: `jersey_eval.py` removes a fixed depth offset of the scene relative to Veo (about
  0.9 m), otherwise neighbours in a scrum counted as a swap. Baseline thus 6.9 % and 5.7 % wrong time
  (R0).
- **Checkpoint T011**: No evidence met the criterion. Splitting happens at a foreign shirt colour per
  detection (not in the plan, but already present) and at different reliable numbers; appearance and
  motion do not check switches (R3).
- **Numbers per player (T017)**: came without a step of its own with T014, because voting after linking
  runs over the frames of the whole player; T016 secures this with a test.
- **`veo_scene.py`**: one line changed (camera passed to `with_numbers`), for the height in metres.

Measured values and missed targets: [research.md](research.md) R9. In short: wrong time 6.9 → 5.8 % (705)
and 5.7 → 2.9 % (722); identities stay at 2.2 (SC-001 missed); SC-004 missed (4–6 of 10); numbers
unchanged correct.
