# Data Model: Body collision

Axes as in the pose chain (`tools/pose_limits.py`): metres, z up, joints of the 20-joint skeleton (`tools/synth_poses.NAMES`). The model
is stored in the template's rest space but expressed relative to that skeleton, so it can be placed on any player's joints (research R3).

## Body model (per preset)

| Field | Meaning | Rules |
|---|---|---|
| `version` | format version | 1 |
| `legLength` | the template's thigh plus shin (m) | the scale of a player is their thigh plus shin over this |
| `parts` | list of part volumes | every part named in the contact table, each once |
| `touch` | pairs of part names that may touch | only parts meeting at a joint (research R10); every other pair is checked |
| `fit` | per part: share of its skin within 1 cm of the volume, how far the volume stands out of the skin (95th percentile, m), and how much it shrank to clear the other parts at rest | SC-007: share ≥ 0.95, outward ≤ 0.01 |

## Part volume

| Field | Meaning | Rules |
|---|---|---|
| `name` | e.g. `thigh.l`, `trunk.waist`, `head` | unique |
| `kind` | `taperedCapsule`, `capsule`, `sphere` | shapes a physics engine also has (FR-015); every part is a chain of them, one radius per station |
| `from`, `to` | the two joints the limb lies between (limbs) | joint names of the 20-joint skeleton; for the hand the stations lie beyond the last joint (`share` > 1) |
| `share` | one share along `from` → `to` per station | rising |
| `offset` | per station (forward, side) in the limb's frame (m, template size) | limbs of leg and arm only |
| `radius` | one per station (m, template size) | > 0 |
| `frame` | trunk parts: `height` (share between pelvis and neck), `left` and `right` (shares of the half-width there, between hip and shoulder half-width), `forward` (m, template size) | only for trunk parts |
| `points` | head: its stations as (left, up, forward) from the neck joint in the head frame (m, template size) | only for the head |

## Placed part (per player and frame, computed, not stored)

Each neighbouring pair of stations defines a placed tapered segment: its axis endpoints are the two station positions and its endpoint
radii are the corresponding radius entries. A one-station part is a sphere, represented by a zero-length axis and its single radius.
They come from the part volume, the player's joints of that frame and the player's scale `k`. The viewer computes the same from the
figure's joints (`body-model.ts`), with the same formulas (shared fixture).

## Self-collision measure (per scene)

| Field | Meaning |
|---|---|
| `tolerance` | m; overlaps up to it are touching (0.01) |
| `players[]` | id, preset, frames measured, and per forbidden pair with an overlap: `frames` above the tolerance, `deepest` (m) |
| `total` | player-frames with any forbidden pair above the tolerance, and player-frames measured |
| `skipped` | players without a body model (preset built before this feature), with the reason |

## Correction report (per scene, after the correction)

| Field | Meaning | Limit |
|---|---|---|
| `before`, `after` | self-collision measures | `after.total` 0 (SC-001) |
| `jointChange` | mean and largest joint change (m) | mean < 0.01, largest ≤ 0.15 (SC-005) |
| `frameChange` | change of the correction from one frame to the next: 99th percentile and largest (m) | ≤ 0.01 and ≤ 0.03 (SC-002) |
| `footSlip` | mean speed of standing feet before and after (m/s) | after ≤ before (SC-003) |
| `boneLength` | largest change (m) | < 0.001 (SC-004) |
| `limitsHit` | joint-limit interventions before and after | after ≤ before (SC-004) |
| `left` | overlaps it could not remove: player, frames, pair, depth | reported, never hidden |
| `seconds` | time the correction took | < 60 on the demo scene (SC-010) |

## Window (internal to the correction)

A player's frames with an overlap above the tolerance, widened by one second on each side and merged where they meet; solved as one
problem. Its correction is zero at both ends.

## Stand (internal to the correction)

A run of frames in which a foot stands (`foot_planting.contacts`). Within a stand, the correction of ankle, heel and toe is one value.
