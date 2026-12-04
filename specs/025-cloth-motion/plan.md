# Implementation Plan: Cloth motion

**Branch**: `025-cloth-motion` | **Date**: 2026-12-04 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/025-cloth-motion/spec.md`

## Summary

Shirt and shorts get limited game-style cloth, as agreed with the owner: each cloth point moves within a maximum distance of its skinned
place, the body pushes it out, and the shorts stay under the shirt.

**Engine**: Jolt Physics soft bodies, through JoltPhysics.js (MIT licence, WebAssembly), with their skinned constraints:
- bone weights;
- maximum distance;
- back stop.

Kinematic capsules carry the body volumes (research R1). The benchmark gives 0.28 ms per player and step for 640 cloth points (one core,
5 iterations).

**Template build**: it cuts a coarse cloth mesh per garment from the unsubdivided body, with the same fields and hem weights as the render
garment (R2), and fits the maximum distances and capsules (R4).

**Viewer**:
- It binds each render vertex to the cloth mesh once (R2) and moves the render mesh on the GPU.
- A CPU path of the same binding serves the garment check (R5).
- The covered part of the shorts is bound to the shirt's cloth mesh, under it, so the shorts cannot come through by construction (R3).
- Time handling resets the cloth on seeks, cuts and entries (R6).
- Cloth is a quality effect with an address switch and a nearest-players level of detail (R7).

**Measurement**: a cloth report in the viewer, run with cloth off and on (R8).

## Technical Context

**Language/Version**:
- **Viewer**: TypeScript, Nuxt 4, three.js.
- **Template build**: Python 3.12, with Blender's Python inside the build.

**Primary Dependencies**:
- **New**: `jolt-physics` 1.1.2 (npm, MIT, WebAssembly, single-thread build).
- **Existing**: three.js, the template build (`tools/template_build.py`, `template_garments.py`, `template_hem.py`), numpy.

**Storage**:
- **Template glb**: per body type, new nodes `Cloth_shirt`, `Cloth_shirtLong` and `Cloth_shorts` (cloth meshes with skin weights, plus
  the attributes `_MAXDIST` and `_COVERED`).
- **presets.json**: per body type, the body capsules.
- **Results**: the cloth report as JSON under `data/work/`.

**Testing**:
- `vitest` (`pnpm -C web test`), one test file per new module, on synthetic meshes and skeletons. Jolt runs in Node.
- `unittest` for the build helpers.
- Scene checks with `tools/viewer_shot.py`: `--penetration`, `--cloth-report`, `--frame-time`.

**Target Platform**: desktop browser (Chromium on the owner's laptop, NVIDIA GPU) for the targets. Phones are judged from the cost per
player.

**Project Type**: web viewer plus offline template build.

**Performance Goals**:
- 022 frame-time targets with 20 players and cloth on: standard < 33 ms, high < 50 ms.
- Cloth step time ≤ 8 ms per frame on the main thread; above that, a Web Worker (R5).

**Constraints**:
- **Bound look unchanged**: with cloth off the viewer is exactly as today (SC-007).
- **Limits**: no point beyond its maximum distance, and stretch within the limit of FR-005.
- **Stable time**: seeks and cuts never explode (R6).
- **Data**: no new data from outside the video.

**Scale/Scope**:
- 5 body types × 3 garments of cloth mesh.
- 20–22 players per scene; at most 12 simulated at once in standard viewer quality, while high-quality offline rendering simulates all players.
- At most 1000 moving points per player.

## Constitution Check

*Gate before Phase 0, re-checked after Phase 1.*

| Principle (spaex constitution, project rules in memory) | Status |
|---|---|
| Work in a dedicated worktree on a topic branch, PR to main, no squash merge | ✅ worktree `025-cloth-motion`, one PR per story |
| Conventional Commits; no agent references in commits or files | ✅ |
| Files ≤ 500 LoC, one reason to change per file | ✅ new modules split by concern (see structure); `template_garments.py` (669 lines today) gets no new logic, the cloth mesh goes into a new `template_cloth.py` |
| Tests in separate files | ✅ `*.test.ts` per module, `tests/test_template_cloth.py` |
| Consult graphify before new named artifacts | ✅ done (research R10) |
| Settings apply on selection, no inline success or error messages, errors as toasts | ✅ the cloth switch acts at once. If the engine fails to load, a toast is shown and the bound kit stays |
| UI texts via i18n (de, en); code, docs and data in English | ✅ |
| Existing engine, no hand-built cloth (owner) | ✅ Jolt (R1); the build only prepares meshes, weights, distances and capsules |
| Nothing may disappear or jump (owner) | ✅ resets to the bound place, blended level of detail (R6, R7) |
| Physically possible poses, textures unchanged (owner) | ✅ motion within limits around the existing pose; only the shape moves |
| Minors: clips and renders local, numbers only in docs and PRs | ✅ `data/work/` |
| No local absolute paths, no secrets in commits | ✅ |
| Third-party licence notices | ✅ MIT notice of Jolt in the viewer (R9) |

No violations, so Complexity Tracking stays empty.

**Re-check after Phase 1**: The design adds:
- one npm package;
- three glb nodes and one presets field, both versioned through the template fingerprint;
- one address switch and one quality effect;
- one report command.

The gates still pass.

## Project Structure

### Documentation (this feature)

```text
specs/025-cloth-motion/
├── spec.md
├── plan.md              # this file
├── research.md          # R1–R10
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── template-cloth.md     # glb nodes, attributes, capsules in presets.json
│   ├── viewer-switch.md      # address switch, quality effect, seek and cut behaviour
│   └── cloth-report.md       # report command and JSON
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
tools/
├── template_cloth.py         # new: cloth mesh at subdivision 0, maximum-distance map, covered flag, capsule fit (in Blender)
├── template_garments.py      # calls template_cloth after the garments (no new logic)
├── template_preset.py        # fingerprint inputs + capsules into presets.json
└── viewer_shot.py            # --cloth-report

