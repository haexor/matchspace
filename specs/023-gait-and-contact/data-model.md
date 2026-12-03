# Data Model: Gait and contact

The motion stays in the scene's existing files (`poses/`, `tracks.bin`): the viewer reads them as today. New are the runtime entities of
the pipeline, a few counters in `meta.motion`, and two sections of `motion/report.json`.

## Footfall (runtime, `tools/footfalls.py`)

One foot's stance in a player's moving stretch.

| Field | Type | Rule |
|---|---|---|
| `side` | `l` \| `r` | feet alternate |
| `down`, `up` | frame | touch-down and lift-off; `up - down` = duty factor × cycle (R2) |
| `place` | (x, y) m | on the pitch; the body's ground position at mid-stance (`mid`), offset sideways by half the step width, or the reading's ankle when clear and within 0.25 m |
| `heading` | rad | the foot's direction (toe), from the path's heading at mid-stance |
| `anchored` | bool | the timing comes from a stance the video shows (R2), not from the pace alone |

Validation:
- Footfalls of one foot do not overlap.
- Left and right alternate.
- The step rate between anchors stays within 0.8–1.25 × the pace's rate (first 0.6–1.6: limping steps).
- A footprint lies within leg reach of the hip in every frame of its stance (R3), else the bounce yields.

## Step phase and bounce (runtime)

- `phase` per frame: 0 at the left foot's touch-down; one cycle (2π) is a double step. It is continuous through gaps.
- `bounce` per frame: the vertical offset of the pelvis and everything above it.
  - Its amplitude is set by the pace (R3).
  - Its sign by gait: running is lowest at mid-stance, walking is highest at mid-stance.
  - It is 0 below 0.7 m/s and in frames on the ground.

## Body volume (runtime, `tools/body_volumes.py`)

12 volumes per player and frame: `head` (a sphere), `trunk`, `upperArm.l/r`, `foreArm.l/r`, `thigh.l/r`, `shin.l/r`, `foot.l/r`
(capsules). Each has two end points from the joints (one for the head) and a radius (R5, scaled by stature / 1.75 m).

## Contact event (measure, `tools/contact_measure.py`)

| Field | Type | Meaning |
|---|---|---|
| `pair` | [id, id] | players, sorted |
| `parts` | [part, part] | capsules of the deepest overlap |
| `depth` | m | deepest overlap (capsule distance below the sum of radii) |
| `frames` | int | frames with overlap deeper than 0.01 m |
| `frame`, `videoTime` | int, s | frame of the deepest overlap and its time in the video |

## Pose result additions (`tools/scene_poses.PoseResult`)

- `measuredXY` per player: positions before `fit_poses` changed them (for the path bound, R8). Not stored in the scene.
- Counters printed by the pipeline and kept in `meta.motion.gait`:
  - `footfalls`, `anchored` (share of footfalls timed by the video), `read` (share placed on the read ankle);
  - `bounceYield` (frames where reach lowered the pelvis by more than 3 cm), `rolled` (foot frames rolled further to stay in reach),
    `movingFrames` (player frames in footfalls);
  - `pathLargest`, `pathMean` (m): deviation of the final path from the measured one (SC-007);
  - `contactFrames`, `contactLargestShift` (m), `contactLargestStep` (m per frame), `contactLeft` (pairs still overlapping at the
    bound).

## Report additions (`motion/report.json`)

`gait` per player and as a scene median:

```json
{ "plantedShare": { "walk": 0.58, "jog": 0.39, "sprint": null },
  "slip": 0.03,
  "bounce": { "walk": 0.025, "jog": 0.06, "sprint": null, "phase": 0.48, "inRange": 0.86 },
  "cadence": { "within15": 0.84 },
  "jitter": { "path": 0.31, "knee": 0.4, "ankle": 0.35, "elbow": 0.5, "hand": 0.6 } }
```

Units: shares 0..1, slip in m/s, bounce in m, phase as a share of the stance (0.5 = mid-stance), jitter in cm per frame (RMS of the
second difference). `null` where a pace band has fewer than 4 steps.

`contact`:
- `events`: contact events, deepest first;
- `pairs`: number of pairs with an overlap;
- `deepest` (m);
- `shiftLargest` (m) and `stepLargest` (m per frame), from `meta.motion.gait`.

`previous`: the same two sections for `motion.previous/`, when present (as in 018).

Deterministic: the same motion gives the same bytes (sorted keys, fixed rounding).
