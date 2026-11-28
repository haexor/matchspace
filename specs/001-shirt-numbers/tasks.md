---
description: "Task list: Shirt numbers from the video"
---

# Tasks: Shirt Numbers from the Video

**Input**: Design documents from `specs/001-shirt-numbers/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md),
[data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: The spaex constitution demands tests with every behaviour change, in their own files. Therefore
every story has test tasks.
- Tool: `unittest` from the standard library.
- Invocation: `.venv/bin/python -m unittest discover -s tests`.
- Test files put `tools/` on `sys.path` themselves, because the tools have no package structure.

**Organization**: Tasks grouped by user story; every story can be checked on its own.

**Rules for all tasks**:
- Work only in the worktree `../matchspace.worktrees/001-rueckennummern`.
- Commits follow Conventional Commits, without hints of agents or tools and without `Co-authored-by`.
- No absolute paths in checked-in files.
- No image and no crop of a player in checked-in files or under `web/data/`.
- No network access.
- New Python functions with type annotations.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different file, no open dependency)
- **[Story]**: US1–US4 from [spec.md](spec.md)

---

## Phase 1: Setup

**Purpose**: Test scaffold and clean-up before code is written

- [X] T001 Add `__pycache__/` to `.gitignore`. Commit `chore: ignore python bytecode caches`.
- [X] T002 Create folder `tests/` with `tests/__init__.py` (empty) and `tests/helpers.py`.
  - `helpers.py` inserts `tools/` into `sys.path` relative to its own file, with `Path(__file__).parent`,
    without an absolute path.
  - Afterwards check: `.venv/bin/python -m unittest discover -s tests` finds 0 tests and ends with exit 0.
  - Commit `test: add unittest scaffold`.

---

## Phase 2: Foundational (blocks all stories)

**Purpose**: Detach the parts without Veo from `veo_scene.py` (refactor without behaviour change), so that the
numbers can hook in there and `veo_scene.py` does not grow further

- [X] T003 Secure a comparison baseline: evaluate scene 705 without Veo per README step 5 with `-`.
  - The target is a folder under `data/work/` outside `web/data`.
  - Note the `sha256sum` of `meta.json` and `tracks.bin` from it, local and not checked in.
- [X] T004 Create `tools/own_scene.py` and move the following unchanged from `tools/veo_scene.py` into it:
  - the functions `own_ball`, `attach_ball`, `own_identities`;
  - the constants `BALL_GAP`, `BALL_REACH`, `BALL_AT_FOOT`, `TEAM_OF_COLOUR`, `KEEPER_INSIDE`, `KEEPER_MIN`,
    `MIN_APPEARANCE`, `OWN_SAME`, `OWN_GAP`, `OWN_ID`.

  `veo_scene.py` imports them from there. Adapt the docstrings of `veo_scene.py` and `own_scene.py` to the new
  situation.
- [X] T005 [P] `tests/test_own_scene.py`:
  - `attach_ball` with a synthetic foot and ball track: a ball within `BALL_REACH` moves to `BALL_AT_FOOT` at
    the tip of the foot, further away it stays unchanged.
  - `own_ball`: a gap ≤ `BALL_GAP` is bridged in a straight line, longer ones are not.
- [X] T006 Evaluate scene 705 again as in T003. The checksums of `meta.json` and `tracks.bin` must be equal.
  Then commit `refactor(scene): move veo-free scene parts to own_scene`.

**Checkpoint**: Scene without Veo unchanged, tests green; the stories can begin.

---

## Phase 3: User Story 1 – Shirt number per player from the video (P1) 🎯 MVP

**Goal**: Every track gets a number with confidence from the video or stays "unknown", without Veo.

**Independent Test**: For scene 705, call `tools/jersey_reader.py read`. The console reports the best number
and confidence per track; spot checks against the video are right. Tracks without a legible back stay unknown.

### Tests for User Story 1

- [X] T007 [P] [US1] `tests/test_jersey_synth.py`:
  - `make_sample(number, rng)` returns `uint8[32, 40]`.
  - The same seed yields the same pixels.
  - Class 0 ("no number") is possible.
  - If a font is missing, a dedicated exception `FontNotFound` is raised instead of an empty image. For this,
    replace `fc-match` using `unittest.mock`.
- [X] T008 [P] [US1] `tests/test_jersey_reader.py`, one test each for:
  - `is_back_view(kp)`: true for `lShoulder.x < rShoulder.x − 2`, nose confidence < 0.5 and shoulders as well
    as hips ≥ 0.3; false for a front view, a confident nose or unconfident hips.
  - `back_quad(kp)`: returns a quadrilateral from the shoulder line to 65 % towards the hip line, width 1.15 ×
    shoulder width.
  - `back_height(kp)`: below 24 px there is no crop.
  - `reading_weight(height_px)`: 24 px → 0.3, ≥ 32 px → 1, linear in between.
- [X] T009 [P] [US1] `tests/test_jersey_identity.py` (voting, squad):
  - **Clear majority**: A track with many clear readings of 15 gets 15.
  - **Similar digits**: Readings that spread over 6 and 9 yield unknown (FR-003, scenario 3).
  - **Dependent readings**: Readings in only a single 0.4 s window yield unknown (≥ 3 windows needed), and so
    do three windows within 0.8 s (`span_s` ≥ 1 needed).
  - **"No number"**: Readings with p(none) ≥ 0.5 do not count.
  - **Squad**: If it is given, a number outside it is never assigned (FR-012).
  - **Referee**: Tracks of the team `referee` stay without a number (FR-006).

### Implementation for User Story 1

- [X] T010 [P] [US1] `tools/jersey_synth.py`: synthetic back crops per [research.md](research.md)
  R2.
  - **Fonts**: `find_fonts()` searches via `fc-match` for bold sans-serif fonts (DejaVu Sans Bold,
    Liberation Sans Bold, DejaVu Sans Condensed Bold) and raises `FontNotFound` if none is there.
  - **Crop**: `make_sample(number: int, rng: np.random.Generator) -> np.ndarray` with `number` 0–99,
    0 = no number. Drawn at random:
    - shirt and number colour with minimum contrast, also dark on light;
    - fabric folds as brightness waves;
    - perspective ±25°, rotation, position, size;
    - downscaling to 10–26 px digit height and scaling up again;
    - motion blur, noise, JPEG quality 25–80;
    - occlusion by stripes and cut-off digits.
  - **Output**: grayscale 32×40 with normalised contrast.
  - **Batch**: `batch(n, rng) -> (x, y)` for training.
  - Under 400 lines.
- [X] T011 [US1] `tools/jersey_reader.py`, network and training part (CLI see [contracts/cli.md](contracts/cli.md)):
  - **Network**: small CNN with 100 outputs (0 = none, n = number n), input 1×32×40, around 0.2–0.5 million
    weights.
  - **Training**: `train` with a fixed `--seed`, batches from `jersey_synth.batch`.
  - **"No number" from real scenes**: optionally `--negatives DETEKTIONEN.json …`. These are crops of players
    who face the camera (`is_back_view` false, nose confident), only in memory.
  - **Result**: Output of the hit rate on a held-out synthetic set. Save to
    `models/jersey-digits.pt` (default, relative to the repo).
  - GPU if present, otherwise CPU.
- [X] T012 [US1] `tools/jersey_reader.py`, crops part:
  - **Functions**: `is_back_view`, `back_quad`, `back_height`, `reading_weight` as in T008.
  - **Crop**: `crop_back(frame, quad) -> uint8[32, 40]` with perspective rectification, grayscale and
    normalised contrast.
  - **Joint keypoints**: come from `{det}.keypoints.npz` via `index[frame, lens]` and the box number
    `row[8]` of the track row (`track_players.detections`, column 8). Lens is column 3.
  - **Frame access**: as in `track_players.track_hues` or `tools/veo_looks.py`. The video is opened once,
    every second frame is read.
- [X] T013 [US1] `tools/jersey_reader.py`, reading part:
  - **Function**: `read_tracks(video, det, keypoints, tracks, model_path) -> list[Reading]`. `Reading` is
    a `dataclass` with the fields `track: str`, `frame: int`, `probs: float[100]` ("sum 1") and
    `weight: float` ("0.3 to 1").
  - **No reading**: Tracks of the team `referee` are skipped.
  - **Computing**: Crops go through the network in batches.
  - **Cache**: `{det}.numbers.npz` per [contracts/numbers-cache.md](contracts/numbers-cache.md)
    with `stamp` from the mtimes of video, detections and model plus format version. If it is current,
    nothing is read again.
  - **CLI `read`**:
    - prints the best number and confidence per track;
    - `--crops ORDNER` writes check crops only if the folder lies under `data/work/`, otherwise abort
      with a message (FR-009).
- [X] T014 [US1] `tools/jersey_identity.py`, voting (pure logic, without file or video access):
  - **Data type**: `TrackNumber` as a `dataclass` with `track`, `ranked: list[tuple[int, float]]`, `windows`
    and `span_s`.
  - **Function**: `vote(readings, fps, squad=None) -> dict[str, TrackNumber]`.
  - **Which readings count**: only those with p(none) < 0.5; per 0.4 s window only the best.
  - **Track score per number**: Σ w · log(p_k + 0.01). With a squad, numbers outside it are
    removed before normalising, then normalised.
  - **Supported**: confidence ≥ 0.9, `windows` ≥ 3 and `span_s` ≥ 1. The thresholds are module constants with
    a comment.
- [X] T015 [US1] `tools/jersey_identity.py`: `load_squad(path) -> dict[str, frozenset[int]]` per
  [contracts/squad-list.md](contracts/squad-list.md).
  - **Allowed**: keys only `own` and `opponent`; values integers 1–99 without duplicates.
  - **Error**: On violation a dedicated exception `SquadError` with a message is raised.
  - **Missing key or empty list**: all numbers allowed.
- [X] T016 [US1] Integration into `tools/own_scene.py`:
  - **Flow**: After filtering the tracks in `own_identities`, `jersey_reader.read_tracks` and
    `jersey_identity.vote` are called.
  - **Keys**: Tracks with a supported number get `(team, number)`, otherwise as before
    `(team, OWN_ID + k)`.
  - **Until US2**: Two tracks with the same key both provisionally keep `OWN_ID` keys (the more confident one
    gets the number), until US2 takes over the assignment.
  - **Without a model**: If `models/jersey-digits.pt` is missing, there is a notice, and all tracks are unknown
    as today.
- [X] T017 [US1] `tools/veo_scene.py`:
  - **Option**: Accept `--kader KADER.json`. It is checked with `load_squad` before the evaluation and
    aborted with exit ≠ 0 on `SquadError`. It is passed on to `own_identities`.
  - **Clock**: The time for reading is reported separately via the existing `clock()` (SC-005).
  - **Cache stamp**: Raise `CACHE_VERSION`.
- [X] T018 [US1] Train the model: `.venv/bin/python tools/jersey_reader.py train --negatives …705… …722…`.
  - Synthetic hit rate ≥ 95 %.
  - Then run `read` for both scenes and check 10 tracks against the video on a sample basis, with
    `--crops` under `data/work/`.
  - Put the result briefly into the commit text, without images.
  - Commit `feat(numbers): read jersey numbers from video with a local recogniser`.

**Checkpoint**: US1 can be checked on its own: numbers per track on the console and in `own_identities`,
unknown instead of guessed.

---

## Phase 4: User Story 2 – One player, one identity (P2)

**Goal**: No number twice at the same time; pieces with the same number become one player.

**Independent Test**: In scene 705, against the state before US2, count into how many identities players fall
apart. No frame has a duplicate number per team.

### Tests for User Story 2

- [X] T019 [P] [US2] Extend `tests/test_jersey_identity.py` (assignment, merging):
  - **Overlap**: Two tracks overlapping in time with the same best number → the more confident one keeps it.
    The other gets its second best only if that one is also supported, otherwise unknown (FR-004,
    scenario 2).
  - **Same number, no overlap**: Two tracks with the same number, gap with
    distance ÷ gap ≤ 8 m/s → one `Player` with both pieces (FR-005, scenario 1).
  - **Too fast**: The same with > 8 m/s → not merged, the number stays with the more confident one.
  - **Without number**: Unknown tracks are never merged.
  - **Teams separate**: The same number in `own` and `opponent` at the same time is allowed.
  - **Invariant**: In random scenarios (fixed seed) there are never two simultaneously visible players of a
    team with the same number.

### Implementation for User Story 2

- [X] T020 [US2] `tools/jersey_identity.py`: `Player` as a `dataclass` with `id`, `team`, `tracks`,
  `number: int | None` and `confidence`, plus `assign(track_numbers, spans, positions) -> list[Player]`.
  - **Assignment**: per team greedily in descending order of confidence. A conflict means overlap in time with
    a track that already wears the number; then the second best, if supported, otherwise `None`.
  - **Comment**: `ponytail:` with ceiling: greedy instead of optimal assignment, upgrade would be integer
    optimisation.
- [X] T021 [US2] `tools/jersey_identity.py`: `merge_by_number(players, positions, fps) -> list[Player]`.
  - **When**: same team and number, no overlap, distance from end to start ÷ gap ≤ 8 m/s
    (constant `MERGE_SPEED`).
  - **Result**: `id` is that of the first track. `stitch` in `track_players.py` stays unchanged.
- [X] T022 [US2] `tools/own_scene.py`: use `assign` and `merge_by_number` instead of the provisional rule from
  T016.
  - **Return**: A player with several pieces delivers his frames merged under one key
    `(team, number)`.
  - **Gaps**: They are still bridged only up to `OWN_GAP`. The existing removal of duplicate tracks
    (`OWN_SAME`) stays before the assignment.
- [X] T023 [US2] Evaluate scenes 705 and 722.
  - Check that no number is duplicated per team in any frame.
  - Compare identities per player roughly against the state before US2 (number of entities).
  - Commit `feat(numbers): keep one identity per jersey number`.

**Checkpoint**: US1 and US2 together; fewer identities, no duplicates.

---

## Phase 5: User Story 3 – Numbers in the viewer (P3)

**Goal**: Shirt, sign and selection show the number; unknown players are marked.

**Independent Test**: Open `?match=veo-szene-705-eigen`; a player with a number shows it in all three places,
an unknown one appears as `Wir ? (S4)` (German UI text: own team, number unknown, track name S4) without a
number on the shirt.

### Tests for User Story 3

- [X] T024 [P] [US3] Extend `tests/test_own_scene.py`: The function that builds an entity (from T025)
  returns:
  - **Number known**: `{"id": "own-15", "kind": "player", "team": "own", "number": 15}` without `label`.
  - **Number unknown**: `{"id": "own-1004", …, "label": "S4"}` without `number`; goalkeeper `label: "TW"`.
  - **IDs**: The ranges 1–99 and ≥ 1001 do not overlap.
  - **No image data**: No field contains image data (FR-009).

### Implementation for User Story 3

- [X] T025 [US3] `tools/own_scene.py`: `player_entity(key, keeper, name_index) -> dict` per
  [contracts/viewer-entities.md](contracts/viewer-entities.md). In `tools/veo_scene.py` (place with
  `"label": "TW" if key in keepers else f"S{…}"`) use this function. Check that the reverse path
  `key = (e["team"], int(e["id"].rsplit("-", 1)[1]))` is right for both ID kinds.
- [X] T026 [US3] `web/main.js`:
  - **Selection**: Players without `number` show `${team} ? (${label})`, with a number `${team} ${number}`.
  - **Sign**: `numberSprite` gets `?` when the number is missing.
  - **Shirt**: stays as before, `create(kit, e.label ? null : e.number, …)`; without a number, no figure
    on the back.
  - **Cache version**: In `web/index.html` and the imports raise `?v=12` to `?v=13`.
  - Only these few lines, no refactor of `main.js`.
- [X] T027 [US3] Evaluate scenes 705 and 722 again, then run `tools/veo_looks.py` again, so that the
  IDs match.
  - Check in the viewer: one player with a number, one without, and follow a player across the scene.
  - A screenshot only in the scratchpad, not in the repo.
  - Commit `feat(viewer): show read jersey numbers and mark unknown players`.

**Checkpoint**: Numbers visible to coaches.

---

## Phase 6: User Story 4 – Cross-check the hit rate (P4)

**Goal**: Measure right, wrong and unknown per team, identities per player, duplicate frames and reading time,
without influencing the result.

**Independent Test**: `tools/jersey_eval.py` for scene 705 prints the report. `meta.json` has the same
checksum before and after.

### Tests for User Story 4

- [X] T028 [P] [US4] `tests/test_jersey_eval.py` with small artificial tracks and references:
  - Counting of `correct`, `wrong`, `unknown` per team.
  - `visible` counts only reference players with a clearly visible back.
  - `identitiesPerPlayer` counts own players from 1 s of matching.
  - `duplicateFrames` detects a duplicate number.
  - An attempt to write the report outside `data/work/` ends with an abort.

### Implementation for User Story 4

- [X] T029 [US4] `tools/track_players.py`: The matching from `compare_veo` becomes
  `match_reference(positions_by_track, truth) -> dict[str, list[tuple[key, int]]]` (track → reference per
  frame).
  - It returns instead of printing. `compare_veo` uses it and prints as before; the output stays
    the same.
  - Test case in `tests/test_jersey_eval.py` or a separate `tests/test_track_players.py`.
- [X] T030 [US4] `tools/jersey_eval.py` per [contracts/cli.md](contracts/cli.md) and
  [contracts/eval-report.md](contracts/eval-report.md).
  - **Inputs**: `meta.json` and `tracks.bin` of the finished scene, the cache `{det}.numbers.npz`
    for the back heights and Veo via `veo_tracks` (imported only here).
  - **Computing**: match via `match_reference` and count.
  - **Output**: console, optionally `--bericht` only under `data/work/`. Nothing is ever written into the
    scene folder.
  - **Reading time**: `readSeconds` from a log line of `veo_scene` or as the argument `--lesezeit`.
- [X] T031 [US4] Measure for scene 705 and 722. The checksum of `meta.json` must be equal before and after the
  measurement (FR-008). Commit `feat(numbers): measure jersey number accuracy against a reference`.

**Checkpoint**: All stories implemented and measurable.

---

## Phase 7: Polish & Cross-Cutting

**Purpose**: Reach the targets, document, comply with the constitution

- [X] T032 Tune the thresholds from [research.md](research.md) R4 only on scene 705 and check on scene 722.
  - Targets: SC-001 ≥ 80 % right, SC-002 ≤ 5 % wrong, SC-003 ≤ 1.3 identities, SC-004 0 duplicate frames,
    SC-005 ≤ 5 min more.
  - For gaps, take the fallbacks from R9 in order; each stage with measured values in the commit text.
  - Name missed targets openly.
- [X] T033 [P] Write `docs/adr/0001-shirt-numbers-without-third-party-data.md`, with context, decision,
  consequences and rejected alternatives:
  - own recogniser, trained only synthetically and with images from our own videos;
  - Veo only as a reference in a separate tool;
  - everything local;
  - no names.

  Commit `docs(adr): record jersey numbers without third-party data`.
- [X] T034 [P] Extend `README.md`:
  - Steps training, reading, `--kader` and measuring with `$W` variables like the existing examples;
  - measurement results of both scenes;
  - limits (small backs, front views, dependence on impure tracks);
  - note that model and readings stay local.

  Adapt the sentence "Spieler ohne Rückennummer" (players without a shirt number) in the usage line and
  docstring of `tools/veo_scene.py`.
- [X] T035 Check whether checked-in files contain images: `git diff --stat main...` and `git ls-files`
  must not show new image files. Also check for absolute paths:
  `git grep -nE "/home/|~/" -- . ':!specs'` must find nothing.
- [X] T036 Check line counts (`wc -l tools/*.py web/*.js`): New modules stay under 400 lines,
  `veo_scene.py` is smaller than before. If something deviates, update Complexity Tracking in
  [plan.md](plan.md).
- [X] T037 Go through [quickstart.md](quickstart.md) completely (steps 0–6). All unit tests must be
  green. Collect results for the later PR text.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (T001–T002)**: immediately.
- **Foundational (T003–T006)**: after Setup; blocks all stories, because all hook into `own_scene.py`.
- **US1 (T007–T018)**: after Phase 2.
- **US2 (T019–T023)**: needs the track numbers from US1 (T014, T016).
- **US3 (T024–T027)**: The viewer part (T026) is possible right after Phase 2. It can be shown with real
  numbers only after US1; it makes sense after US2.
- **US4 (T028–T031)**:
  - T028, T029 and the tool T030 are possible after Phase 2.
  - The measurement T031 needs evaluated scenes with numbers (US1, better US2).
- **Polish (T032–T037)**: after all stories; T032 needs US4.

### Within Each Story

Write tests first and see them fail, then implement. Pure logic before integration, integration before the run
on real scenes. One commit per story completion (see tasks).

### Parallel Opportunities

- T005 parallel to T004, since a file of its own, once the function names are fixed.
- US1:
  - T007, T008 and T009 parallel, all test files.
  - T010 parallel to T014 and T015, because `jersey_synth.py` and `jersey_identity.py` are separate files.
- T026 (viewer) parallel to US1/US2, a file of its own.
- T028 and T029 parallel to US2.
- T033 and T034 parallel.

---

## Parallel Example: User Story 1

```text
Task: "T007 tests/test_jersey_synth.py"
Task: "T008 tests/test_jersey_reader.py"
Task: "T009 tests/test_jersey_identity.py (voting, squad)"
Task: "T010 tools/jersey_synth.py"
Task: "T014 + T015 tools/jersey_identity.py (vote, load_squad)"
# then one after another: T011 → T012 → T013 (one file) → T016 → T017 → T018
```

---

## Implementation Strategy

### MVP First (User Story 1)

1. Phases 1 and 2 (refactor without behaviour change, proven by equal checksum).
2. US1: train the recogniser, read numbers per track, vote.
3. **STOP**: Spot checks against the video. If the reading quality is obviously too weak, first R9 stage 1
   (self-training) before US2.

### Incremental Delivery

US1 (numbers) → US2 (identity) → US3 (viewer) → US4 (measurement) → fine-tuning with measured values. One
commit after each story; the PR goes to main as soon as a remote exists.

---

## Notes

- [P] = different file, no open dependency.
- Check crops and reports only under `data/work/`. Screenshots only in the scratchpad.
- Veo code (`veo_tracks`) is imported exclusively in `tools/jersey_eval.py` and the existing
  `track_players.compare_veo`.

## Implementation status (2026-11-23)

All tasks have been worked on.

**Deviations from the text above** (recorded in research.md, data-model.md and contracts/):
- **Back detection (T008, T012)**: only via shoulder position, without nose.
- **Crop**: upright 40×32 instead of 32×40.
- **Minimum size**: 18 instead of 24 px; full weight from 28 instead of 32 px.
- **Cache (T013)**: readings per detection instead of per track.
- **Synthetic hit rate (T018)**: 92.7 % instead of ≥ 95 %. The check set deliberately contains illegible
  examples; the measurement on the real scenes is what counts.
- **Targets (T032)**:
  - reached: SC-002, SC-004, SC-005, SC-006;
  - missed: SC-001 (67 % instead of 80 %) and SC-003 (2.2 instead of 1.3), reasons and next steps in
    research.md.
- **Additionally**:
  - Self-training on confident own readings (R9 stage 1, `train --pseudo`);
  - Attaching weaker pieces to confidently recognised players;
  - Stamp of the `.virtual_own.npz` cache via the player names.
