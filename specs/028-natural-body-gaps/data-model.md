# Data model: Natural body, the remaining gaps

Feature 028 adds no new file format. Everything below is either one more value in a report the build or the viewer already writes, or
an in-memory decision in the viewer. The entities of feature 027 (`specs/027-natural-body/data-model.md`) stay as they are.

## Joint range table (unchanged file, one new reading)

`web/app/lib/scene/joint-ranges.json` keeps its values. Two of its readings change (research R1, R2):

- `ankle.footTurnIn` / `ankle.footTurnOut`: the foot's turn is defined at every knee bend.
  - Below 10° of knee bend it is measured against the hips' forward plane.
  - From 10° to 30° the knee's own bending plane takes over smoothly.
  - The allowed value is the table's `by: knee.flexion` curve at that bend.
- `knee.extension`: a shank in front of the thigh in the hips' forward plane. It is no longer decided by the twist about the thigh
  alone.

Both readings change in Python (`tools/joint_angles.py`) and TypeScript (`web/app/lib/scene/joint-angles.ts`). The shared fixture
`tests/fixtures/joint-angles.json` gets cases for a straight leg with the foot turned in and out, and for a knee bent 19°, 20° and 21°.
Both languages must read them within 0.1°.

## Seen crouch (build, in memory)

Per player and frame, whether the video shows a lowered body (research R4).

| Field | Type | Rule |
|---|---|---|
| `image_height` | float, px | detection-box height, or the vertical span of the read keypoints; if neither is available, the body-model height projected at the pelvis where it read the player; NaN only when all three sources are missing |
| `standing_height` | float, px | `height_px` of the camera mapping at that position |
| `seen_crouch` | bool | `image_height ≤ 0.9 · standing_height` for at least 0.3 s (8 frames at 25 fps) |

It decides the stance knee's weight in `gait_shape`:
- 1 outside a seen crouch;
- the old weight (1 − detail) inside one.

## Gait shaping weights (build, in memory)

`gait_shape.shape` today uses one weight per frame for all parts. It gets one per part:

| Part | Weight |
|---|---|
| stance knee | 1 outside a seen crouch, else the old weight (R4) |
| swing knee, leg plane, lean, head | the old weight 1 − detail (027 US3), unchanged |
| arm phase | 1 − the body model's trust in that arm, where the arms are free (R6) |
| facing | the old weight up to the 20° limit; 1 beyond 120° when the legs swing forward against the travel (R7) |

## Rule "Facing back" (motion check and motion report)

A new rule in `tools/visible_faults.py` `RULES`, after "Leg sideways". Per player-frame:

| Field | Type | Rule |
|---|---|---|
| `facing_off` | float, degrees | angle between the hips' level forward direction and the travel over the last 0.4 s |
| `pace` | float, m/s | ground speed over the same 0.4 s |
| broken | bool | `pace ≥ 2.0` (jogging or faster) and `facing_off > 120` |

- The scene share counts the broken frames over the moving player-frames at jogging pace or faster.
- The motion report shows the share before and after (`--previous`), as for the other visible faults.

## Push-off target (build, in memory)

Per foot in the `pushOff` phase (`foot_pose.phases`):

| Field | Rule |
|---|---|
| `heel_pitch` | rises smoothly from the stance's flat foot to the middle of `gait_nature.RANGES["pushOff"][band]`, about the toe |
| `stance_knee` | eases towards the band's lower `stanceKnee` bound |
| capped | `true` where the other foot already stands and its reach limits the rise |

## Hand contact (viewer, in memory)

Per figure, frame and hand (`web/app/lib/scene/hand-contact.ts`, research R8):

| Field | Type | Rule |
|---|---|---|
| `kind` | `'none' \| 'knee' \| 'thigh' \| 'hip' \| 'ball'` | see below |
| `normal` | vector | the surface normal the palm turns onto (rest), or towards the ball's centre (hold) |
| `blend` | 0..1 | rises and falls over 3 frames at either end of a contact |

- **Rest**: the wrist is within 6 cm of the limb capsule (026 body model of the figure's preset) for at least 5 frames, moving less than
  0.3 m/s against it.
- **Ball hold**: from the first frame where the ball's centre is within 0.2 m of the midpoint of the wrists and both palms can face it
  within the forearm-turn range, through the last such frame. There is no minimum wrist height, entry delay or exit hysteresis; a pickup
  below 0.9 m is valid. The three-frame pose blend begins at pickup and eases out at release.

**Lifecycle**: rest uses its five-frame entry and three-frame exit hysteresis. Ball hold starts and ends on the qualifying frames above,
independently of rest-contact hysteresis.

## Figure check report (viewer)

`window.__figureCheck` gets `handContact` beside `armInTrunk` and `jointRange`:
- per figure, the frames resting (by surface) and holding the ball;
- the share of figure frames with any contact.
