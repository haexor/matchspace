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

## US3

## US4
