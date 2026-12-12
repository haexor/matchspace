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
`onBeforeCompile` or `ShaderMaterial` need a change. Frame time on the card is measured in the section below (class R, frame-time condition of this row).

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
| Frame time on the NVIDIA card | 13.46 ms mean (35 windows, 7 runs) | 13.26 ms (25 windows, 5 runs), -1.5 %, see below |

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

## Frame time on the card

Class R condition for this row: frame time on the NVIDIA card not worse than +10 %.

Method:

- Card: RTX A2000 8 GB Laptop GPU, browser through PRIME offload (`--prime --headed --no-vsync`, Chromium 1248 through XWayland). The page
  reports its renderer string `ANGLE (NVIDIA Corporation, NVIDIA RTX A2000 8GB Laptop GPU/PCIe/SSE2, OpenGL 4.5.0)` in every run, so the
  measurement ran on the NVIDIA card, not on the Intel GPU.
- Builds (static `pnpm generate` output, served with `--build`): `fr-base` (three 0.170.0, as in main), `fr-r187` (three 0.187.0 with the
  `skin-light.ts` and `postfx.ts` changes of the record), `fr-r187nomsaa` (the same with `msaa: 0` in the `high` level, to separate the cost of
  the MSAA scene target from the AO pass), `fr-n8ao` (r187 plus `N8AOPass` instead of `RenderPass` + `GTAOPass`, `n8ao` 2.1.1, `postprocessing`
  6.39.6, intensity `aoIntensity * 3`, half resolution off at `quality=high`). Throwaway worktree, not merged.
- Scene `veo-szene-nah-ki`, `--player own-6 --mode follow --zoom 12 --no-ui`, 1280x800, `quality=high` (aoScale 1, msaa 4, smaa), default
  film look.
- Series 1 (own driver script built on the helpers of `tools/viewer_shot.py`, which prints only the median): one browser per run,
  6 windows of 5 s, the first dropped (loading and shader compilation, 310-410 ms), 5 kept, so every window is available for mean and spread;
  query `quality=high` (cloth and grain on). Interleaved base, r187, (r187nomsaa), n8ao per round, one lock hold per round.
- Series 2 (the tool itself, `tools/viewer_shot.py --frame-time --prime --headed --no-vsync --windows 5`, median of the 4 windows after the
  first): query `quality=high&film.grain=0&cloth=0`, 3 rounds of base, r187, r187nomsaa, n8ao.
- Machine state: the machine was released by the owner and the card was free: `nvidia-smi` showed 4 MiB used before and after every run,
  no foreign process (a llama-server that had held 5 GB earlier was gone); load average 1 at the start, 3 to 6 during the series
  (the other agents' CPU jobs; the frame time here is GPU-bound, mean GPU utilisation of the run 71-77 %). An earlier first attempt while the
  llama-server and other agents' jobs loaded the machine (load 25-90) gave 46-149 ms per window and was discarded
  (`data/work/eval/three-r187/frame-runs-first-attempt.jsonl`). Two runs ended with a timeout because two consecutive windows
  printed the same value and the tool waits for a change; they were dropped and not repeated (r187 has 5 runs instead of 7).
- Files: `data/work/eval/three-r187/frame-runs-batch1.jsonl`, `frame-runs.jsonl` (series 1, every window, load and `nvidia-smi` per run),
  `tool-runs.txt` (series 2), `fr-*.png` (the same frame from the four builds).

Series 1 (all kept windows, ms; sd is the spread of the windows; runs = browser sessions):

| Build | runs | windows | mean | sd | min-max | vs three 0.170.0 |
|---|---|---|---|---|---|---|
| three 0.170.0 (own) | 7 | 35 | 13.46 | 0.21 | 13.1-14.4 | - |
| three 0.187.0 | 5 | 25 | 13.26 | 0.15 | 13.0-13.6 | -1.5 % |
| three 0.187.0, `msaa: 0` (for N8AO record) | 3 | 15 | 12.57 | 0.07 | 12.5-12.7 | -6.6 % |

Series 2 (tool medians per run, 3 rounds): three 0.170.0 12.7, 12.9, 12.9 (mean 12.8); three 0.187.0 12.6, 12.6, 12.9 (mean 12.7, -1.0 %).

r187 is not slower; the difference of 1-1.5 % is about the size of the spread between runs (run medians 13.2-13.5 against 13.1-13.3), so
"equal" is the honest reading, not "faster". The upper bound of the register (+10 %, 14.8 ms) is far from every window of r187 (max 13.6 ms).
Both are above 60 fps with no cap (75 fps). Visually the four builds' same frame looks the same at a glance (`fr-base.png`,
`fr-r187.png`; the measured shading difference is in Results above).

## Decision

ADOPT: the upgrade costs one adapted shader patch and three typed API fixes with all 575 tests passing and a small, uniform shading
change (mean 0.3-0.5 of 255), the frame time on the NVIDIA card is unchanged (13.26 ms against 13.46 ms mean, -1.5 % with 5 and 7 runs,
spread 0.15-0.21 ms; the register limit is +10 %), and it unlocks Spark. The frame-time measurement does not change the verdict; it removes
the proviso of the earlier version (a slower frame time would have turned this into KEEP OWN, and it is not slower).

## Licence

MIT (`three/LICENSE`, "Copyright © 2010-2026 three.js authors"). Nothing forbidden for our use.
