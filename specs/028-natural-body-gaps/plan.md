# Implementation Plan: Natural body, the remaining gaps

**Branch**: `028-natural-body-gaps` | **Date**: 2026-12-08 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/028-natural-body-gaps/spec.md` (accepted by the owner, "mach das", 2026-12-08).

## Summary

Feature 027 left the joint excesses, crouch, push-off, arm swing and the viewer figure's range short of their targets. 028 closes these
gaps without a second copy of any range or rule. Research: [research.md](research.md).

**US1 Feet and knees** (R1–R3):
- **Foot turn**: limited at every knee bend. Below 10° it is measured against the hips' plane, and the knee's own plane takes over up
  to 30°. Today's edge at 20° goes, and 50–100 % of the remaining excesses sit just above it.
- **Overstretched knee**: read and clamped against the hips' side axis. Today a nearly straight knee's noisy twist decides it.
- **Landing shin**: it no longer turns over in one frame.

**US2 Crouch** (R4):
- **Stance knee**: clamped for every moving player, not only for those the video shows small.
- **Where the read bend stays**: where the player's height in the image shows a lowered body (at least 10 % below the standing height
  for 0.3 s).

**US3 Push-off and arm swing** (R5, R6):
- **Push-off**: the rear foot pitches about its toe to the band's push-off range. The knee straightens and the body rises with it.
- **Arm swing**: the phase is corrected to oppose the legs where the arms are free, and the size stays as read.

**US4 Facing** (R7):
- **New rule "Facing back"**: running hips more than 120° from the travel.
- **Build**: turns such a body back where its legs swing forward against the travel, and leaves real backward running.

**US5 Hands** (R8): the viewer decides per hand whether it rests on the knee, thigh or hip or holds the ball, and poses the hand on the
surface or round the ball. The figure check reports it.

## Technical Context

**Language/Version**: Python 3.12 (build and tools), TypeScript with Nuxt 4 and three.js (viewer).

**Primary Dependencies**: numpy, as in 027. No new packages.
- **Pose chain**: `pose_limits.py`, `range_projection.py`, `joint_angles.py`, `gait_shape.py`, `foot_pose.py`, `foot_planting.py`.
- **Measures**: `gait_nature.py`, `visible_faults.py`, `check_motion.py`, `motion_report.py`.
- **Viewer**: `pose-driver.ts`, `hand-pose.ts`, `figure-check.ts`.

**Storage**: files, unchanged formats. `meta.json` gains shaping counts, and `report.json` gains `visibleFaults.facingBack`
([contracts](contracts/)).

**Testing**:
- Python `unittest` in `tests/`, and Vitest for the viewer;
- the shared fixture `tests/fixtures/joint-angles.json`, which gets new cases;
- the motion check and the motion report on all real scenes;
- the viewer's figure check;
- owner clips.

**Target Platform**: the Linux build machine (devShell), and the browser viewer.

**Project Type**: data pipeline (CLI tools) and a web viewer.

**Performance Goals**:
- **Scene build**: at most 1 minute longer (SC-010). The new steps are vector operations per frame.
- **Viewer frame time**: at most 1 ms more. The hand contact costs a few capsule distances per hand, plus finger bones only while
  holding the ball. Measure it as T052 of 027 did: alternating pairs, the median of the paired differences.

**Constraints**:
- **SC-001 to SC-007**: the targets of the spec.
- **SC-008**:
  - the fidelity report at most 2 % worse;
  - contact slip median ≤ 0.05 m/s;
  - the 026 overlap measure no worse;
  - the 027 visible faults no worse.
- **Smoothness**: corrections are smooth over time, and no joint jumps (99 % of joint changes within 1 cm per frame, as 026 measures).

**Scale/Scope**: 16 real scenes (6 distinct motion runs and their copies), 20–30 players each, 250–1250 frames.

## Constitution Check

*GATE: checked before research and again after design.*

| Principle | Touched | How the plan complies |
|---|---|---|
| I. The video is the only source | yes | Every correction yields to what the video clearly shows: <br>• a seen crouch (image height); <br>• a foot turn the video reads within the range; <br>• real backward running (legs swing backwards); <br>• an arm the body model reads with trust. <br>Norms only fill where the video is unclear. |
| II. Own tracking | yes | Only the build's own readings (body model, keypoints, detection boxes, camera mapping). No Veo data. |
| III. Nothing disappears | no | No player or ball is removed; poses change only. |
| IV. Physically possible bodies | yes | The purpose of the feature: no joint beyond the table, at any knee bend (R1, R2). Lying and falling bodies are left as 027 leaves them (`skip`). |
| V. Contact between players | yes | Hand contact is with the figure's own body and the ball only. A hand on another player is left as read; the shaping leaves arms near the ball and arms in action alone (R6, R8). |
| VI. Quality over quantity | yes | The same 16 scenes; no tuning to the single camera beyond the thresholds named in research. The owner may stop after any story. |
| VII. Appearance from the video | no | Nothing about textures or faces. |
| VIII. English, i18n | yes | All code and documents in English. No new UI text. If the `hands=0` switch gets a control later, it goes through i18n. |
| IX. External services | no | None used. |
| X. Modular, switchable effects | yes | The hand contact is a figure detail that can be switched off (`hands=0`, as `kit=0`). |

spaex rules:
- worktree `028-natural-body-gaps`;
- no agent attribution in commits or pull requests;
- Conventional Commits, no squash;
- files ≤ 500 lines, tests in separate files: `range_projection.py` (314) and `foot_pose.py` (440) stay below 500, and `foot_pose`'s push-off goes into a new `push_off.py` if it would pass 480;
- no local absolute paths in committed files;
- reuse matched by code search (Reuse below); query `graphify-out/` (built 2026-12-08 when the worktree was created) before writing
  `hand-contact.ts`, the only new named code.

**Result**: no violation. **Post-design re-check**: the same, as the design adds no data source, no UI text and no new file format.

## UI Building Blocks

- **Reused as it is**:
  - Compare page with its camera angles (`web/app/pages/compare.vue`, `web/app/components/compare/CompareStage.vue`), for the owner
    clips.
  - Match viewer with the figure check, for close stills of the hands.
- **Extended**: none.
- **New**: none.
- **Feedback**: no new loading, error or empty states.

## Reuse

- **Reused as it is**:
  - Joint angles (measurement): `tools/joint_angles.py:158` `angles`, mirrored in `web/app/lib/scene/joint-angles.ts`.
  - Range excess, summary and listing: `tools/joint_ranges.py:51` `excess`, `:84` `summary`, `:98` `listing`.
  - The range table: `web/app/lib/scene/joint-ranges.json`. Its values stay unless a source shows one is wrong.
  - Rule "Bone spin": `tools/check_motion.py:262`.
  - Stances and speed bands: `tools/gait_measure.py:61` `stances`, `:56` `band4_of`.
  - Gait measures, crouch, push-off and arm swing ranges: `tools/gait_nature.py:44` `RANGES`, `:56` `CROUCH`, `:111` `player_nature`, `:225` `failing`.
  - No-worse guards (legs crossed, arm in shirt, gliding, leg sideways): `tools/visible_faults.py:164` `rules`, `:177` `counts`.
  - Motion report before/after: `tools/motion_report.py:135` `report` (`--previous`).
  - Ball in the hands, written as ball position between the wrists: `tools/ball_carry.py:114` `carry`, via `tools/scene_output.py:87`.
  - Figure check, with arm in trunk and joint range: `web/app/lib/scene/figure-check.ts`, `arm-trunk.ts`, `joint-range-check.ts:132` `jointRangeMeter`.
  - Clips and stills: `tools/viewer_shot.py` with `--page compare --clip`, `view=…`, `--penetration` and `--headed --prime`.
  - Rebuild: `tools/motion_update.py`, and `--match-tracks` for 4928-*.
- **Extended**:
  - `tools/range_projection.py:128` `_foot`: the foot's turn is also limited below 20° knee bend, against a plane taken from the hip line (as `gait_nature.foot_align` already does, `STRAIGHT_KNEE`).
    - Callers: `pose_limits.build` (`tools/pose_limits.py:169`), so every pose build, including `scene_fill` and `synth_poses`.
    - `tools/joint_angles.py:83` `_leg` and `joint-angles.ts` must read the same, with the fixture `tests/fixtures/joint-angles.json`.
  - `tools/range_projection.py:89` `_leg`: the knee's overstretch is decided from a stable side axis (hips) instead of the noisy twist of a nearly straight knee. Callers as above. `joint_angles._leg` gets the same reading.
  - `tools/foot_pose.py:108` `heading`: below the bend where the hinge holds, the foot follows the travel or hips instead of the trunk's forward only. Caller: `foot_pose.apply`/`place`.
  - `tools/foot_pose.py:384` `_swing`: the landing shin is limited to the bone spin rate. Caller: `foot_pose.apply`.
  - `tools/foot_pose.py:150` `_place_contact` / `:223` `apply`: the heel rises at toe-off to the band's push-off range. The hip may rise with it (research decides where the pelvis height is set).
  - `tools/gait_shape.py:254` `shape` and `:115` `weight`:
    - stance-knee crouch correction and arm swing also act on well-read players where the video does not clearly show a deeper bend or a different arm action;
    - a second weight per part instead of one weight for all.
    - Caller: `tools/scene_poses.py:211`.
  - `tools/gait_shape.py:216` `face_travel`: a running body that faces more than 120° from the travel is turned back whatever its detail, unless it reads as moving backwards. Caller: `shape`.
  - `tools/visible_faults.py:32` `RULES`: a new rule "Facing back" (running, hips more than 120° from the travel over 0.4 s). Callers: `check_motion`, `motion_report`, `scene_shares`.
  - `web/app/lib/scene/hand-pose.ts`: two hand poses beside the relaxed palm, resting (palm on a surface) and holding the ball. Caller: `pose-driver.ts:235`.
  - `web/app/lib/scene/figure-check.ts`: a report of hand contacts beside `armInTrunk`.
- **New**:
  - `web/app/lib/scene/hand-contact.ts`: per figure, frame and hand, what the hand rests on or holds (knee, thigh, hip, ball, none), from the figure's joints and the ball position.
    - Looked at `trunk-clearance.ts`, which pushes arms out and detects no contact.
    - Looked at `arm-trunk.ts`, a measurement inside the figure check, not in the pose driver.
    - `pose-driver.ts` has 340 lines and needs no further responsibility.

## Project Structure

### Documentation (this feature)

```text
specs/028-natural-body-gaps/
├── spec.md
├── plan.md              # this file
├── research.md          # R1–R9
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── naturalness-report.md   # check_motion, motion_report, meta.json additions
│   └── viewer.md               # hand contact, figure check
├── checklists/requirements.md
├── checks.md            # numbers per story (written during implementation)
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
tools/
├── joint_angles.py        # US1: foot turn at every bend, knee overstretch against the hips' side axis
├── range_projection.py    # US1: same readings in the projection
├── foot_pose.py           # US1: heading below the hinge's bend, landing shin's turn rate; US3: push-off pitch
├── push_off.py            # US3, only if foot_pose.py would pass 480 lines
├── foot_planting.py       # US1: reach_leg bends a stretched leg the right way
├── gait_shape.py          # US2: stance knee for all, weight per part; US3: arm phase; US4: facing back
├── crouch_seen.py         # US2: image height against standing height (new, if gait_shape.py would pass 480 lines)
├── scene_poses.py         # US2: passes image height and height_px to the shaping
├── visible_faults.py      # US4: rule "Facing back"
├── check_motion.py, motion_report.py   # US4: show the rule
tests/
├── fixtures/joint-angles.json          # US1: new cases
├── test_joint_angles*.py, test_range_projection*.py, test_foot_pose*.py, test_gait_shape*.py, test_visible_faults*.py
web/app/lib/scene/
├── joint-angles.ts (+ test)            # US1: same readings as Python
├── hand-contact.ts (+ test)            # US5, new
├── hand-pose.ts (+ test)               # US5: rest and hold poses
├── pose-driver.ts                      # US5: calls hand-contact, blends the pose
├── figure-check.ts                     # US5: handContact report
web/app/lib/query.ts (+ test)           # US5: hands=0
```

**Structure Decision**: the existing layout of 027. Python tools under `tools/`, tests under `tests/`, and viewer code under
`web/app/lib/scene/`. New files only where a file would pass the size limit, or for the new hand contact.

## Delivery

Each story is its own pull request. The owner judges numbers and clips before the next one starts, and may stop after any story.

1. **US1**:
   - baseline with the new readings, recorded in `checks.md`: the readings change the numbers before the build does;
   - the build change;
   - candidates of nah-ki, nah2-ki, 4928-luft, wurf-ki, 705 and 722;
   - the motion check and report, and the figure check;
   - clips of the worst feet.
2. **Rebuild** of all real scenes after US1 is accepted, as in 027 #97.
3. **US2**:
   - the image-height evidence: which height per frame the build has;
   - the stance knee for all;
   - candidates;
   - clips of walking players, the scenes with most crouch, and 4928-luft own-1009.
4. **Rebuild**, then **US3**: push-off and arm phase, with clips from the side.
5. **US4**:
   - the rule first, measured on all scenes;
   - then the build change;
   - clips of the cases.
6. **US5** (viewer only, no rebuild):
   - the hand contact and poses;
   - the figure check;
   - close stills;
   - the frame time.

The fidelity reports (20–28 min per scene) and the rebuilds are long, mechanical runs: delegate them. Clips: outside the devShell with
`--headed --prime`, and watched by me before they go to the owner.

## Open points for the tasks

- **US1**: the new readings may raise the "before" numbers. A foot turned in under a 15° knee is now counted. `checks.md` records the
  merged scenes with the old and the new reading side by side.
- **US2**: if neither the detection box nor the keypoints' span is available per frame in `scene_poses`, the seen-crouch evidence
  comes from the body model's pelvis height where it read the player. That is an alternative to settle in the first US2 task, before
  any shaping changes.
- **US3**: if the arm phase correction does not reach 90 % on near players, report it and let the owner judge from clips before
  touching the size of the swing.

## Complexity Tracking

No constitution violation to justify.
