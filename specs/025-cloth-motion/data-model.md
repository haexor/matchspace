# Data Model: Cloth motion

## Cloth mesh (per body type and garment, in the template glb)

| Field | Meaning | Rules |
|---|---|---|
| node name | `Cloth_shirt`, `Cloth_shirtLong`, `Cloth_shorts` | one per garment of the template; the long-sleeved shirt has its own |
| positions, triangles | single-layer outer surface at subdivision 0 of the body (research R2) | no degenerate triangles where the cloth moves: every edge ≥ 5 mm, every angle ≥ 10° on triangles with a moving point; the held parts (pinned, not simulated) have no folds; manifold or boundary edges only |
| JOINTS_0 / WEIGHTS_0 | skin weights as the render garment, including the step-1 hem weights | four per point, sum 1 |
| `_MAXDIST` | maximum distance from the skinned place (m) | 0 at collar, shoulders and waistband; ramps up to the hem (2 cm over 15 cm), short-sleeve ends (1.5 cm over 8 cm), long-sleeve cuffs (0.75 cm over 6 cm) and shorts legs (1.5 cm over 12 cm) |
| `_COVERED` (shorts only) | 1 where the shirt covers the shorts at rest, 0 from TUCK_FADE below the shirt hem | the shorts points with 1 are not simulated (R3) |

Validation:
- each moving garment has at most 1000 points with `_MAXDIST` > 0;
- every render vertex of the garment lies within 2 cm of the cloth mesh at rest.

## Binding (per pair of render geometry and cloth mesh, built in the viewer, cached)

| Field | Meaning |
|---|---|
| `triangle` | cloth-mesh triangle per render vertex |
| `bary` | barycentric weights in it |
| `offset` | signed distance along the interpolated cloth normal (m) |
| `source` | the own cloth mesh; the shorts are also bound to the shirt's cloth mesh, which gives their place under the shown shirt: a covered vertex further out than that is pressed in along the shirt's normal (never moved sideways). The coverage is computed per render vertex: 0 at and below the shirt's hem, 1 from PRESS_FADE (1.5 cm) above it, so the press stays hidden under the shirt |

## Cloth state (per shown player, in the viewer)

| Field | Meaning | Transitions |
|---|---|---|
| `points` | current cloth points (world) per garment | stepped at a fixed rate; reset to the skinned place on a seek of more than 0.1 s, backwards time, a scene change, entry, filling or switching on |
| `offset` | how far each simulated point is from its skinned place at the last two steps, smoothed over the cloth mesh | shown in every image as the skinned place of that image plus the offset, interpolated between the two steps (the page draws faster than the cloth steps) |
| `lastTime` | scene time of the last step | |
| `level` | `simulated`, `bound`, or blending between them (0..1) | changes with the nearest-players ranking; blends over 0.3 s |

States: `bound` → (switched on, near) → `simulated` → (seek, cut) → reset → `simulated`; (far) → blend → `bound`.

## Cloth report (per scene, JSON)

The report holds:
- the scene and the frames looked at, with `cloth` set to `off` or `on`;
- per player, per region (`hem`, `sleeves`, `shortsLegs`, `held`):
  - `swing`: peak distance after stops and turns (m), p50 and p95;
  - `settle`: time to below 20 % of the peak (s), p50;
  - `distance`: p95 and maximum distance from the bound place (m);
  - `stretch`: p95 and maximum of edge length over rest length, minus the bound kit's;
- per player: `shortsInShirt` and `bodyThrough` as the garment check gives them (frames, deepest);
- `cost`: cloth step time per frame (p50, p95), per simulated player, and the frame time.

See [contracts/cloth-report.md](contracts/cloth-report.md).
