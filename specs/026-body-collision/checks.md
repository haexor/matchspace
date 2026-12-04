# Checks: Body collision

Numbers only. Renders and clips of players stay under `data/work/`.

## Graphify (research R1)

The fork-point graph (9293 nodes) was queried on 2026-12-05 for collision, contact, clearance, overlap and fit. No artifact models the whole
body with fitted volumes or checks leg against leg. Reused and replaced artifacts: research R1.

## Fit of the body model (US1, SC-007)

## Baseline (US1)

Before this feature (2026-12-04, `tools/body_volumes.py` capsules with hand-set radii, every pair of parts of the same player that do not
meet at a joint, demo scene `veo-szene-nah-ki`, 20 players, 250 frames): 555 of 4997 player-frames overlap by more than 1 cm; thigh against
thigh 380 (230 above 3 cm), shin against shin 268 (155), foot against foot 94 (34), forearm against trunk 8, forearm against forearm 2.

## Correction (US2)

## Viewer (US3)
