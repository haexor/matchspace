# Implementation Plan: Natural body

**Branch**: `027-natural-body` | **Date**: 2026-12-06 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/027-natural-body/spec.md`

## Summary

One table of human joint ranges for the whole body, one measurement of how natural bodies and gaits are, and a pose chain that keeps
every joint inside the table and builds feet, hands and gait from what the body does.

**Joint range table** (research R2, R3): a data file shared by the build, the checks and the viewer. It covers:
- ankle: up, down, and turn against the knee, the turn allowed growing with the knee bend;
- knee: a hinge;
- hip;
- spine: the shoulder line against the hip line (turn and side bend);
- shoulder, including how far the upper arm may turn;
- elbow;
- wrist and forearm turn (viewer only);
- neck and head.

Every range gives its published source. The angles are read from the 20 joints of the scene data with one set of formulas, written once in
Python and once in TypeScript. A shared fixture keeps the two equal.

**Measurement** (R4, R5):
- **Joint range**: new rules "Joint range", "Crouch" and "Gait range" in the scene's motion check, with violations per joint, direction and
  player.
- **Gait naturalness**: new measures in the motion report, next to the gait numbers of 023, per speed band and with the published range
  beside each: stance knee, foot landing and push-off, swing knee, arm swing against the legs, trunk lean, step length and rate, crouch.
- **Baseline**: all real scenes, plus the 023 US2 motion that was set aside.

**Feet** (R6, R7): the foot is no longer set level and forward in the world. It is set from the ankle angles against the shin, chosen by
the phase of the step:
- landing on the heel;
- flat while standing;
- the heel rising when the ankle reaches its range (a push-off);
- relaxed in the swing.

Where the body model read the foot clearly, its reading is kept inside the range.

**Ranges in the pose chain** (R7): the final limit pass of the pose chain applies the whole table, and so does the limit step of the 026
overlap correction. A last pass after the feet from the video keeps them in range too. The projection is continuous; where it acts, it is
smoothed over time, and jumps are measured as in 026.

**Gait** (R8): the method for US3 is fixed only after the US1 numbers show which gait measures fail. The candidates are named in R8.

**Viewer** (R9):
- hands get a natural forearm turn and wrist within the table;
- the head and the feet are checked against the table;
- the figure check reports the same rule.

## Technical Context

**Language/Version**: Python 3.12 (build and tools), TypeScript with Nuxt 4 and three.js (viewer).

**Primary Dependencies**: numpy and scipy, both already used. The pose chain: `pose_limits.py`, `foot_planting.py`, `foot_fit.py`,
`body_pose.py`, `pose_fit.py` and `motion_clips.py` (the running patterns). The 023 gait measure (`gait_measure.py`, `motion_report.py`),
the 026 overlap correction (`collision_solver.py`, `body_collision.py`) and the viewer's pose driver. No new packages.

**Storage**: files.
- **Joint range table**: one JSON file in the repository, read by Python and the viewer.
- **Poses**: in the scene's pose chunks, as before.
- **Reports**: the build output, `meta.json` (`motion.gait`, `bodyCollision`), the motion report's `report.json`.

**Testing**: Python `unittest` (`tests/`), Vitest (`web/`), a shared fixture of poses with known angles, the motion check and motion report
on the real scenes, the viewer's figure check, and clips for the owner.

**Target Platform**: the Linux build machine (devShell), and the browser viewer, which only reads the table.

**Project Type**: data pipeline (CLI tools) and a web viewer.

**Performance Goals**: building a scene takes at most 1 minute longer (SC-010). The measurement takes seconds per scene. The viewer's cost
per frame does not grow measurably: the hand turn is a few vector operations per figure.

**Constraints**:
- at most 0.5 % of player-frames outside a range, none more than 5° beyond (SC-001);
- fidelity to the video at most 2 % worse (SC-006);
- no extra foot slip, bone lengths within 1 mm;
- the 026 overlap measure no worse (SC-007);
- the correction does not jump: 99 % of joint changes within 1 cm per frame, as 026 measures them.

**Scale/Scope**: about 15 real scenes of about 20 players and 250–750 frames; 20 joints per player; 5 figure presets.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Rule | How this plan holds it |
|---|---|
| Changes only in worktrees | worktree `matchspace.worktrees/027-natural-body`, branch from `origin/main` |
| graphify first before new functions | R1 lists the existing pieces found in the graph and the code; extended, not duplicated: `pose_limits.limit_directions`, `check_motion`, `gait_measure`, `motion_report`, `foot_planting.contacts`, `pose_fit.follow_through`, `figure-check.ts`, `pose-driver.ts` |
| Files about 500 lines at most | `pose_limits.py` has 464 lines: the ranges go into new modules (`joint_ranges.py`, `foot_pose.py`), and `pose_limits` only calls them; `gait_measure.py` (158) gets a sibling `gait_nature.py`; in the viewer, new modules next to `figure-check.ts` (384) and `pose-driver.ts` (289) |
| Tests in their own files | every new module gets a test file; the shared fixture is in `tests/fixtures/` |
| English code, docs, data; UI texts through i18n | data values in English; no new UI text planned; if the figure check shows the new rule, through i18n |
| No local absolute paths, no secrets | paths relative to the repository |
| Conventional Commits, no squash merge, no agent attribution | as in every feature |
| Settings apply on selection, errors as toasts | no new settings or actions in the UI |
| Footage of minors stays local | clips and renders under `data/work/`; docs and PRs carry numbers |
| Information only from the video | ranges and gait norms are general human knowledge with sources; the running patterns already in the project stay the fill-in where the video shows nothing (R10); no new recordings or bought animation |

**Result**: passes before research and again after the design; no exceptions to justify. R10 records one point for the owner: the existing running patterns.

## Project Structure

### Documentation (this feature)

```text
specs/027-natural-body/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── joint-ranges.md        # the shared table: format, joints, directions, sources
│   ├── naturalness-report.md  # motion check rule "Joint range", gait naturalness in the motion report, build output
│   └── viewer.md              # hands, head, feet in the viewer; the figure check's rule
└── tasks.md                   # /speckit-tasks
```

### Source Code (repository root)

```text
web/app/lib/scene/
├── joint-ranges.json         # NEW (US1): the table (R2); read by Python and the viewer
├── joint-angles.ts           # NEW (US1): angles of the 20 joints, as joint_angles.py
├── joint-range-check.ts      # NEW (US4): violations of a figure, in the figure check
├── figure-check.ts           # US4: adds the rule
├── hand-pose.ts              # NEW (US4): natural forearm turn and wrist of the figure's hands
└── pose-driver.ts            # US4: uses hand-pose; head and foot within the table

