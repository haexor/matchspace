# Implementation Plan: Own Reference Instead of Veo

**Branch**: `003-eigene-referenz` | **Date**: 2026-11-23 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/003-own-reference/spec.md`

## Summary

The measurement should no longer take Veo as the truth, and operation should run entirely without Veo data.

1. **Find disputed spots**: from the evaluation's assignment, by fixed reasons (occlusion, track end in the middle
   of the pitch, split, merge, number, contradiction with Veo) plus 5 random check spots
   ([research.md](research.md) R1).
2. **Let the user decide**: a local review tool (Python standard library as the server, plain page) plays a short
   clip per spot; one key answers "who is who afterwards" (R3).
3. **Reference and measurement**: persons from segments and answers (R2). Measurement is per detection rather than
   via the position of the scene. Veo appears as a second column alongside, without a blanket offset (R4).
4. **Position at pitch lines**: If a foot is on a line, the true position is known. From this follows which source
   is right in depth. If the scene is wrong, it is fixed (R5).
5. **Without Veo**:
   - own match description instead of the Veo base match (R7);
   - calibration without Veo's camera position and corners (R6);
   - proof via an audit hook (R8).

## Technical Context

**Language/Version**: Python 3.12 (`.venv`); page of the review tool in plain JavaScript (like the viewer)

**Primary Dependencies**: existing: NumPy, SciPy, OpenCV; new only the standard library (`http.server`). No new
library, no new model.

**Storage**: local under `data/work/<recording>/` (`<recording>` = recording):
- `{det}.identity.json`: the evaluation's assignment;
- `{det}.reference.json`: spots and answers;
- `match.json`: match description;
- reports.

Own match folder under `web/data/<spiel>/` (`<spiel>` = match; not checked in).

**Testing**: `unittest`. New files:
- `tests/test_review_spots.py`, `tests/test_reference.py`, `tests/test_review_server.py`;
- `tests/test_line_check.py`, `tests/test_own_match.py`, `tests/test_no_veo_check.py`.

`tests/test_jersey_eval.py` is extended.

**Target Platform**: Linux; review tool in Chromium or Firefox on the same computer

**Project Type**: command-line tools (`tools/`) plus a local page (the `/review` route of the web app in `web/`)

**Performance Goals**: find spots in under 10 s per scene; page jumps to the next spot without noticeable waiting;
deciding takes at most 10 minutes per scene (SC-001); position check under 1 minute per scene

**Constraints**:
- Images do not leave the computer; the server listens only on `127.0.0.1`.
- The page loads nothing from outside.
- No names.
- Veo only with `--veo`.

**Scale/Scope**: two reference scenes with 30–50 disputed spots each, about 40 players and about 1000 line events

Open points (NEEDS CLARIFICATION): none.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Checked against `.spaex/constitution.md`.

| Rule (modality) | Status | Evidence |
|---|---|---|
| Worktree on topic branch (MUST) | ✅ | `../matchspace.worktrees/003-eigene-referenz`, branch `003-eigene-referenz` on `002-spieler-identitaet` |
| Conventional Commits, no self-reference (MUST) | ✅ | as in 001/002 |
| Tests in their own files (MUST) | ✅ | six new test files, see above |
| Files over 500 lines (MUST) | ✅ with justification | new modules each under 400 lines. `veo_scene.py` (900) is changed only at the "read base match" spot (about 20 lines); splitting it remains a follow-up feature as in 001. `veo_camera.py` (436) stays under 500. |
| Refactoring separate from behaviour (SHOULD) | ✅ | assignment file first without behaviour change, own commit |
| ADR (MUST) | ✅ planned | `docs/adr/0003-own-reference.md`: Veo only as a second opinion; truth from own answers and pitch geometry; lens data remain an input |
| No absolute paths, no secrets (MUST NOT) | ✅ | paths as arguments; server serves only released files |
| PR to main (MUST) | ⚠️ open | no remote; branch builds on 002 |
| Phase discipline (MUST) | ✅ | builds on 002, which runs for both scenes |
| graphify-first (MUST) | ✅ with note | graph snapshot built before 001; query plus manual check, see below |
| Ponytail: no new dependency (guideline) | ✅ | standard library only; no CDN in the page |
| Privacy (project requirement) | ✅ | reference without images and names; server local only; screenshots only in the scratchpad |

**Candidates checked** (graphify query for lines, calibration, clock, server; plus code by hand):

| Candidate | Decision |
|---|---|
| `veo_camera.model_lines`, `Fit.line_residuals`, `project`, `to_ground` | reused for the position check (lines of the standard pitch, projection into the frame) |
| `veo_camera.main` (start from `read_veo` and `veo_corners`) | start is replaced (grid), `read_veo` only delivers the lens data |
| `veo_scene.main` (base match: periods, clock, pitch, teams, movement data) | in operation without Veo reads only the own match folder |
| `jersey_eval` (`evaluate`, `wrong_time_share`, `switches`, `depth_offset`) | metrics stay, the truth becomes exchangeable (reference or Veo); `depth_offset` and `shift_depth` are dropped |
| `identity_link`, `own_scene.split_and_link` | provide splits and merges for the disputed spots; `own_scene` writes the assignment file |
| `track_players.match_reference` | stays for the Veo column (matching via ground position) |
| Viewer (`web/app/pages/index.vue`) | unchanged; the review tool's page is separate (`web/app/pages/review.vue`) |

**Result**: Gate passed.

## Project Structure

### Documentation (this feature)

```text
specs/003-own-reference/
├── spec.md, plan.md, research.md, data-model.md, quickstart.md
├── contracts/            # cli, review-api, eval-report, match-description
├── checklists/requirements.md
└── tasks.md              # /speckit-tasks
```

### Source Code (repository root)

```text
tools/
├── review_spots.py      # NEW: find disputed spots and check spots, create/extend reference file
├── reference.py         # NEW: persons from segments and answers, re-finding, contradictions (pure logic)
├── review_server.py     # NEW: local server for the review tool (standard library)
├── line_check.py        # NEW: position at pitch lines per source
├── own_match.py         # NEW: match description -> own match folder
├── no_veo_check.py      # NEW: audit-hook check run
├── own_scene.py         # CHANGE: writes {det}.identity.json
├── jersey_eval.py       # CHANGE: truth = own reference; Veo optionally as a second column
├── veo_scene.py         # CHANGE (small): without Veo only the own match folder
└── veo_camera.py        # CHANGE: start without Veo camera position and corners

