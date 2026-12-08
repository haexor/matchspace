# Contract: motion check and motion report additions

The 027 contract (`specs/027-natural-body/contracts/naturalness-report.md`) stays valid. Feature 028 changes it as follows.

## `tools/check_motion.py`

```text
.venv/bin/python tools/check_motion.py SCENE [START_S END_S] [--listing N] [--presets PRESETS.json]
```

- **"Joint range"**: same line format as 027. The foot's turn and the knee's overstretch use the readings of
  [data-model.md](../data-model.md). The rule now also counts a foot turned in under a knee bent less than 20°.
- **New rule "Facing back"**, after "Leg sideways":
  - same line format: the player-frames, their share of moving player-frames at jogging pace or faster, and the players;
  - the listing names the player, the time and the angle from the travel.
- The line `at least one rule violated` includes it. The exit status is unchanged.

## `tools/motion_report.py`

```text
.venv/bin/python tools/motion_report.py SCENE [--previous] [--json] [--candidates N] [--contacts N]
```

- **Visible faults**: gets the column "Facing back", the share as defined above, before and after with `--previous`.
- **`report.json`**: `visibleFaults.facingBack` per scene and per player, with the share, the frame count and the largest angle.
- **Natural gait**: unchanged. Push-off, crouch and arm swing keep their 027 definitions, so before and after stay comparable.

## Build output (`meta.json`)

- `motion.shaped` counts gain:
  - `stanceAll`: frames whose stance knee was clamped outside a seen crouch;
  - `seenCrouch`: frames the video shows crouched;
  - `armPhase`: frames whose arm phase was shifted;
  - `faceBack`: frames turned back to face the travel;
  - `pushOff`: feet given a push-off pitch;
  - `pushOffCapped`: of these, the ones capped by the other foot's reach.
- No other field changes.
