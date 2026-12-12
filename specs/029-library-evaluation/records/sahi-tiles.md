# Evaluation record: sahi-tiles

## Candidate

- Source: SAHI sliced inference with YOLO11m.
- Version and environment: the 2026-11-28 comparison in the README; the candidate ran in its own environment.

## Question

Own component: person detection with YOLO11m. Measure: coverage, purity, identity switches and run time on scenes 705 and 722.
Threshold class P is in `register.md`.

## Method

Reuse the measured 2026-11-28 comparison in the README; no detector run was repeated.

## Results

| Scene | YOLO11m own (coverage / purity / switches) | SAHI + YOLO11m |
|---|---|---|
| 705 | 94 / 93 / 7 | 93 / 94 / 1 |
| 722 | 91 / 90 / 7 | 90 / 91 / 2 |

Identity switches fall by more than 30% on both scenes, and the other measures are no worse by more than 1 point, so the numeric class P
gate is met. SAHI is seven times slower.

## Migration cost

No project dependency change; SAHI and YOLO run in an isolated environment. The sevenfold runtime increase is not worth keeping this route
in the normal detector workflow.

## Decision

KEEP OWN: the measured switch reduction meets class P, but the sevenfold runtime increase makes the migration trade-off poor for the normal
workflow. Reuse the README measurements; no tested variant needs to be repeated.

## Licence

SAHI: MIT. YOLO weights: AGPL-3.0. No licence restriction affected the evaluation.