web/app/pages/review.vue, web/app/lib/review/   # NEW: review tool

tests/ (see Testing)
docs/adr/0003-own-reference.md
README.md
```

**Structure Decision**: Pure logic (`reference.py`, parts of `review_spots.py`) is separate from file and network
access. The page lives separately from the viewer so that the latter stays unchanged.

## Flow

```text
veo_scene (without Veo, own match folder) ──▶ {det}.identity.json
review_spots ──▶ {det}.reference.json (spots)
review_server + /review page ──▶ user decides ──▶ {det}.reference.json (answers)
jersey_eval: identity + reference ──▶ metrics; optionally --veo: second column and contradictions
line_check: ankles on pitch lines ──▶ depth error per source ──▶ if needed correction in veo_scene
no_veo_check: check run without access to Veo files
```

## Order of Implementation (for /speckit-tasks)

1. `refactor(identity):` `own_scene` writes `{det}.identity.json` (without behaviour change).
2. `feat(reference):` `reference.py` and `review_spots.py` with tests; measure the number of spots per scene
   (expectation 30–50).
3. `feat(reference):` `review_server.py` and the `/review` page (`web/app/pages/review.vue`, `web/app/lib/review/`) with tests; screenshot in the scratchpad.
4. **User step**: You decide the disputed spots of 705 and 722, time stopped, plus 5 repetitions per scene. Without
   this step there are no own measured values.
5. `feat(numbers):` `jersey_eval.py` against the reference, Veo as a second column; re-determine the measured values
   from 001/002.
6. `feat(scene):` `line_check.py`. After that it is decided whether the scene carries the offset. If so:
   `fix(scene):` correction in `veo_scene` and a new check.
7. `feat(scene):` `own_match.py`, `veo_scene` without Veo base match; `feat(camera):` start without Veo;
   `no_veo_check.py`; comparison run.
8. `docs:` ADR 0003, README, results.

Steps 6 and 7 do not depend on the user step and can be brought forward while the marking is going on.

## Complexity Tracking

| Deviation | Why needed | Simpler alternative rejected because |
|---|---|---|
| Own small HTTP server | Video with seeking (range requests) and immediate saving of answers | `python -m http.server` cannot save and cannot do range requests; downloading answers is error-prone |
| `veo_scene.py` over 500 lines is touched | Base-match access sits there | Splitting would be a refactoring feature of its own; the change is small and tested |
| PR to main not yet possible | no remote | as in 001/002 |
