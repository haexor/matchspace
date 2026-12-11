# Implementation Plan: Library evaluation

**Branch**: `029-library-evaluation` | **Date**: 2026-12-11 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/029-library-evaluation/spec.md`

## Summary

Measure every candidate of the December 2026 research against the own component it competes with, decide per candidate
(adopt / complement / keep own) from numbers, and adopt nothing. The deliverable is a register, one evaluation record per candidate, a
summary table and a licence ledger, all Markdown under `specs/029-library-evaluation/`, plus one small completeness check. Almost no
product code is written: the existing measuring tools are the yardstick, each candidate runs in its own environment outside the
project, and the only code change is one extension of `detector_bench.py` so that alternative trackers are scored by the same table.
Work is ordered by what can run now: register first, then the group that needs no graphics card, then (after the owner frees the card)
the group that does, then the rented-card group only with an approved budget, then summary and ledger.

## Technical Context

**Language/Version**: Python 3 for tools and checks (project `.venv`, Nix dev shell); TypeScript only for the engine-upgrade measurement.

**Primary Dependencies**: none added to the project. Candidates (kloppy, databallpy, roboflow/trackers, GTA-Link, TVCalib and others)
live in per-candidate environments under `data/work/eval/<candidate>/` (git-ignored, like `data/work/`).

**Storage**: Markdown in `specs/029-library-evaluation/` (register, `records/`, summary); raw candidate outputs and logs under
`data/work/eval/`. No database.

**Testing**: `unittest`-style tests in `tests/` as for the other tools (`tests/test_eval_register_check.py`, one added case in
`tests/test_detector_fusion.py` or a new `tests/test_detector_bench_tracker.py` for the tracker hook). Viewer: `pnpm -C web test`,
`typecheck`, `lint` run inside the throwaway engine worktree only.

**Target Platform**: the owner's Linux laptop (Intel UHD 770 + NVIDIA RTX A2000 8 GB). The card is occupied until the owner frees it.

**Project Type**: evaluation (documents + measuring scripts) inside the existing tools/web project.

**Performance Goals**: none for the product. Evaluation goal: every candidate decided from numbers on the same scenes; noise floor
taken from the earlier comparison (one to two points on two scenes).

**Constraints**: nothing from Veo or provider data as truth (second opinion only); candidates never in the project environment; no
spend before an approved limit; card-dependent work does not start before the owner says the card is free; no commits to `main`
(pull request from `029-library-evaluation`).

**Scale/Scope**: about 45 candidates in six areas (register fixes the exact list), grouped A (no card), B (card), C (rented card or
paid service).

## Constitution Check

*GATE: passed before Phase 0; re-checked after Phase 1.*

| Principle | Status |
|---|---|
| All changes in a repository-local worktree on a topic branch (`.worktrees/029-library-evaluation`) | pass |
| Speckit workflow (specify → plan → tasks → implement) | pass, followed |
| Reuse before writing (graphify first, Ponytail ladder) | pass; see `## Reuse` below, one extension and one new check only |
| No new dependency | pass; candidates stay outside the project environment (SC-004) |
| Conventional commits, no agent self-reference in artifacts | applies to every commit |
| No committed local absolute paths | register and records use repository-relative paths and pinned versions only |
| No secrets in git | hosted-service keys come from the environment or the git-ignored `.env`, never from files in the repository |
| Tests in separate files | pass |
| Files at most 500 lines | records are one file per candidate; no file nears the limit |
| `DESIGN.md` / UI rule | not applicable, no user-facing UI (design hook: nothing to check) |

No violations; Complexity Tracking is empty.

## UI Building Blocks

design: this feature has no user-facing UI, nothing to check.

## Reuse

**Reused as it is**: scene detections and calibrations of scenes 705 and 722 and the scoring `track_players.compare_veo`
(`tools/detector_bench.py:110-112`); Metrica sample CSVs, `tools/convert_metrica.py:48` `main` and `tools/track_file.py:36`
`read_tracks`; `tools/game_analysis.py`, `tools/player_rating.py`; `tools/viewer_shot.py` with `tools/look_compare.py:72`
`side_by_side`; the viewer's own tests; the measuring tools `photo_ai_bench.py`, `fidelity_*.py`, `gait_measure.py`,
`contact_measure.py`, `ball_eval.py`, `jersey_eval.py`, `looks_eval.py`, `line_check.py`, `motion_report.py`.

**Extended**: `tools/detector_bench.py:103` `cmd_measure` gains a `--tracker NAME` option (default: the own tracker) so alternative
trackers are scored by the same coverage, purity and identity-switch numbers. Only this command is touched.

**New**: the register, records, summary (Markdown only); `tools/eval_register_check.py` with its test, which fails when a candidate has
no threshold fixed before measuring, no record, no decision, no licence entry, or is marked excluded for its licence. Candidates looked
at: `tools/no_veo_check.py`, `tools/provenance.py`; neither fits. No per-candidate adapter files enter the project.

## Project Structure

### Documentation (this feature)

```text
specs/029-library-evaluation/
├── spec.md
├── plan.md                 # this file
├── research.md             # decisions: environments, noise floor, thresholds, order
├── data-model.md           # register entry, record and summary formats
├── quickstart.md           # how to run the check and one cheap evaluation end to end
├── register.md             # all candidates, written before measuring (tasks)
├── records/<candidate>.md  # one evaluation record per candidate (tasks)
├── summary.md              # decision table, licence ledger, dependency count (tasks)
├── research-report-de.md   # source material: the web research
├── checklists/requirements.md
└── tasks.md                # /speckit-tasks
```

### Source Code (repository root)

```text
tools/
├── detector_bench.py            # extended: --tracker for cmd_measure
└── eval_register_check.py       # new: completeness check of register, records, summary
tests/
├── test_eval_register_check.py  # new
└── test_detector_bench_tracker.py   # new: tracker lookup by name
data/work/eval/<candidate>/      # git-ignored: candidate environment, outputs, logs
```

**Structure Decision**: documents next to the spec, two small tool changes in the flat `tools/` folder, candidate environments
outside version control. A candidate's pin and measured outputs are copied into its record; the environment itself is not committed.
Anything that changes `web/package.json` (engine upgrade, post-processing libraries, asset tools) is evaluated in a throwaway worktree
`.worktrees/029-eval-web` that is deleted afterwards, so this branch's dependency files stay untouched.

## Complexity Tracking

Empty: no constitution violations.
