# Evaluation record: yolo26

## Candidate

- Source: Ultralytics YOLO26m and YOLO26x.
- Version and environment: the 2026-11-28 comparison in the README; model runs were isolated from the project environment.

## Question

Own component: person detection with YOLO11m. Measure: coverage, purity and identity switches on scenes 705 and 722. Threshold class P is
in `register.md`.

## Method

Reuse the measured 2026-11-28 comparison in the README; no detector run was repeated. YOLO26m at confidence 0.3 is compared with YOLO11m
at the same threshold. YOLO26x and the other reported sizes were also tried there.

## Results

| Scene | YOLO11m own (coverage / purity / switches) | YOLO26m |
|---|---|---|
| 705 | 94 / 93 / 7 | 95 / 94 / 1 |
| 722 | 91 / 90 / 7 | 92 / 88 / 5 |

On scene 722, purity is 2 points lower, beyond class P's 1-point allowance. The candidate therefore misses the registered threshold.

## Migration cost

No project dependency change. The Ultralytics weights carry AGPL-3.0; YOLO26 is slower only if its detector runtime is chosen over YOLO11m.

## Decision

KEEP OWN: despite fewer identity switches, scene 722 purity drops by 2 points, so the candidate misses class P. The earlier measurements
remain available in the README; no tested variant needs to be repeated.

## Licence

Ultralytics weights: AGPL-3.0. No licence restriction affected the evaluation.
