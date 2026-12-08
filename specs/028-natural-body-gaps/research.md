# Research: Natural body, the remaining gaps

Feature 028 builds on the merged feature 027. Its research (`specs/027-natural-body/research.md`, R1–R11) still holds: the range table
with its sources, the joint angles of the 20 joints, the speed bands, the gait norms and the foot from the step phase. This document
adds only what 028 needs.

## R1 Where the remaining joint excesses come from

**Measured** (2026-12-08, merged scenes, the joint angles and table of 027, excess beyond the table's 3° tolerance):

| Scene | Player-frames | Foot turned in | of these, knee bent 20–30° | Knee overstretched | Other |
|---|---|---|---|---|---|
| nah2-ki | 6279 | 54 (up to 35°) | 52–70 % | 6 (up to 7°) | 7 |
| 4928-luft | 24728 | 113 (up to 46°) | 72–77 % | 50 (up to 10°) | 13 |
| wurf-ki | 4977 | 12 (up to 65°) | 88–100 % | 3 (up to 15°) | 3 (hip turned out up to 34°) |
| 722 | 12500 | 47 (up to 24°) | 43–67 % | 9 (up to 17°) | 4 |

The foot's turn against the knee is read only where the knee is bent at least 20° (`joint_angles.BENT`). Below that the knee's bending
plane is too uncertain. The projection uses the same edge. Most excesses sit just above it: the projection saw the knee at 19° and left
the foot alone. A later step of the chain then bent the knee a little further:
- the last limit pass;
- the foot planting;
- the 026 overlap correction;
- the 1 mm rounding of the stored joints.

The measurement then reads the full turn at once.

**Decision**: the foot's turn is limited at every knee bend, with no edge.
- **Measuring plane**: below 10° of knee bend the foot is measured against the hips' forward plane, the knee's hinge axis taken from
  the hip line, as `gait_nature.foot_align` already does. From 10° to 30° the knee's own plane takes over smoothly.
- **Allowed turn**: the table's footTurnIn and footTurnOut at that bend, which already depend on the knee bend.
- **Same definition everywhere**:
  - in the measurement, Python `joint_angles._leg` and TypeScript `joint-angles.ts`, kept equal by the shared fixture;
  - in the projection, `range_projection._foot`;
  - in the foot's heading, `foot_pose.heading`, which already blends from 10° to 30°.
- **Order**: the last pass after the 026 overlap correction stays as it is. It now catches the feet at every bend.

**Rationale**: a limit with an edge cannot hold a measure without one. The hip line is defined whenever the hips are, so a straight leg
gets a plane too.

**Alternatives considered**:
- Lower `BENT` to 10°: the turn read from a 10° knee is noise (027 US3: a held heading 8° from the leg already turned feet in).
- Run the projection once more at the very end: it treats the symptom, and the edge stays for the viewer and the measurement.

## R2 The overstretched knee

**Measured**: 3–50 frames per scene, 7–17° beyond the 5° of the table, always with the knee read nearly straight.

The knee counts as overstretched when its shank bends forwards: the twist of the shank about the thigh is more than 90° from "folded
straight back". For a nearly straight knee that twist is noise, so a knee bent 2° can read as 2° overstretched or 2° bent, and a few
millimetres flip it. The large values appear where the foot planting stretches a leg towards a held foot. Its reach (`REACH = 0.995`
of the leg) places the ankle on the far side of the hip–ankle line.

**Decision**:
- Read the knee's direction of bending against the hips' side axis (as R1), not against the twist alone. Overstretch is a shank in
  front of the thigh in the hips' forward plane.
- In `range_projection._leg`, clamp the overstretch to the table (5°) against that axis.
- `foot_planting.reach_leg` bends a stretched leg by at least the table's typical flexion instead of folding it the wrong way.

**Alternatives considered**: fix only the reading. The values up to 17° are real in the stored joints, so the build must change too.

## R3 The landing shin turning in one frame

**Measured in 027**: "Bone spin" counts more frames than before 027 (705: 7 → 21, 722: 2 → 13). It is mostly the left shin at
landing: it points forward at the end of the swing and bent back at touchdown. With the gait shaping alone it was already 6 frames.

**Decision**:
- `gait_shape.knee_rate` limits changes to the shaped knee target to 1000°/s before planting and later pose changes. This helps the
  target knee straighten at landing; it does not directly limit shin rotation or guarantee that the final placed shin stays under that
  rate.
- The landing test measures the placed shin after `foot_pose.place` on every frame, including the sequence ends, so later pose changes
  are covered by the synthetic acceptance case.
- The "Bone spin" rule stays as it is. The target is no more frames than before 027 (SC-001).

**Alternatives considered**: limiting final shin rotation after placement. That would also smooth the thigh's real turning motion; the
placed-shin test checks whether the current knee-target limit is sufficient for the landing case before adding that broader correction.

## R4 Crouch: knees bent while moving

**Known from 027**:
- Crouch is 5.1–12.4 % of moving frames against at most 5 %.
- Walking players crouch more than running ones.
- The gait shaping clamps the stance knee to the band's range only by the weight 1 − detail: a player the video shows large keeps the
  knee bend the body model read.
- The pelvis height is not read from the video. The body's lowest point is set on the grass (`pose_limits.build`), so a bent knee lowers
  the whole body, and a raised heel raises it.

**Decision**:
- **Clamp the stance knee for every moving player**, not only for those the video shows small, wherever the video gives no evidence of
  a deeper bend.
- **Evidence of a crouch** (Principle I: what the video shows wins): the player's height in the image is at least 10 % below the
  standing height the camera mapping gives at that position (`height_px` in `scene_poses`), for at least 0.3 s. Use the detection-box
  height or the vertical span of the keypoints read; if both are missing, use the body-model height projected at the pelvis where it
  read the player. If that is missing too, keep NaN and do not count the frame as seen crouched. US2's first task records the per-frame
  source available in the build.
- **New weight**: a second weight next to `gait_shape.weight`. The stance knee's weight is 1 outside a seen crouch, and the old weight
  inside one.
- **Check against a known real crouch**: the longest crouch of 027 (4928-luft own-1009, 31.0–33.4 s, a lunge in a turn) must stay
  (SC-003). The US2 clips show it.

**Rationale**: a body model fitted to a small, blurred player tends to bend the knees. The box height is direct, video-based evidence
of a lowered body, independent of the model.

**Alternatives considered**:
- Lower the crouch target: the owner's zombie remark is about exactly this.
- Raise the pelvis without changing the knee: the feet would leave the grass.

## R5 Push-off: the heel rising at toe-off

**Known from 027**:
- The heel's rise at toe-off stays near 0° in every band. The ranges used by the existing table are 10–25° for walking, 6–28° for
  jogging, and 11–32° for running and sprinting.
  (`gait_nature.RANGES["pushOff"]`).
- `foot_pose` lifts the heel only when the ankle would pass 27° of dorsiflexion (`DORSI_KEEP`), and only as far as the leg reaches.

**Decision**:
- In the push-off phase (`foot_pose.phases`, the last share of a stance), the foot pitches about its toe towards the middle of the
  band's push-off range. The pitch rises smoothly from the stance's flat foot.
- The stance knee straightens towards the band's lower stance bound at the same time.
- With the lowest point on the grass, this raises the body by the heel's lift. The other foot is in the air then (running) or just
  landing (walking).
- Where the walking foot in front already stands, the rise is capped by its reach. The heel then rises less, and the measure reports it.

**Rationale**: a person rises over the toes of the rear foot. Without the rise the knee must bend to keep the toe on the ground, which
feeds the crouch (R4).

**Alternatives considered**: pitch the foot alone. The ankle rises under a fixed hip and the knee bends, which is how 027 US2 made the
crouch worse.

## R6 Arm swing against the legs

**Known from 027**:
- The arms swing against the legs in 75–90 % of strides, against at least 90 %.
- The shaping turns the upper arm against the thigh of its side by the weight 1 − detail, and leaves arms raised above the shoulder.

**Decision**: correct the phase, not the size, for every moving player.
- In a stride where the arms are free, the upper arm's swing is shifted to oppose the thigh, by the share the reading is off.
- The arms are free when:
  - no arm action is seen (`gait_nature.arm_action`);
  - the ball is not nearer than 1.5 m;
  - no hand is above its shoulder.
- The size of the swing stays as read, so a well-read player keeps their style.
- The weight is 1 − the body model's trust in that arm, so a clearly read arm doing something else keeps it.

**Alternatives considered**: swap in the band's arm pattern. It overwrites what the video shows on near players.

## R7 Facing against travel

**Measured**: in the demo scene, running players (above 2 m/s over 0.4 s) face more than 120° from their travel in 6 of 1113
player-frames (0.5 %), all own-6 around 3.3 s.

**Decision**:
- **Measure**: a new rule "Facing back" in `visible_faults`, beside "Leg sideways". It counts moving player-frames at jogging pace or
  faster whose hips' forward direction is more than 120° from the travel over the last 0.4 s. The motion check and the motion report
  show it.
- **Build**: `gait_shape.face_travel` turns such a body to face the travel at full weight. Today's 20° limit at the shaping's weight
  stays for everything else.
- **Real backward running stays**. A body really running backwards steps backwards in its own hips' frame: the swinging thigh moves
  towards its back. A body read the wrong way round swings its thighs forward against the travel. Only the second case is turned.
- **No snap**: the turn is spread over at least 0.2 s at either end. A body cannot turn faster (`check_motion` "Body turn").

**Alternatives considered**: a stricter face_travel for all (for example 60°). It would also turn defenders backing off sideways and
players watching the ball.

## R8 Grip pose of the hands (viewer)

**Known**:
- The scene data has no fingers; the viewer gives each hand a relaxed palm (`hand-pose.ts`).
- The template figure has finger bones (index, middle, ring and pinky, three segments each); `curlFingers` sets one fixed curl in the
  rest pose.
- The ball in the hands (throw-in) is written by `ball_carry` as the ball position between the wrists. The viewer sees it as the ball
  near both hands, above 0.9 m.

**Decision**: a new `hand-contact.ts` decides per figure, frame and hand what the hand rests on or holds:
- **Rests on the knee, thigh or hip**: the wrist lies within 6 cm of that surface, taken as the limb capsules of the 026 body model of
  the figure's preset, for at least 5 frames, and moves less than 0.3 m/s against it. It starts and ends with a 3-frame blend.
- **Holds the ball**: the ball's centre is within 0.2 m of the midpoint of the wrists, the wrists are above 0.9 m, and both hands face it.
- **None**: everything else, so a hand swinging past the hip is not resting.

**The poses** (`hand-pose.ts`):
- A resting hand turns its palm onto the surface's normal, fingers along the limb, within the table's forearm turn and wrist ranges.
- A holding hand turns its palm to the ball's centre and curls its fingers round the ball's radius. The finger bones are set per frame
  only while the hand holds.
- The figure check reports hand contacts beside `armInTrunk`, so SC-007 can count them.

**Rationale**: the decision needs only what the viewer already has (figure joints, presets, ball position). No new scene data.

**Alternatives considered**: decide contacts in the build and store them. That is a new data field for a viewer-only detail, and the
ball in the hands is already in the data.

## R9 Order and delivery

**Decision**:
- **US1** (R1–R3) and **US2** (R4) go first, each its own pull request, with a candidate scene build and clips.
- **US3** (R5, R6) and **US4** (R7) follow.
- **US5** (R8) is viewer-only, needs no rebuild and can be stopped by the owner.
- **Rebuilds**: after each accepted story that changes poses, all real scenes are rebuilt as in 027. Use `motion_update`, and
  `--match-tracks` for 4928-*.
- **Clips**: rendered outside the devShell with `--headed --prime` (about 55 s per clip).

**Rationale**: US1 and US2 change the legs, which US3's push-off depends on. The owner may stop after any story (spec).
