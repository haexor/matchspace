# CLI contracts: Gait and contact

The 018 contracts (`specs/018-natural-motion/contracts/cli.md`) stay valid. This feature adds the following.

## `tools/motion_report.py` (additions)

```text
.venv/bin/python tools/motion_report.py SCENE [--previous] [--json] [--candidates N] [--contacts N]
```

Additional output after the 018 lines:

- **Gait**: one line per moving player:
  - planted share per foot by pace band;
  - slip in stance (m/s);
  - bounce and in-range share per pace band (cm and 0..1), with stance phase for walking and running separately;
  - the share of steps with cadence within 15 %;
  - path, knee and hand jitter (cm per frame).

  Then a scene line with the medians and a verdict against SC-002, SC-003, SC-004 and SC-006 (each `ok` or `miss` with the value).
- **Contact**: the N deepest contact events (default 10), each with the pair, parts, depth (cm), frames and video time. Then the number
  of pairs, the deepest depth, the largest contact shift and the largest shift per frame, with a verdict against SC-005.
- With `--previous`: each number as `before → after`.
- `report.json` gets the `gait` and `contact` sections ([data-model.md](../data-model.md)). Deterministic as before.
- Exit status unchanged (0; 1 without raw readings). The verdicts are information, not a failure.

## `tools/veo_scene.py` / `tools/motion_update.py` (behaviour)

No new arguments. The pose step prints, next to its existing counters:

```text
Gait: N footfalls (A % timed by the video), bounce held back by reach in Y frames
Contact: P pairs overlapped in F frames; largest shift S m (step T m/frame); L pairs left at the bound
Path bound: largest deviation from the measured position D m, mean M m (bound 0.15 / 0.05)
```

and writes the same counters into `meta.motion.gait`. A deviation above the bound is printed as a warning naming the player and frame.
It does not fail the run: the owner judges, the report keeps the number.

## `tools/check_motion.py` (unchanged rules)

Run on the rebuilt scene as in 018. Balance violations stay at or below 0.66 % of frames on the demo scene (SC-008).
