# Feature Specification — Five-second replay prototype

**Feature Branch** `033-replay-prototype`

**Created** 2026-12-20

**Status** Draft

**Input** Compare improved football movement and a high quality film render of the same play from three angles.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Judge one real play (Priority P1)

A coach watches a player receive the ball, change direction, run and release it. The original recording stays available to check the timing.

**Why this priority** The original play gives the comparison a common reference.

**Independent Test** Compare the source and replay at the beginning, contacts and end.

**Acceptance Scenarios**

1. Given the selected home scene, when a five-second range is selected, all views cover the same range and player.
2. Given an uncertain contact, when watching the comparison, the reviewer can distinguish a proposed event from a confirmed one.

### User Story 2 - See the movement change (Priority P1)

A reviewer compares the same stride before and after motion correction.

**Why this priority** Foot drift and lost flight phases are visible even in a distant shot.

**Independent Test** Compare contact motion, foot heights and pose limits on identical frames.

**Acceptance Scenarios**

1. During supported steps, the contact point moves less over the pitch.
2. When running between supports, both feet can leave the pitch together. A standing player stays grounded.
3. Ball motion, timing and player paths remain traceable to the recording.

### User Story 3 - Judge the picture (Priority P1)

A reviewer watches the replay at recording angle, side-on and from a low following camera, and examines a detailed still.

**Why this priority** The comparison separates surface and lighting quality from motion quality.

**Independent Test** Open the films and still and inspect the boots, shadows, kit, ball and surroundings.

**Acceptance Scenarios**

1. All views show complete figures with the same motion and kit, with no loading figures or interface.
2. The reviewer can reproduce the comparison without replacing the input scene.

### Edge Cases

Missing source assets or an incomplete time range prevent a misleading export. Ambiguous steps and actions keep their measured pose. Unseen parts of the surroundings are described as approximations.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Use one locally reconstructed home play and retain its original video as reference.
- **FR-002** Provide switchable motion correction, preserve the original scene and include a matched before and after comparison.
- **FR-003** Produce three synchronized offline views and a detailed still with directional shading, contact shadows and textured pitch and kit.
- **FR-004** Keep footage and derived player data local. Document reproduction, limits and measurements using anonymous track identifiers.
- **FR-005** Report render time and input versions. Fail visibly on missing required data.

### Key Entities

A play includes a source, player, time interval and contact candidates. A comparison connects original and corrected motion to camera views and measurements.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** Each finished view covers 125 consecutive frames at 25 frames per second. The comparison uses the same source times.
- **SC-002** On the selected player, report support drift before and after on the same intervals. Reduce drift, demonstrate a running flight phase and check for added joint violations or ground penetration.
- **SC-003** Inspect the three angles at the start, ball actions and end. Supply a full HD or larger still. Record remaining visual differences for the owner to judge.
- **SC-004** The original scene stays unchanged and remains playable.

## Assumptions

The local second close play has a reception, turn, run and possible pass. The recording decides which contacts can be confirmed. This is a feasibility study on one play. General training, a new viewer interface and publication of footage are outside its scope.
