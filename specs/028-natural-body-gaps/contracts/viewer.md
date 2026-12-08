# Contract: viewer hand contact and figure check

The 027 viewer contract (`specs/027-natural-body/contracts/viewer.md`) stays valid. Feature 028 adds the following (User Story 5).

## Hand pose

- `hand-pose.ts` keeps `neutralPalm`, `forearmTurn`, `wristAngles` and `handRoll`. It gains two poses:
  - **rest**: the palm onto a given surface normal, fingers along the limb;
  - **hold**: the palm towards the ball's centre, fingers curled to its radius.
- Both stay within the table's forearm-turn and wrist ranges (`scope: viewer`). The pose driver blends from the relaxed palm by the
  contact's `blend`.
- Fingers are set per frame only while a hand holds the ball. Otherwise the fixed curl of `curlFingers` stays.
- The hand contact is a switchable part of the figure (Principle X): `hands=0` in the query turns it off (as `kit=0`), and the hands stay relaxed as
  today.

## `hand-contact.ts` (new)

```ts
handContact(side, joints, index, preset, ball, previous): HandContact   // kind, normal, blend (data-model.md)
```

- **Inputs**: the frame's figure joints (as the pose driver has them), the figure's 026 body model preset, the ball position (or
  null), and the last frame's contact for the hysteresis.
- **Cost**: no allocation per frame, a few capsule distances per hand.

## Figure check (`window.__figureCheck`, `viewer_shot.py --penetration`)

- `handContact`: per figure, the frames resting on the knee, thigh or hip and holding the ball, and the share of figure frames with
  any contact.
- `viewer_shot.py --penetration` prints one more line per scene: `hand contact: rest N (knee a, thigh b, hip c), ball M`.
- The verdict against SC-007 uses `armInTrunk` as before. The contact counts are reported only.
