# Checks: Body collision

Numbers only. Renders and clips of players stay under `data/work/`.

## Graphify (research R1)

The fork-point graph (9293 nodes) was queried on 2026-12-05 for collision, contact, clearance, overlap and fit. No artifact models the whole
body with fitted volumes or checks leg against leg. Reused and replaced artifacts: research R1.

## Fit of the body model (US1, SC-007)

Five presets rebuilt in the worktree (2026-12-05), limbs as chains of tapered capsules with station offsets in the limb's frame (calf behind
the shin bone), radius the 70th percentile of the vertices' distance at each station (head 60th), trunk as three capsules across the body.
Per part the worst preset: share of its skin within 1 cm of the volume's surface, and how far the volume stands out of the skin (95th
percentile). No part had to shrink at rest (T-pose).

| Part | Within 1 cm (lowest) | Outward p95 (largest) |
|---|---|---|
| forearm | 0.95 | 0.4 cm |
| shin | 0.81 | 0.8 cm |
| trunk, waist | 0.82 | 1.0 cm |
| upper arm | 0.75 | 1.2 cm |
| thigh | 0.68 | 1.9 cm |
| foot | 0.64 | 1.8 cm |
| head | 0.61 | 2.4 cm |
| trunk, pelvis | 0.64 | 2.5 cm |
| hand | 0.43 | 2.6 cm |
| trunk, chest | 0.55 | 3.6 cm |

SC-007 (95 % within 1 cm, at most 1 cm out) is met by the forearm only. Steps measured on youth-14-male:

| Step | Thigh | Shin | Head |
|---|---|---|---|
| one tapered capsule per limb, head sphere, 85th percentile | 0.58 / 3.1 cm | 0.43 / 3.4 cm | 0.42 / 3.5 cm |
| chains of 3–4 stations, head capsule | 0.58 / 3.3 cm | 0.42 / 3.9 cm | 0.65 / 2.7 cm |
| station offsets in the limb's frame | 0.70 / 2.6 cm | 0.92 / 0.8 cm | 0.65 / 2.7 cm |
| 70th percentile (head 60th) | 0.72 / 1.5 cm | 0.93 / 0.5 cm | 0.61 / 2.3 cm |

Leaving 5 % instead of 2 % of the trunk's points outside made the chest worse (0.43 within 1 cm); kept at 2 %.

## Baseline (US1)

Before this feature (2026-12-04, `tools/body_volumes.py` capsules with hand-set radii, every pair of parts of the same player that do not
meet at a joint, demo scene `veo-szene-nah-ki`, 20 players, 250 frames): 555 of 4997 player-frames overlap by more than 1 cm; thigh against
thigh 380 (230 above 3 cm), shin against shin 268 (155), foot against foot 94 (34), forearm against trunk 8, forearm against forearm 2.

Measured on 2026-12-05 with the body models of this feature (templates rebuilt in the worktree):

| Where | Player-frames over 1 cm |
|---|---|
| `tools/body_collision.py --measure` (every frame) | 1749 of 5000 (35.0 %) |
| viewer figure check (every 5th frame) | 345 of 1000 (34.5 %) |

The tool measures every present frame; the viewer samples every fifth frame. Their totals (1,749 of 5,000 and 345 of 1,000) use different
denominators. Pair depths agree player by player at the same sampled frames. Most frequent pairs over the scene (tool):
- thigh against thigh: every player, up to 12.6 cm deep;
- hand against the own thigh: most players, up to 8 cm (hands hanging at the hips);
- shin against shin, foot against foot, hand against hand, forearm and hand against the waist: fewer.

Seen in the viewer at the deepest frames: hands lying on the thigh with the fingers in it, and the hip side merging with a hand. These
depths of 5–8 cm exceed the reported outward p95 values for the hand and thigh (2.6 and 1.9 cm). The local fit error at these contact
points was not measured, so this percentile comparison does not rule out false contact.

The model counts more than the hand-set capsules before (11 %): it follows the actual figure, and it checks the hands.

Garment check in the same viewer run (unchanged by this feature): body through garments 4 of 20 figures (boots and socks), shorts through
the shirt 3 of 20 figures.

## Correction (US2)

## Viewer (US3)
