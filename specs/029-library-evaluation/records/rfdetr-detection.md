# Evaluation record: rfdetr-detection

## Candidate

- Source: RF-DETR tiled and whole-lens detection, sizes reported in the 2026-11-28 README comparison.
- Version and environment: the prior comparison; RF-DETR ran in an isolated environment.

## Question

Own component: person detection with YOLO11m. Measure: coverage, purity, identity switches and tracks per player on scenes 705 and 722.
Threshold class P is in `register.md`.

## Method

Reuse the measured 2026-11-28 comparison in the README; no detector run was repeated. RF-DETR tiled is compared at confidence 0.3.

## Results

| Scene | YOLO11m own (coverage / purity / switches) | RF-DETR tiled |
|---|---|---|
| 705 | 94 / 93 / 7 | 95 / 94 / 3 |
| 722 | 91 / 90 / 7 | 92 / 89 / 3 |

The switch reduction meets the numeric class P gate and neither coverage nor purity is more than 1 point worse. The earlier comparison
also reports more tracks per player, which increases fragmentation.

## Migration cost

No project dependency change; RF-DETR remains in an isolated environment. Its fragmented tracks weaken the practical value of the switch
count improvement.

## Decision

KEEP OWN: the measured identity-switch reduction meets class P, but the candidate produces more tracks per player, so the net tracking
result does not justify the added model environment. Whole-lens RF-DETR and the other tested sizes were not better. No tested variant needs
to be repeated.

## Licence

RF-DETR code and weights: Apache-2.0. No licence restriction affected the evaluation.
