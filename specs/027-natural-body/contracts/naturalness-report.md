# Contract: naturalness in the motion check, the motion report and the build

The 018 and 023 contracts stay valid (`specs/018-natural-motion/contracts/cli.md`, `specs/023-gait-and-contact/contracts/cli.md`). This
feature adds the following.

## `tools/check_motion.py`: rules "Joint range", "Crouch" and "Gait range"

```text
.venv/bin/python tools/check_motion.py SCENE [START_S END_S] [--listing N] [--presets PRESETS.json]
```

- A new rule `Joint range`, after `Body part in body part`, in the same line format: the player-frames with any joint beyond its range
  (more than the table's tolerance), their share, and the players.
- Under it, for every joint and direction with violations: the count, the median and largest excess, and the worst player-frames (as
  many as `--listing`).
- A rule `Crouch`: the moving player-frames with both knees bent beyond the band's crouch limit ([R5](../research.md)), their share and
  the players. It counts as broken above 5 % of moving player-frames (SC-004).
- A rule `Gait range`: per band and measure, the share of steps outside the published range. It counts as broken where a measure with at
  least 4 steps has more than 10 % of its steps outside (SC-003), or the arm swing is opposite in fewer than 90 % of strides (SC-005).
- The line `at least one rule violated` includes the new rules.
- Exit status unchanged.

## `tools/motion_report.py`: section "Natural gait"

```text
.venv/bin/python tools/motion_report.py SCENE [--previous] [--json] [--candidates N] [--contacts N]
```

After the 023 gait and contact sections:
- **Joint range**: per joint and direction, the share of player-frames beyond the range and the largest excess.
- **Natural gait**: per speed band (walk, jog, run, sprint), one line per measure ([data-model.md](../data-model.md)): the median, the
  published range, and the share of steps inside it. Bands with fewer than 4 steps print `n/a`.
- **Verdicts**: SC-001, SC-003, SC-004 and SC-005, each `ok` or `miss` with the value.

With `--previous`, every number is printed as `before → after`. `report.json` gets the `nature` section. The output is deterministic.

## `tools/veo_scene.py` / `tools/motion_update.py`: build output

No new arguments. The pose step prints, next to its counters:

```text
Joint range: P player-frames beyond (S %), largest X° (joint.direction); feet from the step phase in F % of frames
```

It writes the same counts into `meta.motion.nature`. Like the gait counters, this is information: it does not fail the run.

## `tools/body_collision.py` (behaviour)

No new arguments. Its limit step applies the whole table, through `pose_limits.limit_directions`. The `limitsHit` count in `bodyCollision`
now includes the new joints.