tests/
└── test_template_cloth.py    # distance ramp, covered flag, capsule fit on synthetic meshes

web/app/lib/scene/
├── cloth/
│   ├── cloth-world.ts        # Jolt setup, soft bodies, capsules, fixed-rate stepping, reset (R1, R6)
│   ├── cloth-player.ts       # one player's cloth: bone matrices in, cloth points out, level-of-detail blend (R7)
│   ├── cloth-binding.ts      # render vertex ↔ cloth mesh binding, CPU apply (R2, R3, R5)
│   ├── cloth-material.ts     # shader patch: binding instead of skinning, from a data texture (R5)
│   ├── cloth-time.ts         # scene time → steps or reset (R6)
│   ├── cloth-report.ts       # swing, settling, distance, stretch, cost (R8)
│   └── *.test.ts             # one per module
├── quality.ts                # QualityEffects.cloth
├── template.ts               # attach the cloth per figure
└── figure-check.ts           # measure the cloth-moved garments

web/app/lib/query.ts          # cloth=0|1
web/i18n/locales/…            # switch label, load-failure toast (de, en)
```

**Structure Decision**: the cloth is a self-contained folder, `web/app/lib/scene/cloth/` (FR-009). Leaving it out or switching it off
leaves today's bound kit. The template build gets one new module, so `template_garments.py` does not grow.

## Delivery order

Each story is its own PR, and the owner judges each one before the next:
1. **US1 measurement**: the cloth report with cloth off. This is the baseline.
2. **US2 one player**:
   - the build parts (cloth mesh, maximum distances, covered flag, capsules);
   - Jolt on the main thread, the binding, the shorts bound under the shirt;
   - the switch;
   - side-by-side clips for the owner.
3. **US3 whole scene**: level of detail, frame time, and the worker if the step time exceeds 8 ms.
4. **US4 robustness**: scripted seeks, pauses and cuts in the report; resets verified.

## Complexity Tracking

No violations.
