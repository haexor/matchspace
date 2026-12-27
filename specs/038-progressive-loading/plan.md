# Implementation Plan: Load photorealistic scenes while playing

**Spec**: [spec.md](spec.md) | **Date**: 2026-12-27

## Approach

`PLAYER.bin` holds the detail levels one after another (offsets in `PLAYER.json`) and `PLAYER.bones` holds frames of one size.
Both can be read in parts without a new format. The viewer starts with the levels from the third on (about 0.9 MB per figure)
and a first block of frames, and fetches the rest when it is wanted.

Scenes are about 12 s today, so one block is most of a scene; the block mechanism matters for whole matches.

## Constitution Check

- III (nothing disappears): a missing level draws the finest present one; missing movement stops the clock, nothing is hidden.
- VII: the data of the figures is not changed.
- VIII: code in English, new texts through i18n.
- X: no effect is added.

## Reuse

- Reused: `readFile` (retries), `chooseLevel`, `createCrowd`, `createFigure`, the sort worker.
- Extended: `readFile` (request headers), `files.ts` (read parts), `figure.ts` and `crowd.ts` (levels arrive later),
  `sort-worker.ts` (one level can be added), `photoreal-scene.ts` (the clock waits).
- New: `lib/scene/splat/stream.ts`, the fetching and keeping of parts; no existing loader fetches parts of files.

## UI Building Blocks

- Reused: `StageBar` for the note that movement is still loading. Nothing extended or new.
