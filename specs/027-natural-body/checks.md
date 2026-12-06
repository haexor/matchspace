# Checks: Natural body

Numbers only. Renders and clips of players stay under `data/work/`.

## Graphify (research R1)

The graph of the fork point (9774 nodes, `graphify-out/graph.json`) was queried on 2026-12-06 for ankle, dorsiflexion, plantarflexion,
joint angle, range of motion, gait, cadence, crouch, arm swing, wrist, pronation and hand pose. Found:

- the 023 gait measure (`tools/gait_measure.py`) and its report helper `tools/gait_report.py`, which prints the gait section of
  `tools/motion_report.py`;
- `foot_planting.contacts` (standing feet) and the running cadence of `tools/motion_clips.py`;
- the fixed joint limits of `tools/pose_limits.py` and the rules of `tools/check_motion.py`.

Nothing measures joint angles against ranges, the ankle, or gait against published norms. The new modules extend these: the four speed
bands live in `gait_measure`, the naturalness section of the report goes into a sibling of `gait_report` (`tools/nature_report.py`), and
the rules of `check_motion` call `joint_ranges` and `gait_nature`.

## Run arguments of the real scenes (US2)

## Baseline (US1)

## Joint ranges (US2)

## Gait (US3)

## Viewer (US4)
