# Implementation Plan: Shirt Numbers from the Video

**Branch**: `001-rueckennummern` | **Date**: 2026-11-22 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-shirt-numbers/spec.md`

## Summary

Every player track of the own team gets its shirt number from the video frames, without Veo. The flow has
four steps:

1. **Crops**: From the existing joint keypoints, back crops are cut from players who show their back to the
   camera.
2. **Reading**: A small, locally trained network reads the crops. It knows 100 classes: the numbers 1–99 and
   "none". It is trained only on synthetic shirt numbers.
3. **Voting per track**: A number is assigned only with a clear majority, otherwise it stays unknown.
4. **Assignment per team**: No number twice at the same time. Track pieces with the same number are merged
   into one player.

The viewer shows the numbers on shirt, sign and selection; unknown players are marked. A separate measuring
tool compares with Veo's numbers and changes nothing in the result. Justifications are in
[research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12 (`.venv`), JavaScript (ES modules, Three.js r170) in the viewer

**Primary Dependencies**: existing and sufficient: Torch 2.15 with CUDA, OpenCV, NumPy, SciPy and Pillow.
No new dependency.

**Storage**: Files.
- Intermediate results under `data/work/`: `{det}.numbers.npz`.
- Model under `models/jersey-digits.pt`.
- Viewer data under `web/data/…/meta.json`.

All three locations are gitignored.

**Testing**: `unittest` from the standard library, tests under `tests/test_*.py`. End to end per
[quickstart.md](quickstart.md).

**Target Platform**: Linux machine with an NVIDIA GPU (RTX A2000, 8 GB); also runs on the CPU, then slower.

**Project Type**: Command-line tools (`tools/`) plus a static web viewer (`web/`)

**Performance Goals**: Reading and assignment cost at most 5 minutes more per 25-second scene (SC-005).
Around 1–2 minutes is expected, because the video is decoded once and the network computes only a few
thousand small crops.

**Constraints**:
- No network access.
- No images in checked-in files or in `web/data`.
- Veo only in the measuring tool.
- Player height around 55 px, back height 24–60 px.

**Scale/Scope**: two reference scenes of 25 s each, around 40 tracks and 20–25 real players per scene

Open points (NEEDS CLARIFICATION): none; all decisions are in [research.md](research.md).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Checked against `.spaex/constitution.md`. The Spec Kit constitution `.specify/memory/constitution.md` is an
unfilled template and does not apply.

| Rule (modality) | Status | Evidence |
|---|---|---|
| Worktree on a topic branch (MUST) | ✅ | `../matchspace.worktrees/001-rueckennummern`, branch `001-rueckennummern`; main checkout read-only |
| Conventional Commits (MUST) | ✅ | `docs(specs): …`, planned `refactor:`, `feat:`, `test:`, `chore:` |
| No agent self-reference (MUST) | ✅ | no trailers, no hints in code or docs |
| Tests in their own files, tests with behaviour change (MUST) | ✅ | `tests/test_jersey_*.py`, `tests/test_own_scene.py`; `unittest` |
| Split files over 500 lines, or justify and plan (MUST) | ⚠️ justified | new modules each < 500 lines (largest: `jersey_reader.py` with 435); `veo_scene.py` from 999 to 900; existing files see Complexity Tracking |
| Refactoring separate from behaviour change (SHOULD) | ✅ | moving code out of `veo_scene.py` as its own `refactor:` commit before the feature |
| ADR for fundamental decisions (MUST) | ✅ planned | `docs/adr/0001-shirt-numbers-without-third-party-data.md`: own recogniser, trained only synthetically, Veo only as reference, everything local |
| No absolute local paths (MUST NOT) | ✅ | fonts via `fc-match` at runtime, model relative to the repo; docs with relative paths |
| No secrets (MUST NOT) | ✅ | no credentials needed |
| PR to main (MUST) | ⚠️ open | no remote yet; branch stays until the PR, no direct merge to main |
| Phase discipline (MUST) | ✅ | builds on the own tracking that already runs for the scenes; follow-up features (appearance, splitting) only named |
| Self-modifying instructions only via review (MUST) | ✅ | no change to skills, constitution or permissions |
| Spec Kit flow (MUST) | ✅ | specify → approval → plan → approval → tasks → implement |
| graphify-first (MUST) | ⚠️ tool missing | no `graphify-out/` in the worktree snapshot → warning, candidates checked by hand (see below) |
| Ponytail: no new dependency, use what exists (guideline) | ✅ | Torch, OpenCV, PIL exist; reuse see below |
| Python: types, `dataclass`, validation at the boundary (guideline) | ✅ | `Reading`, `TrackNumber`, `Player` as `dataclass`; squad is validated on loading |
| Privacy (project requirement) | ✅ | no external services; crops only in memory or under `data/work/`; viewer gets only numbers |

**Candidates checked for reuse** (graphify substitute, by hand):

| Candidate | Decision |
|---|---|
| `track_players.compare_veo` | reused for the matching in the measuring tool; the matching is extracted as a function for this, so that it returns instead of only printing |
| `track_players.stitch` | joins pieces by ground position; merging by number is a different criterion and comes as its own function `merge_by_number` in `jersey_identity.py`. `stitch` stays unchanged |
| `track_players.track_hues`, frame access in `veo_looks.py` | pattern for the single pass through the video |
| `veo_scene` VOTE_WINDOW/MIN_VOTES | votes over Veo matchings, not over readings; does not fit |
| `avatar.js` `numberTexture`, `main.js` `numberSprite` | used unchanged; the back already shows the number over the video texture |

Result: **gate passed**. The three ⚠️ are justified and have a plan; no violation without justification.

## Project Structure

### Documentation (this feature)

```text
specs/001-shirt-numbers/
├── spec.md
├── plan.md              # this plan
├── research.md          # Phase 0
├── data-model.md        # Phase 1
├── quickstart.md        # Phase 1
├── contracts/           # Phase 1: cli, numbers-cache, squad-list, viewer-entities, eval-report
├── checklists/requirements.md
└── tasks.md             # Phase 2 (/speckit-tasks)
```

### Source Code (repository root)

```text
tools/
├── own_scene.py         # NEW (refactor): own_identities, own_ball, attach_ball from veo_scene.py; calls the numbers
├── jersey_synth.py      # NEW: synthetic back crops for training (fonts via fc-match)
├── jersey_reader.py     # NEW: network, training (CLI train), crops from joint keypoints, reading (CLI read)
├── jersey_identity.py   # NEW: voting per track, squad filter, assignment without duplicates, merge_by_number (pure logic)
├── jersey_eval.py       # NEW: measurement against reference (check only, imports veo_tracks)
├── track_players.py     # CHANGE: matching from compare_veo as a reusable function
└── veo_scene.py         # CHANGE: uses own_scene, --kader, entities with number/label

