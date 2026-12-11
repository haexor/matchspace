# Evaluation record: three-r187

## Candidate

- Source: https://github.com/mrdoob/three.js (npm `three`, `@types/three`).
- Pinned version: three 0.187.0 and @types/three 0.187.0 (installed in the project: 0.170.0 for both).
- Environment: throwaway worktree (branch `029-eval-web`, deleted after the evaluation) with the two dependency lines changed and
  `pnpm install`; all images from the Nix devShell's Chromium with Mesa software WebGL (no graphics card used). Viewer build copies and
  images are kept under `data/work/eval/builds/` and `data/work/eval/three-r187/`.

## Question

Own component: the web viewer on three 0.170.0 (`web/app/lib/scene/`, including the `onBeforeCompile` shader patches). Deciding
measure (register, group R): do the viewer tests pass, which visible changes appear on fixed scene times, and how many files with
`onBeforeCompile` or `ShaderMaterial` need a change. Frame time is group B (needs the card) and was not measured.

## Method

- Baseline on 0.170.0: `pnpm test` (vitest), `pnpm typecheck`, `pnpm lint`, `pnpm generate`.
- Upgrade both packages to 0.187.0, repeat the four steps, fix what breaks.
- Images with `tools/viewer_shot.py` at 640x400, `--no-ui --zoom 12 --player own-6 --mode follow`, query
  `quality=high&film.grain=0&cloth=0` (film grain reseeds on every render and the cloth simulation is time dependent, so both are
  off for a pixel comparison), scene `veo-szene-nah-ki` at 3.2 s and scene `veo-szene-722` at 8.0 s, the same build routine for both
  versions. "Changed" below is the largest channel difference per pixel, in levels of 255.
- Noise floor: the baseline rendered twice, compared with itself.

## Results

| Measure | three 0.170.0 (own) | three 0.187.0 (candidate) |
|---|---|---|
| Tests (vitest) | 98 files, 575 passed | 575 passed after one fix (3 failed before: text of a three shader chunk changed); one cloth-worker test timed out once under machine load and passes alone in 0.6 s |
| Typecheck | passes | passes after 3 API fixes (below) |
| Lint | passes | passes |
| Static generation | passes (14 s) | passes |
| Frame time | not measured (group B) | not measured (group B) |

Files containing `onBeforeCompile`, `ShaderMaterial` or `ShaderChunk`: 11 (`collar.js`, `lighting.ts`, `avatar.js`, `creases.ts`,
`cloth/cloth-material.ts`, `id-pass.ts`, `garments.js`, `skin-light.ts`, `stadium.js`, `sky-light.ts`, `template.ts`). Needing a change:
1 (`skin-light.ts`, with its test). All 12 `#include <...>` chunk names the patches use still exist in r187.

What r187 broke, and the fix:

- `skin-light.ts` replaces one line of the physical-lighting chunk by text match; r187 changed that line to
  `reflectedLight.directDiffuse += irradiance * diffuseBRDF * ( 1.0 - F );` (energy conserving diffuse). The match string, the
  replacement line and the transmission term (now `material.diffuseContribution`) were adapted: 6 lines plus 2 in the test.
- `postfx.ts`: `GTAOPass` no longer has a public `overrideVisibility`; a private `_overrideVisibility` with a cache array replaces it
  (hook rewritten, about 8 lines), `SMAAPass` takes no constructor arguments, `setSize` needed a type cast. 14 changed lines in total.
- `PCFSoftShadowMap` is removed (console warning, falls back to `PCFShadowMap`); still set in `web/app/composables/useThreeStage.ts` and not changed in the evaluation.

Visual difference (same scene, same time, grain and cloth off):

| Pair | identical pixels | changed by more than 2 levels | more than 8 | more than 24 | mean absolute difference (0-255) |
|---|---|---|---|---|---|
| noise floor, baseline twice, scene nah | 91.9 % | 1.1 % | 0.17 % | 0.04 % | 0.09 |
| noise floor, baseline twice, scene 722 | 96.1 % | 0.31 % | 0.05 % | 0.01 % | 0.03 |
| 0.170.0 vs 0.187.0, scene nah | 55.3 % | 6.75 % | 1.44 % | 0.08 % | 0.47 |
| 0.170.0 vs 0.187.0, scene 722 | 52.9 % | 3.5 % | 0.59 % | 0.03 % | 0.33 |

Described: the picture is slightly brighter and a little less contrasty on skin and fabric (jersey green 37.8/112.5/69.4 becomes
40.5/113.4/71.1 in mean colour), which is the new `( 1.0 - F )` factor on direct diffuse light; no geometry, shadow, outline or
shader error changes were visible (side-by-side and difference images: `data/work/eval/three-r187/diff-base-r187-nah.png`,
`diff-base-r187-722.png`, `base1-*`/`r187-*` pairs). Changes above 24 levels are under 0.1 % of the pixels, at edges.

## Migration cost

- Files changed: 3 source files (`web/app/lib/scene/skin-light.ts`, its test, `web/app/lib/scene/postfx.ts`) plus `package.json` and
  the lockfile; 34 insertions and 32 deletions in 5 files.
- Tests: 575 existing tests pass; no new tests needed.
- Dependencies added: 0 (two versions raised). Not part of this cost: the pnpm peer warning of eslint 9 against plugins that want 10
  exists before the upgrade.
- Enables: Spark (record `spark-splat-stadium`) needs three 0.180 or newer.

## Decision

ADOPT: the upgrade costs one adapted shader patch and three typed API fixes with all 575 tests passing and a small, uniform shading
change (mean 0.3-0.5 of 255), and it unlocks Spark; provisional, because frame time is group B and still to be measured on the card
before the upgrade is merged (a slower frame time would turn this into KEEP OWN).

## Licence

MIT (`three/LICENSE`, "Copyright © 2010-2026 three.js authors"). Nothing forbidden for our use.
