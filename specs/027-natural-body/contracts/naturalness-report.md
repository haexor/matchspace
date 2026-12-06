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
- A rule `Crouch`: the moving player-frames with both knees bent beyond the band's crouch limit ([R5](../research.md)), their share of
  moving player-frames and the players. It counts as broken above 5 % of moving player-frames (SC-004).
- A rule `Gait range`: per band and measure, the share of steps outside the published range. An adjustable measure counts as broken
  where at least 4 steps are measured and more than 10 % are outside (SC-003). Step rate and length are reported but do not count as
  failures because FR-009 preserves their video-derived timing and placement. Arm swing counts as broken when it is opposite in fewer
  than 90 % of eligible strides (SC-005); US3 adds the eligibility rule for strides where the arms perform another action.
- Three rules for what the US1 clips showed (FR-017, `tools/visible_faults.py`), after `Gait range`:
  - `Legs crossed`: moving, the left ankle more than 5 cm right of the right ankle (the trunk's left axis); value in cm.
  - `Arm in shirt`: a forearm or hand more than 1 cm inside the trunk plus its garment (shirt 2.3 cm over chest and waist, shorts 1.4 cm
    over the pelvis, from `tools/template_garments.py`); the listing names the pair.
  - `Gliding`: a player's standing feet slip more than 0.05 m/s (median), or in a pace band with at least a second of frames a foot
    stands more than 10 percentage points less or more of the time than people do; the listing names the slip or the band and side.
- The line `at least one rule violated` includes the new rules.
- Exit status unchanged.

## `tools/motion_report.py`: section "Natural gait"

```text
.venv/bin/python tools/motion_report.py SCENE [--previous] [--json] [--candidates N] [--contacts N]
```

After the 023 gait and contact sections:
- **Joint range**: per joint and direction, the share of player-frames beyond the range and the largest excess.
- **Natural gait**: `report.json` records each player's measures per speed band (walk, jog, run, sprint), with the median, published
  range, and share of steps inside ([data-model.md](../data-model.md)). The text report shows scene-pooled band summaries. Bands with
  fewer than 4 steps print `n/a`.
- **Verdicts**: SC-001, SC-003, SC-004 and SC-005, each `ok` or `miss` with the value.

With `--previous`, every number is printed as `before → after`. `report.json` gets the `nature` section. The output is deterministic.

## `tools/veo_scene.py` / `tools/motion_update.py`: build output

No new arguments. The pose step prints, next to its counters:

```text
Joint range: P player-frames beyond (S %), largest X° (joint.direction); crouched in C % of moving frames
```

`build_line` and `build_counts` currently produce joint-range and crouch values; unavailable crouch prints `-`. These counts are
informational and stored in `meta.motion.nature`. The foot-phase percentage is planned for US2 (T032), not available in this revision.

## `tools/body_collision.py` (behaviour)

No new arguments. In this revision its limit step still uses the existing hard-coded limits through `pose_limits.limit_directions`, and
`bodyCollision.limitsHit` counts only violations of those limits. Applying the whole joint-range table is deferred to US2.
