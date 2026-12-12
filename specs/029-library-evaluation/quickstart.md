# Quickstart: Library evaluation

Validation guide. Details of the formats are in [data-model.md](data-model.md); thresholds and order in [research.md](research.md).

## Prerequisites

- Worktree `.worktrees/029-library-evaluation` on branch `029-library-evaluation`; the project environment (`.venv`) for the tools.
- Scene data and the Metrica sample under `data/` (git-ignored, linked into worktrees).
- Group B and C steps additionally need the freed graphics card or an approved budget; skip them until then.

## 1. Completeness check

```sh
.venv/bin/python tools/eval_register_check.py specs/029-library-evaluation --final
.venv/bin/python -m unittest tests.test_eval_register_check
```

Expected: the check lists, per candidate, any missing threshold, record, decision or licence entry. With `--final`, pending work also
causes a non-zero exit; omit `--final` when checking structural errors while evaluations remain open. It also fails on any candidate
marked as excluded for its licence.

## 2. One cheap evaluation end to end (data converter)

1. Create the candidate environment under `data/work/eval/kloppy/` and install the candidate there, not in `.venv`.
2. Convert the Metrica sample with `tools/convert_metrica.py` and with the candidate into the same comparison form.
3. Compare positions, frame rate, coordinate frame and missing data; write the numbers into `records/kloppy.md`.
4. Apply the threshold from the register and write the decision.
5. Re-run step 1 of this guide: the candidate's row now counts as decided.

## 3. Tracker comparison on the stored detections

For `--tracker NAME`, first create `data/work/eval/roboflow-trackers/venv` and install the pinned tracker dependencies listed in
[`records/roboflow-trackers.md`](records/roboflow-trackers.md). The adapter uses that environment and does not install packages into
the project `.venv`.

```sh
.venv/bin/python tools/detector_bench.py measure DETECTIONS.json CAMERA.json VEO_DIR VEO_ALIGN.json START_S --tracker own
.venv/bin/python tools/detector_bench.py measure DETECTIONS.json CAMERA.json VEO_DIR VEO_ALIGN.json START_S --tracker NAME
```

Expected: the same table of coverage, purity and identity switches per confidence threshold for both runs, on scenes 705 and 722.
Candidate trackers run in their own environment and are reached through the named adapter; the own run matches the 2026-11-28 numbers.

## 4. Dependency files unchanged

```sh
git diff main -- web/package.json web/pnpm-lock.yaml requirements-test.txt flake.nix flake.lock
```

Expected: empty (SC-004).
