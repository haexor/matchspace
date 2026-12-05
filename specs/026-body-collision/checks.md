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

Demo scene `veo-szene-nah-ki`, corrected on a local copy (the motion before kept as the previous motion), body models of the five presets
rebuilt in the worktree (2026-12-05), `tools/body_collision.py` with 24 processes.

| Target | Before | After | Met |
|---|---|---|---|
| SC-001 player-frames over 1 cm | 1748 of 5000 | 19 | no (0.4 %) |
| SC-002 frame change, 99 % / largest | – | 1.1 cm / 8.2 cm | no (1 cm / 3 cm) |
| SC-003 slip of standing feet | 0.256 m/s | 0.259 m/s | no (+1 %) |
| SC-004 bone lengths / limit interventions | – / 0 | 0.5 mm / 21 | lengths yes, limits no |
| SC-005 joint change, mean / largest | – | 1.0 cm / 30.4 cm | no (< 1 cm / 15 cm) |
| SC-010 time | – | 30 s | yes |

SC-006 fidelity (`tools/fidelity_report.py`, the copy against the original scene's report of 2026-12-03 on the same motion before the
correction, both with all players measured): position across 0.105 → 0.110 m (+4.9 %, 5 mm, below its noise floor of 2.4 cm), along
0.560 → 0.562 m (+0.5 %), position 0.590 → 0.594 m (+0.7 %), silhouette overlap 0.392 → 0.391 (−0.2 %), colour difference 19.0 → 18.6
(viewer changes since, not the poses). Within 2 % except the position across, whose change lies in its noise.

`check_motion` on the corrected copy: rule "Body part in body part" 20 player-frames (0.40 %, 9 players, deepest 4.7 cm, shin against
shin); any rule 48 player-frames (0.96 %) instead of 1760 (35.2 %); balance 27 instead of 16 player-frames.

Where the misses come from:
- largest joint change: thighs up to 12 cm deep in each other (legs crossed in the reading). With the pelvis fixed, the thighs turn
  apart about the hip and the ankle moves about twice as far as the knee: 22-30 cm at the ankle.
- largest frame changes (over 3 cm, 12 joint-frames): the first ten frames of the scene (an overlap from frame 0 on leaves no room to
  start gently) and the end of a stand where the standing foot, the overlap and the knee limit work against each other.
- what is left (19): one to three frames each, mostly shin against shin or foot as the swinging leg passes the standing one.

Tries (each on the whole scene; numbers after the tries above):
- trust-region solver of scipy: 108 s for one player; banded Levenberg-Marquardt instead.
- limits applied only after the solve: jumps up to 18 cm; as a term with an identity Jacobian: legs moved up to 58 cm; with a finite
  difference Jacobian: largest jump 4.4 cm, 5 left.
- standing feet as a soft tie: a standing foot slid up to 4 cm; as one shared shift per stand: slip as before, bone lengths 0.5 mm.
- solving on the projected pose (limits, lengths and planting inside the residuals): 54 left, limits 389 after; rejected.
- weights: overlap 30/100/300, smoothness (speed 3-20, jerk 30-200), closeness, stand, bone 10-100, limit 10-100. None improved all
  targets at once; the chosen ones are in `tools/collision_solver.py` WEIGHTS.

Clips for the owner (local, `data/work/body-collision/`, before | after, four camera angles, speed 0.25):
- `legs-own-1007.mp4`: legs crossed in the reading (left knee right of the right knee, thighs 12.6 cm through each other); after, the
  thighs side by side and the shins crossing one in front of the other (0.8 cm at most);
- `legs-own-1006.mp4`: legs crossed from the first frame of the scene on (the largest jumps of the correction);
- `hand-opponent-15.mp4`: hand 8.2 cm in the own thigh.
Hands at the head do not occur in the demo scene (no hand against head over 1 cm before the correction). Owner's verdict: pending.

## Viewer (US3)