tools/
├── joint_angles.py           # NEW (US1): angles per joint and direction from the 20 joints (R3)
├── joint_ranges.py           # NEW (US1, US2): load the table; violations (US1); projection into the ranges (US2)
├── gait_nature.py            # NEW (US1): gait naturalness per speed band against the published ranges (R5)
├── check_motion.py           # US1: rule "Joint range"
├── motion_report.py          # US1: a "Natural gait" section, before and after
├── gait_measure.py           # US1: speed bands as R5, shared with gait_nature
├── foot_pose.py              # NEW (US2): step phase per leg; the foot from the ankle angles (R6)
├── pose_limits.py            # US2: limit_directions applies joint_ranges; directions_from_h36m and follow_through no longer set feet in the world
├── scene_poses.py            # US2: the foot pass after foot_fit; the order of R7
├── collision_solver.py       # US2: unchanged code; its limit step now includes the table, through limit_directions
└── (US3)                     # decided after the US1 baseline (R8)

tests/
├── test_joint_angles.py      # angles on poses with known angles; agrees with the fixture
├── test_joint_ranges.py      # violations; projection: inside stays, outside lands on the border, continuous
├── test_gait_nature.py       # synthetic walks and runs: in range, crouched, toes folded, arms in step with the legs
├── test_foot_pose.py         # phases from stance; landing, flat, push-off, swing; ground and planting kept
├── test_check_motion_nature.py  # the new rules
└── fixtures/joint-angles.json  # shared with the viewer: joints, expected angles, expected violations
```

**Structure Decision**: the repository's two parts as they are: Python tools under `tools/` with tests under `tests/`, the viewer under
`web/`. The table is one data file. The angle formulas exist once per language, kept equal by a shared fixture, as the body model of 026.

## Delivery

Each story is its own pull request. The owner looks at the numbers and clips of each before the next.

1. **US1, measurement**:
   - the table with sources;
   - the angle formulas (Python and TypeScript, with the shared fixture);
   - the rule "Joint range" in the motion check;
   - gait naturalness in the motion report;
   - the baseline on all real scenes and on the 023 US2 motion set aside;
   - SC-002 shown.
2. **US2, joint ranges**:
   - the foot from the phase of the step;
   - the table in the final limit pass and in the 026 limit step;
   - the foot pass after `foot_fit`;
   - all real scenes rebuilt;
   - numbers before and after (SC-001, SC-006, SC-007, SC-010);
   - clips of the worst cases.
3. **US3, gait**: the method chosen from the US1 numbers (R8); rebuild; numbers (SC-003–SC-005); clips of walking, running, turning and
   kicking players.
4. **US4, viewer**: hands, head and feet; the figure check (SC-008); frame time before and after.

## Open points for the tasks

- **Hands from the reading**: the body model reads hand points (MHR70) that are not used today. US4 starts with a natural default. Using
  the readings needs hand points in the scene data, a change of format; it waits until a second camera shows hands better (R9).
- **Speed bands**: `gait_measure` has walk, jog and sprint (1–2, 2–4 and from 4 m/s). R5 splits them into four bands with youth values.
  The 023 report keeps its own numbers comparable: the old bands stay as a summary.
- **The 023 US2 work**: `motion.023-steps/` stays aside, with no code taken over unless US3 needs it (R8).
- **Run arguments of the real scenes**: a full rebuild with `motion_update.py` needs the `veo_scene.py` arguments of the run each scene
  came from. They are recorded only for the demo scene and 722 (`specs/023-gait-and-contact/checks.md`). The tasks collect the others
  first and record them in `checks.md`. Scenes whose arguments cannot be found are rebuilt with the pose step only, or named as left out.

## Complexity Tracking

No constitution violations to justify.
