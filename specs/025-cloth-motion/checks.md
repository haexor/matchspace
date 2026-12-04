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

## US4
