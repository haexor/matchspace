# Data model: Natural body

## Joint range table

One file, `web/app/lib/scene/joint-ranges.json`, read by the Python tools and the viewer ([contract](contracts/joint-ranges.md)).

| Field | Meaning |
|---|---|
| `version` | integer; raised when a range changes, so reports name the table they used |
| `tolerance` | degrees a measured angle may exceed a range before it counts (reading noise); one value for all joints |
| `joints[]` | one entry per joint and direction |
| `joints[].joint` | `ankle`, `knee`, `hip`, `spine`, `shoulder`, `elbow`, `forearm`, `wrist`, `neck` |
| `joints[].direction` | for example `dorsiflexion`, `plantarflexion`, `inversion`, `eversion`, `footTurnOut`, `footTurnIn`, `flexion`, `extension`, `abduction`, `adduction`, `internalRotation`, `externalRotation`, `lateralBend`, `rotation`, `pronation`, `supination`, `radialDeviation`, `ulnarDeviation` |
| `joints[].max` | degrees, the athletic maximum (the limit the build keeps) |
| `joints[].typical` | degrees, the usual active range (reported, not enforced) |
| `joints[].by` | optional: the range depends on another angle, as `{ "angle": "knee.flexion", "points": [[0, 25], [90, 45]] }` (the foot's outward turn against the knee by the knee bend); linear between points |
| `joints[].source` | key into `sources` |
| `joints[].scope` | `scene` (measurable on the 20 joints) or `viewer` (forearm and wrist: only on the figure) |
| `sources` | key → author, year, title, DOI or URL |

Rules:
- every entry has a source;
- `max ≥ typical ≥ 0`;
- a direction appears once per joint;
- left and right use the same entries, mirrored by the formulas.

## Joint angles

Computed per player and frame from the 20 joints ([R3](research.md)). One value per `joint.direction` and side, in degrees, or none where
the angle is undefined (for example the knee's turn when the knee is straight, or the upper arm's turn when the elbow is straight). The
formulas exist in `tools/joint_angles.py` and `web/app/lib/scene/joint-angles.ts`, and agree within 0.1° on the shared fixture.

## Joint range violation

| Field | Meaning |
|---|---|
| player, frame | as in the scene |
| joint, direction, side | as in the table |
| excess | degrees beyond `max` (only above `tolerance`) |

Summed per scene into the rule "Joint range": the player-frames with any violation, and per joint and direction the count, the share, and
the median and largest excess.

## Step phase

Per leg and frame, from the standing-foot detection (`foot_planting.contacts`) and the touch-downs of the 023 gait measure:

| Phase | When |
|---|---|
| `landing` | the first 15 % of a stance |
| `stance` | the middle of a stance |
| `pushOff` | the last 25 % of a stance |
| `swing` | the foot is in the air |
| `none` | the player stands still or lies on the ground; no gait phase |

The shares are starting values; R6 names their source and the tasks may tune them on the US1 numbers.

## Gait naturalness measures

Per moving player and speed band (`walk` 1–2 m/s, `jog` 2–3.5, `run` 3.5–5.5, `sprint` from 5.5), per measure: the median, the published
range, and the share of steps inside it ([R5](research.md)).

| Measure | From |
|---|---|
| `stanceKnee` | knee bend of the standing leg at mid-stance |
| `landing` | foot angle against the ground at touch-down (positive: toes up, a heel landing) |
| `pushOff` | ankle plantarflexion at lift-off |
| `swingKnee` | largest knee bend in the swing |
| `armSwing` | phase of the arm swing against the legs (opposite = 180°), and its size |
| `trunkLean` | forward lean of the trunk against the band's range |
| `stepLength`, `stepRate` | against the band's range, scaled by body height |
| `crouch` | share of frames with both knees bent beyond the band's crouch limit |

## Naturalness report

In the motion report's `report.json`, a `nature` section next to `gait` and `contact` (023):
- the table `version`;
- `jointRange`: per joint and direction, the count, the share and the excesses; the worst player-frames;
- `gait`: scene-pooled summaries per band, every measure;
- `players`: each player's gait summaries per band, so pooled results cannot hide an individual player's out-of-range measures;
- `verdicts`: SC-001, SC-003, SC-004 and SC-005, each `ok` or `miss` with the value;
- with `--previous`, the same for the previous motion.

The build writes the counts into `meta.motion.nature`.
