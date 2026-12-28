# Implementation Plan

Three pull requests, one after the other: the controls (FR-001 to FR-003), the viewer as a package (FR-004), the service (FR-005).

## Constitution Check

- III: the hidden figure is only the one looked through; nothing else is removed.
- VIII: texts through i18n. X: names and trail are switches of their own.

## Reuse

- Reused: `createBallTrail`, `numberSprite`, `keyAction`, `TransportBar`, `offeredCameraModes`.
- Extended: `photoreal-scene.ts` (cameras, click, marks), `crowd.ts` (one figure can be hidden), `options.ts`.
- New: `splat/eyes.ts` (the first-person rig of the match viewer needs a track with posed skeletons), `splat/pick.ts`.

## UI Building Blocks

- Reused: `TransportBar` with its slot, `ShadcnSwitch`, `ShadcnLabel`. Nothing new.
