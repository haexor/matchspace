# Checks: Cloth motion

Numbers only. Renders and clips of players stay under `data/work/`.

## Graphify (research R10)

The fork-point graph was queried on 2026-12-04. There is no cloth simulation and no worker in the code base. The artifacts extended are
listed in research R10.

## Engine benchmark (research R1)

| Cloth points per player | Rate | Iterations | 20 players per step | Per player |
|---|---|---|---|---|
| 640 | 60 Hz | 5 | 5.6 ms | 0.28 ms |
| 1440 | 60 Hz | 5 | 12.1 ms | 0.61 ms |
| 640 | 30 Hz | 3 | 3.8 ms | 0.19 ms |

Setup: Node 22, one core, `jolt-physics` 1.1.2.

Maximum-distance slack on the swinging test tube: 4.9 mm at edge compliance 0, 2.2 mm at 1e-3. Held points: 0 mm.

## Foundational (T004–T007)

- `pnpm -C web vitest run app/lib/scene/cloth app/lib/query app/lib/scene/quality.test.ts`: 62 passed.
- The browser load of the `.wasm` file is checked when the cloth first runs in the viewer (US2).

## Baseline (US1)

`tools/viewer_shot.py veo-szene-nah-ki … --cloth-report`, 2026-12-04, templates of main (after #67), cloth not yet built (on = off):

- 250 frames, 20 players. All four regions (hem, sleeves, shorts legs, held parts) are measured for every player.
- The report itself takes 8 s, plus the garment check (step 5).
- Swing, distance from the bound place and stretch: 0.0 everywhere, as expected without cloth. Limits: 0.
- Garment check (same as `--penetration` on main):
  - shorts through the shirt: opponent-7 in 2 frames (4.2 mm), own-6 in 2 frames (3.7 mm), opponent-15 in 1 frame (2.3 mm);
  - body through garments, at boots and socks only: opponent-7 in 6 frames (8.3 mm), own-5 in 5 (8.5 mm), own-1007 in 2 (5.9 mm),
    opponent-1002 in 1 (5.2 mm).
- Verdict: fail on SC-001 (shorts through the shirt). This is the baseline US2 must fix.

## US2

Report `tools/viewer_shot.py veo-szene-nah-ki … --cloth-report`, 2026-12-04, templates rebuilt in the worktree (research R11), 250 frames,
20 players, cloth off and on in the same run.

Swing and distance with cloth on (p95 per player; median and largest over the players):

| Region | Swing p95 | Largest distance from the bound place | Stretch p95 (vs. the bound kit) |
|---|---|---|---|
| hem | 2.3 cm (max 3.8) | 4.4 cm | 15 % (max 22) |
| sleeves | 1.0 cm (max 1.2) | 1.5 cm | 9 % (max 14) |
| shorts legs | 1.4 cm (max 2.6) | 3.0 cm | 5 % (max 8) |
| held parts | 0.0 | 0.0 | 0 |

Garment check, same run:

| | Cloth off | Cloth on |
|---|---|---|
| shorts through the shirt | 5 frames (3 players), deepest 4.2 mm | 4 frames (4 players), deepest 6.9 mm |
| body through garments (boots and socks only) | 14 frames, deepest 8.5 mm | the same frames and depths for every player |

Limits with cloth on: points beyond their maximum distance plus 6 mm 37 535 (sampled vertex-frames; the guard pushes a hem lifted into the
hip's bulge out over the hip), stretch over 5 percentage points 449 868, missing garments 0. Verdict: fail on SC-001 and SC-004.

- SC-001 (no shorts through the shirt in any checked frame) is missed with and without cloth; with cloth the count goes down, the
  deepest frame (opponent-7) up.
- The stretch limit compares against the bound kit, which skinning itself stretches at the hip and shoulder: fabric that keeps its
  length is counted as stretched there. Open: whether the limit should compare against the fabric's rest length.
- Cost with all 20 players simulated: 47 ms per frame (p95 75 ms), 2.3 ms per player. Over the budget; US3 (level of detail, worker).

Before the review (run us2-r2, cloth rebuilt from the cloth mesh, body capsules): hem distance up to 22 cm, stretch p95 60–150 %, shorts
through the shirt in 42–47 of 50 checked frames up to 50 mm, body through garments up to 50 mm. With the cloth standing still (maximum
distance 0) the shorts already came through the shirt up to 40 mm: the cause was the rebuilt garment, not the simulation (research R11).

Look: slow-motion clips (speed 0.25) and every frame of own-6 and own-1007 from four camera angles, cloth off and on, under
`data/work/cloth-025/`. No flicker, crumples, holes or legs through the own shorts. Legs crossing through each other occur in the poses
with and without cloth (feature 026).

## US3

Demo scene `veo-szene-nah-ki` playing, 1200×800, 2026-12-05. Frame time from `<html data-frame-ms>` (5 s windows; the scene lasts 10 s, so
the first two windows are playing). The NVIDIA GPU was not usable that day (driver and kernel module out of step until a restart): Intel
UHD 770 only, where the frame is bound by the GPU.

| Viewer | Standard | High |
|---|---|---|
| main (all 20 players simulated in the page) | 77 / 85 ms | 73 / 78 ms |
| level of detail (12 players, in the page) | 47 / 49 ms | 55 / 61 ms |
| level of detail and worker | 46 / 50 ms | 53 / 62 ms |
| cloth off | 45 / 50 ms | 54 / 60 ms |

On Intel the cloth no longer shows in the frame time. Level of detail alone looks as good there because the page's work overlaps the
GPU's; on NVIDIA (about 14 ms per frame at standard) 28 ms of cloth per frame on the page's thread would set the frame time, which is why
the worker is in.

NVIDIA RTX A2000 (`--prime`, 2026-12-06, after a restart), same scene and size, two runs each:

| Viewer | Standard | High |
|---|---|---|
| main (all 20 players simulated in the page) | 112–154 ms | 117–133 ms |
| level of detail and worker | 15.2–16.2 ms | 16.5–17.1 ms |
| cloth off | 14.7–14.9 ms | 16.4–16.9 ms |

SC-005 is met (standard below 33 ms, high below 50 ms): the cloth adds about 1 ms at standard and nothing measurable at high.

The worker took 40 ms per step that day (3.4 ms per player and step; the day before 22 ms and 1.9 ms), with the CPU on the balanced
power profile and the powersave governor; main's frame time was slower by the same factor. At 40 ms per step the worker manages about
25 of the 30 steps per second: the steps it cannot take are dropped (at most MAX_STEPS per job), so the cloth then moves a little less than
the scene. The limit now follows the measured cost (below).

Where the cost was (page's thread, 20 players, before US3, per frame while playing): Jolt 38 ms (1.4 steps per frame), guard 10 ms,
normals 6 ms (computed for every image), smoothing 4 ms, skinning 3 ms. Changes:
- the guard tests a triangle's plane before the closest point, and skips points lying on their own triangles' planes;
- `Math.hypot` replaced by `Math.sqrt` in the guard and the normals; no array per triangle in the normals;
- the change of the normals at the steps instead of every image (blended like the offsets);
- skinning matrices only in frames with a step.

Cost per simulated player:
- worker, 12 players: 22 ms per step, 1.8–1.9 ms per player and step (`<html data-cloth-step-ms>`, `data-cloth-player-ms`); at 30 Hz
  about 68 % of one core;
- Jolt alone (Node and Chrome alike): 1.5 ms per player and step (shirt 710 points, shorts 288, 20 iterations);
- report, every player in the page's thread: 41 ms per frame (p95 79 ms), 2.06 ms per simulated player (US2: 47 ms, 2.3 ms).

Phones (CPU about 4 times slower): about 7.5 ms per player and step; at 30 Hz the worker carries 4 players, at 15 Hz 8. A phone level
would need fewer players or iterations; not part of this story.

The worker leaves the same state as the page's thread (difference below 1 µm over a walk and stop, `cloth-worker-scene.test.ts`). Offsets
in the worker's answers up to 3.6 cm. The change of a normal exceeds a half turn at 289 of 587,065 point-answers (0.05 %, free points
where the fabric folds); the computation is the one of US2.

T031 remains open: the visual notes above do not record the owner's SC-006 verdict.

Limit by cost (T036, `cloth-budget.ts`): the worker measures its cost per player and step (smoothed), and the driver simulates only as many
players as fit into 25 ms per step (three quarters of the 33 ms between two steps; 8 ms per step on the page's thread without a worker).
It drops at once to what fits, rises one player at a time while the cost with one more stays below 85 % of the budget, and holds each
change for 1 s. The limit in force is on the page as `<html data-cloth-players>`, the steps dropped as `data-cloth-dropped` (%).
NVIDIA RTX A2000, balanced power profile and powersave governor, 2026-12-06, the same scene:

| Viewer | Frame time standard | Frame time high | Worker step | Players with cloth | Steps dropped |
|---|---|---|---|---|---|
| main (limit 12) | 15.5 / 14.9 ms | 16.8 / 16.6 ms | 40 ms | 12 | about 1 in 6 |
| limit by cost | 15.3 / 14.7 ms | 16.4 / 16.2 ms | 20–22 ms | 5–6 | 0 % |

The worker step now stays below the 33 ms between two steps, so the answer comes one frame later as planned. On this profile only the
5–6 players largest on screen move with cloth; with the CPU as on 2026-12-05 (1.9 ms per player and step) all 12 fit.

Report with cloth on (`--cloth-report`, every player): verdict as in US2 (fail on SC-001 and SC-004). The poses have been corrected by
feature 026 since, so the counts differ a little from US2: shorts through the shirt 6 frames off, 2 on (deepest 5.1 mm); points beyond the
maximum distance 38 472, stretch over the limit 464 612.

## US4
