# Research: Cloth motion

Decisions for feature 025, with the measurements behind them. Measurements of the offline trial (2026-12-03) are in the spec's
background.

## R1 Cloth engine in the browser

**Decision**: Jolt Physics soft bodies, through JoltPhysics.js (npm `jolt-physics` 1.1.2, MIT licence, WebAssembly, single-thread build).

Each cloth point gets a *skinned constraint*:
- bone weights: the shirt's and shorts' skin weights;
- maximum distance from the skinned place;
- back stop: a distance and sphere radius along the skinned normal, past which the point cannot go into the body.

These are the motion constraints, maximum distance and back stop of game cloth (NvCloth, Unreal's cloth), the setup the offline trial
asked for. `SoftBodyMotionProperties.SkinVertices(root, joints, n, hardSkinAll, …)` writes the skinned places each frame. With
`hardSkinAll` it places every point there without motion, which is the reset after a seek. Kinematic capsules carry the body volumes.

The measured cost (benchmark, 2026-12-04):
- **Setup**: Node 22 = V8 as in Chrome, one core, WebAssembly. Twenty tubes of cloth, each skinned to a pelvis and two thighs, maximum
  distance up to 4 cm, two capsule thighs, swinging legs, moving forward at 3 m/s.
- **Bound placement**: the body is created with `mUpdatePosition = false` and the player's root goes into `SkinVertices`. The fabric then
  trails the root's motion as well.

| Cloth points per player | Rate | Iterations | 20 players per step | Per player |
|---|---|---|---|---|
| 640 | 60 Hz | 5 | 5.6 ms | 0.28 ms |
| 1440 | 60 Hz | 5 | 12.1 ms | 0.61 ms |
| 640 | 30 Hz | 3 | 3.8 ms | 0.19 ms |

Edge length over rest length was 0.90–1.06 (5th to 95th percentile).

**Maximum distance is soft by a few millimetres**: in every iteration Jolt clamps each point to its maximum distance, and then applies
the edge and long-range constraints. Where the skinned shape is stretched (at a bending joint), these push a point 2–5 mm back out. This
holds for any edge compliance (0 to 1e-3, measured on a swinging tube, 2026-12-04). Points with maximum distance 0 stay exactly in place.
The slack is accepted as the engine's behaviour (`MAX_DISTANCE_SLACK` = 6 mm, spec SC-004) instead of an extra clamp of our own.

**Rationale**: Jolt is maintained (release 2026-11-21) and built for game characters: the skinned constraint is meant for exactly this. It
ships as a ready WebAssembly package with TypeScript types, and its licence is MIT. It has no build of our own and no licence beyond the
MIT notice (FR-007).

**Alternatives considered**:
- **NvCloth compiled to WebAssembly**: the trial engine, with the same concepts. But it has no maintained JavaScript binding, so we would
  build and maintain an Emscripten port. Its licence is NVIDIA's own (1-way commercial): usable, but less simple for the vereinsfunk
  integration.
- **ammo.js / Bullet soft bodies**: no maximum distance to a skinned place, and the binding is hardly maintained.
- **Rapier**: no cloth.
- **Own position-based solver**: rejected by the owner (no hand-built cloth).
- **Baking offline into the scene files**: vertex caches for 20 players are tens of megabytes per scene and do not fit live scenes (feature
  024) or vereinsfunk. Offline clips may still use the highest quality (R7).
- **ContourCraft (learned)**: deferred in the spec.

## R2 What is simulated: a coarse cloth mesh per garment

**Decision**: the template build cuts a coarse cloth mesh for each garment from the *unsubdivided* body: the same cut fields, hanging
profiles and offsets as the render garment, but at subdivision 0 instead of 1. The MakeHuman base mesh has even quads of about 2–3 cm,
so the cloth mesh is regular without remeshing. The trial's slits came from the degenerate edges of a remesh.

It is a single layer: the outer wall, without the solidify thickness. Its points carry:
- skin weights (the same transfer and step-1 hem weights as the render garment);
- a maximum distance (R4).

The viewer binds every render vertex of the garment to the cloth mesh once per geometry (closest triangle, barycentric weights, offset
along the interpolated normal). This mirrors the caching of `garment-tuck.ts` and reuses the triangle grid of `penetration.ts`.

The target is at most 1000 moving points per player. Points with maximum distance 0 (collar, shoulders, waistband) are pinned (inverse
mass 0) and cost almost nothing. If the shirt at subdivision 0 has more points, its held upper part is left out of the cloth mesh and
stays bound.

**Rationale**:
- One build serves every player (FR-006).
- A coarse, regular mesh costs about 0.3 ms per player (R1).
- The render mesh keeps its detail, creases and textures (FR-012).

**Alternatives considered**:
- Simulating the render mesh: about 9,500 points per shirt, 10 times the cost.
- Remeshing with pymeshlab: not available in Blender's Python, and it was the source of the trial's slits.
- Decimating: uneven triangles.

## R3 The shorts stay under the shirt by construction

*Changed in US2, see R11.*

**Decision**: where the shirt covers the shorts at rest, the shorts are not simulated. Their render vertices are bound to the *shirt's*
cloth mesh, at their rest offset under it (inside the shirt by the rest gap, at least 3 mm). Below the hem, the shorts' own cloth mesh
(the legs) moves and pushes against the thigh capsules. A band of TUCK_FADE (3 cm, as in step 1) under the hem blends the two bindings.

**Rationale**: Jolt does not collide soft bodies with each other. Binding the covered shorts to the shirt makes "the shorts are never seen
through the shirt" hold by construction, for any pose, including the hip crease (spec SC-001). This is how games handle hidden inner
layers.

**Alternatives considered**:
- **Simulating both and colliding them**: not offered by the engine, and costlier.
- **Shirt weights in the shorts**: tried in step 1, gives up to 10 mm at the hip crease.
- **Hiding the covered shorts**: a hole shows when the shirt lifts.

## R4 Maximum distances, back stop and body volumes

*Changed in US2, see R11.*

**Decision**:

*Maximum distance*, ramped smoothly along the geodesic distance from the held parts. These are start values, tuned on the clips with the
owner (spec assumption):
- hem: 4 cm;
- sleeve ends: 3 cm;
- shorts legs at their hem: 3 cm;
- collar, shoulders, waistband: 0.

*Back stop*: about 5 mm into the body side along the skinned normal, with a sphere radius of 5 cm.

*Body volumes*: capsules fitted once per body type in the build, from the template body's vertices per bone:
- pelvis;
- thighs and calves;
- lower spine and chest;
- upper arms and forearms.

Each capsule's radius is the 80th percentile of the body's distance from the bone segment. They are moved kinematically with the bones.

**Rationale**: maximum distance and back stop are what keeps game cloth stable and out of the body. The capsules push the fabric out where
the back stop alone is not enough (thigh lifting the hem).

## R5 Where the cloth runs and how it reaches the render mesh

*Changed in US2, see R11.*

**Decision**:
- **Simulation**: a `ClothWorld` module wraps Jolt. It is behind an asynchronous step interface, so it can run on the main thread (US2) or
  in a Web Worker (US3, when the measured cost needs it). The bone matrices go in; the cloth points come out as `Float32Array`s, moved
  with transferable buffers.
- **Rendering**: the garment's vertex shader takes the cloth mesh points from a float data texture per player. It applies the binding of
  R2 instead of skinning, wherever the cloth point is free.
- **Checking**: a CPU function applies the same binding, for the garment check and the report.
- **As built (US3)**: the engine side of a player (`cloth-core.ts`: skinning, Jolt, smoothing, guard, change of the normals) runs in a
  worker in the match viewer (`cloth-worker.ts`, `cloth-worker-host.ts`, `cloth-worker-scene.ts`) and in the page's thread for the
  report and the tests (`ClothScene`). The page sends the skinning matrices of a frame; the worker answers with the offsets and normal
  changes of the last two steps in a transferred buffer, and the page hands the old one back with the next step. One job is out at a time;
  the answer is shown a frame or two later. The change of the normals is computed at the steps and blended between them like the offsets.

**Rationale**:
- With 20 players, about 400,000 render vertices are moved each frame; on the GPU this costs almost nothing.
- The CPU path keeps the garment check (`figure-check.ts`) and the report exact.

## R6 Time: playing, seeking, pausing, cuts

**Decision**: the cloth steps with the scene time, at a fixed rate (30 Hz by default):
- **Playing**: as many fixed steps as the scene time advanced, at most 3 per frame.
- **Larger jump or backwards** (more than 0.1 s, or backwards): reset with `hardSkinAll`. The kit is shown bound at once and swings from
  there.
- **Pause or still time**: no steps.
- **Stepping one frame forward**: one frame's worth of steps.
- **A player entering, being filled in or leaving**: the player's cloth is reset to the bound place.
- **Switching cloth off**: the bound kit is shown.
- **Switching cloth on**: reset.

**Rationale**: FR-010 (never explode or jump). Resetting to the bound place is exactly what is shown with cloth off, so a reset never looks
broken.

## R7 Quality levels and level of detail

**Decision**: cloth is a quality effect in `quality.ts` (`QualityEffects.cloth`), with an address switch `cloth=0|1`:
- **high and standard**: cloth on;
- **low**: cloth off.

Level of detail per player, by size on screen:
- the nearest N players (12 by default) simulate at 30 Hz;
- all others stay bound;
- a player moving between the two blends over 0.3 s between bound and simulated points.

Offline clip rendering (high, no frame-time limit) simulates every player.

**Rationale**: FR-009 and FR-011, the 022 budget (SC-005), and phones later: their cost is read from the report.

**As built (US3)**: `cloth-lod.ts` ranks the players by size on screen (1 / distance, 0 outside the view) and keeps the 12 largest
(`CLOTH_PLAYERS`); a player outside them takes the place of the smallest only when 1.25 times larger, so one at the edge does not flip.
The blend scales the cloth's offset (`clothLevel`) over 0.3 s of wall-clock time, so it also runs while the scene is paused; a player
blending out is simulated until its level reaches 0. The report (`--cloth-report`) simulates every player, as before. Offline clips go
through the compare page, which shows one figure, so no limit applies there.

The steps run in a worker (R5, T036): at 12 players one step costs about 22 ms (1.5 ms per player in Jolt alone, 20 iterations on about
1000 points per player), more than a frame at 60 Hz can carry on the page's thread. The 12 players are the most: the driver simulates
only as many as the measured cost per player fits into 25 ms per step in the worker (8 ms on the page's thread), so a slower CPU (a power
profile, a phone) gets fewer players with cloth instead of fewer steps (`cloth-budget.ts`).

## R8 Measurement

**Decision**: the report runs in the viewer, where the cloth runs. It is a `cloth-report.ts` next to `figure-check.ts`, with the same
frame runner (`figure-frames.ts`), started from `tools/viewer_shot.py --cloth-report RESULT.json`.

It runs twice, with `cloth=0` and `cloth=1`, and prints both side by side.

Swing and settling, per region:
- the distance of each cloth point from its bound place, per frame;
- after each stop or turn (the root's speed or heading changes sharply), its peak and the time until it stays under 20 % of the peak.

Body and layer checks:
- `figure-check.ts` also measures the cloth-moved garments (via the CPU path of R5).

Cost:
- the cloth's own step time and the frame time (`frame-meter.ts`).

**Rationale**:
- FR-013 and FR-014.
- The report reuses the existing checks instead of a second measuring path.

## R9 Licence notices

**Decision**: the viewer build carries the MIT notice of Jolt Physics and JoltPhysics.js, as a third-party notice next to the template
licences, linked from the page's existing licence information.

**Rationale**: the MIT licence requires the notice in copies (FR-007).

## R11 Changes in US2 (owner review, 2026-12-04)

The first US2 build looked like the agreed design on clips at full speed, but the owner saw the fabric flutter and flicker at a quarter
speed, holes in the thigh, legs through the shorts and the shorts through the shirt. The cloth report had measured the same (I had taken
its numbers for a fault of the report). Measured causes and the changes:

| Seen | Cause (measured) | Change |
|---|---|---|
| fabric flickers in slow motion | the cloth steps at 30 Hz of scene time; at a quarter speed only every eighth image had a step, and the free fabric stood still between steps while the body moved on | the shown cloth is the image's own skinned kit plus the cloth's offset from its skinned place, interpolated between the last two steps |
| shorts through the shirt with the cloth standing still (up to 40 mm), hem points 2.5 cm off | the garments were rebuilt from the coarse cloth mesh: that lost what the viewer does to the skinned kit (the shorts take the shirt's weights under it, garment-tuck.ts) and every binding error | the garment is skinned exactly as without cloth; the shader adds the offset of the three cloth points of its binding, weighted (with no motion the kit is the bound one, bit for bit) |
| legs through the shorts, fabric up to 27 cm off its place | body capsules are rigid on their bones; at a bending joint the skinned fabric lies inside them, and the engine applies collisions after the maximum distance | no capsules; back stop at the skinned place (distance 0, radius 0.3 m, nearly a plane) |
| shorts through the shirt at the hip when the hem swings up | the back stop only keeps a point in front of its own skinned place; a hem below the hip's bulge slid up into it | each moving point is kept outside its garment's skinned surface near it (cloth-guard.ts): the skinned kit lies over the shorts and the body, so the fabric cannot newly enter either |
| crumpled fabric, ragged sleeve and leg ends | free edges of 4 cm on a coarse mesh buckle one or two edges wide | maximum distances halved; the offset is smoothed over the cloth mesh (6 passes, free points only) |
| holes in the thigh | the build removes the body 3 cm in from the garment edge | the body stays 8 cm in under the free edges (contract template-cloth) |

Result on veo-szene-nah-ki (20 players, report us2-r6): body through garments as without cloth for every player; shorts through the shirt
in 3 checked frames against 5 without cloth; held parts 0.0 cm off; swing p95 1.5-3 cm at the hem, 2-2.5 cm at the shorts legs, about
1 cm at the sleeves.

Not solved by the cloth, and not caused by it: legs crossing through each other in the poses (owner, same day; also without cloth). It
goes to a general body-collision feature (026).

## R10 Existing artifacts (graphify, 2026-12-04)

The fork-point graph of this worktree was queried for:
- cloth simulation and garment physics;
- garment skin weights and the tuck;
- viewer settings and switches;
- the figure check, penetration and reports;
- web workers;
- seeking and playback.

There is no cloth simulation and no worker. The artifacts to extend:

| Artifact | Extended by |
|---|---|
| `web/app/lib/scene/quality.ts` (`QualityEffects`, `LEVELS`) | the `cloth` effect |
| `web/app/lib/scene/match-options.ts` | the `cloth` address switch |
| `web/app/lib/scene/template.ts` | attaching the cloth mesh and binding where shirt and shorts are dressed, next to `tuckUnder` |
| `web/app/lib/scene/garment-tuck.ts` | its rest-space helpers reused for the binding; the tuck stays for the bound kit |
| `web/app/lib/scene/penetration.ts` (`buildGrid`, `firstHit`, `corner`) | closest-triangle queries of the binding |
| `web/app/lib/scene/figure-check.ts` and `figure-frames.ts` | checking the cloth-moved garments; the frame runner of the cloth report |
| `web/app/lib/scene/frame-meter.ts` | frame time in the report |
| `tools/template_garments.py` (`surface`, `clip`, `make_garment`, `hang_from_trunk`) | the cloth mesh at subdivision 0 |
| `tools/template_hem.py` | the hem weights of the cloth mesh |
| `tools/viewer_shot.py` (`--penetration`) | gets `--cloth-report` next to it |

New modules are only made where nothing exists:
- the Jolt wrapper;
- the binding;
- the cloth report;
- the capsule fit and maximum-distance map in the build.