web/
└── main.js              # CHANGE: selection "Wir ? (S4)" (German UI text: own team, unknown number), sign "?" for unknown (a few lines)

tests/
├── test_jersey_identity.py
├── test_jersey_reader.py   # back detection, quadrilateral, minimum size
├── test_jersey_synth.py
├── test_jersey_eval.py
└── test_own_scene.py       # entities: number/label, IDs without overlap

docs/adr/
└── 0001-shirt-numbers-without-third-party-data.md

.gitignore               # CHANGE: __pycache__/
README.md                # CHANGE: training, reading, measuring, limits
```

**Structure Decision**: The flat structure of `tools/` and `web/` stays.
- The numbers get their own modules, separated by responsibility:
  - training data in `jersey_synth.py`;
  - network and reading in `jersey_reader.py`;
  - assignment in `jersey_identity.py`, pure logic and easy to test;
  - measurement in `jersey_eval.py`, so that Veo is not in the production path.
- New is the folder `tests/`, the first in the project.

## Flow (overview)

```text
track_players.track ──▶ own_scene.own_identities ──▶ jersey_reader.read (video once, joint keypoints)
                                                        │  {det}.numbers.npz
                                                        ▼
                                  jersey_identity: voting ▶ squad ▶ assignment without duplicates ▶ merge_by_number
                                                        │  {(team, number|1000+k): track pieces}
                                                        ▼
                                  veo_scene: positions, pose, meta.json (number | label) ──▶ veo_looks ──▶ viewer
jersey_eval (separate): meta.json + Veo ──▶ report under data/work/
```

## Implementation order (for /speckit-tasks)

1. `chore:` add `__pycache__/` to `.gitignore`; create `tests/`.
2. `refactor:` move the parts without Veo out of `veo_scene.py` into `tools/own_scene.py`, without behaviour
   change. Check: scene 705 without Veo yields the same `meta.json`.
3. `feat:` US1:
   - `jersey_synth.py` and `jersey_reader.py` (train, read);
   - `jersey_identity.py` (voting, squad);
   - integration into `own_scene`;
   - tests.
4. `feat:` US2: assignment without duplicates and `merge_by_number`, tests.
5. `feat:` US3: viewer marking, entities per contract.
6. `feat:` US4: `jersey_eval.py`, extract the matching from `track_players`, tests.
7. `docs:` ADR 0001, README.
8. Measure on both scenes and tune the thresholds on 705. Then check on 722, if necessary take the fallbacks
   from research.md R9. The results go into the PR text.

## Complexity Tracking

| Deviation | Why needed | Simpler alternative rejected because |
|---|---|---|
| `tools/veo_scene.py` stays over 500 lines (999, around 900 after the move) — *done in [Feature 004](../004-split-large-files/spec.md)* | `main()` is a 600-line chain of stages. Splitting it up completely is a large refactor unrelated to the numbers and would overload the feature review. | Splitting everything now: mixes refactoring and feature. **Plan**: follow-up feature "Split scene evaluation into stages" breaks `main()` into `identities`, `positions`, `ground_poses`, `fit_poses` and `write_scene`, each a module under 400 lines; start after the merge of this feature. |
| `web/main.js` (855), `web/avatar.js` (614) stay over 500 lines — *done in [Feature 004](../004-split-large-files/spec.md)* | Only a few lines change here (selection, sign). | Splitting now: unrelated to the feature. **Plan**: in the same follow-up feature, separate `main.js` into loading, scene/actors and controls; `avatar.js` into model preparation and material/shader. |
| `tools/pose_limits.py` (617) stays over 500 lines — *done in [Feature 004](../004-split-large-files/spec.md)* | is not touched | **Plan**: step planner (`step_plan`, `plant_feet`, `body_pace`) into its own module, in the same follow-up feature. |
| PR to main not yet possible | no remote set up | Merging directly to main violates the constitution; the branch waits for the remote. |
