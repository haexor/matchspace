# Evaluation record: jolt-version

## Candidate

- Source: https://github.com/jrouwe/JoltPhysics.js (npm `jolt-physics`), engine https://github.com/jrouwe/JoltPhysics.
- Pinned version: own `jolt-physics` 1.1.2 (`web/package.json`); candidate = the newest release found, which is the same 1.1.2
  (JoltPhysics.js release of 2026-11-21, built on Jolt C++ v5.7.0 of 2026-11-14 plus later commits).
- Environment: none needed (registry and release query, read of the installed package's type file). The package was installed from the
  existing lockfile in the throwaway worktree `.worktrees/029-eval-web` (removed at the end of the evaluation).

## Question

Own component: web cloth on `jolt-physics` 1.1.2 (`web/app/lib/scene/cloth/cloth-world.ts`).
Deciding measure (register): is a newer release available, and which features does it expose (vertex radius, skinning constraints,
double-sided faces, Cosserat rods). Threshold class S: same outputs within the tolerance of the measure and fewer own lines or special
cases removed; otherwise keep own.

## Method

- `npm view jolt-physics version time.modified versions` and `gh api repos/jrouwe/JoltPhysics.js/releases`, `.../commits`,
  `gh api repos/jrouwe/JoltPhysics/releases` for the newest releases and the changes since 1.1.2.
- Read the exposed names in the installed `web/node_modules/jolt-physics/dist/types.d.ts` (207 kB, generated from the package's IDL) and
  grepped the cloth code for which of them are used.
- The cloth report (`cloth-report-run.ts`, run through `tools/viewer_shot.py --cloth-report`) was not run on two versions because there is
  no second version to run it on.

## Results

| Item | Result |
|---|---|
| Latest `jolt-physics` on npm | 1.1.2 (published 2026-11-21); installed 1.1.2; no newer release, no unreleased commit on the default branch beyond a demo update |
| Releases since 1.0.1 | 1.1.0 (Jolt 5.6.0, hair system not exposed because it needs compute), 1.1.1 (`EstimateCollisionResponse`, removes `mDeterministicSimulation`), 1.1.2 (job system fix, `ConvexHullShape::GetTrianglesNext`, `HeightFieldShape::GetTrianglesNext`) |
| Jolt C++ 5.7.0 | 64-bit `ObjectLayer`, `ModifyShapes` overload, surface velocities in `EstimateCollisionResponse`, bug fixes; no soft body feature |
| Vertex radius | exposed: `SoftBodyCreationSettings.mVertexRadius`; used (`cloth-world.ts`, 0.003) |
| Skinning constraints | exposed: `mSkinnedConstraints`, `CalculateSkinnedConstraintNormals`, `SkinVertices`, `SetEnableSkinConstraints`, `SetSkinnedMaxDistanceMultiplier`; used |
| Double-sided faces | exposed: `SoftBodyCreationSettings.mFacesDoubleSided`; not used (garments are closed shells) |
| Cosserat-style rods | exposed in the type file as `SoftBodySharedSettingsRodStretchShear`, `SoftBodySharedSettingsRodBendTwist`, `mRodStretchShearConstraints`, `mRodBendTwistConstraints`, `GetRodRotation`, `CalculateRodProperties` (the word "Cosserat" does not occur); not used, meant for hair, ropes, cables; no rod use case in cloth |
| Other soft body terms | `EBendType` Distance and Dihedral, `ELRAType` (Euclidean and geodesic), compliance per vertex attribute; the code uses Distance bending and Euclidean LRA |
| Package size | wasm 2.0 MB (`jolt-physics.wasm.wasm`), wasm-compat JS 3.2 MB, unchanged |

Measured numbers beyond these facts do not exist: there is nothing to compare.

## Migration cost

None. Files to change: 0. Tests: 0. Dependencies added: 0. A later upgrade is a one-line version change, and 1.1.0 to 1.1.2 changed
no API the cloth code uses.

## Decision

KEEP OWN: no newer `jolt-physics` release exists (1.1.2 is the newest, from 2026-11-21), so there is nothing to upgrade or to measure
against the cloth report; the installed version already exposes and the cloth code already uses vertex radius and skinning constraints,
and the features it does not use (double-sided faces, rods) have no cloth use case now. Re-check when a release after 1.1.2 appears.

## Licence

MIT (`web/node_modules/jolt-physics/LICENSE`, "Copyright (c) 2022-2024 Jorrit Rouwe"). Nothing forbidden for our use; no cost; keep the
copyright notice with any distributed copy. The Jolt C++ engine is MIT as well.
