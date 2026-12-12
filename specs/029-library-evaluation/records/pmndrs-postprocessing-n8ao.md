# Evaluation record: pmndrs-postprocessing-n8ao

## Candidate

- Source: https://github.com/N8python/n8ao (npm `n8ao`) and https://github.com/pmndrs/postprocessing (npm `postprocessing`).
- Pinned versions: n8ao 2.1.1, postprocessing 6.39.6 (peer dependency of n8ao), on three 0.187.0 (record `three-r187`).
- Environment: throwaway worktree (branch `029-eval-web`, deleted after the evaluation); software WebGL (Mesa) in the Nix devShell's
  Chromium, no graphics card used. Source read from `data/work/eval/pmndrs/node_modules/`.

## Question

Own component: `web/app/lib/scene/postfx.ts` (RenderPass with MSAA target, `GTAOPass` with a visibility hook, `SMAAPass`, film passes on
three's `EffectComposer`). Deciding measure (register, group R): ambient occlusion and edge quality on the same images as
`three-r187`, and the number of lines replaced. Frame time on the card is measured in the section below (class R, frame-time condition of this row).

## Method

- Branch of the throwaway worktree on top of the three 0.187.0 upgrade: with ambient occlusion on, drop our `RenderPass` and
  `GTAOPass` and insert `N8AOPass` (works inside three's own `EffectComposer`: it renders the beauty pass itself into a single-sampled
  half-float target); `configuration.gammaCorrection = false` because `OutputPass` follows. Parameters mapped from our options:
  `aoRadius`, `distanceFalloff = 1`, `intensity = aoIntensity * 3` (a guess to land near our strength, not tuned), half resolution
  when `aoScale < 1`.
- The edge part (pmndrs `SMAAEffect`) was examined and not attempted: pmndrs effects run in pmndrs' own `EffectComposer`, so using
  them means replacing three's composer and rewriting `createFilmPasses` (about 55 lines in `postfx.ts`) plus the softness, grain and
  vignette shaders in `camera-look.ts`, the `BokehPass` and the `UnrealBloomPass` of the film look. That is a rewrite of the whole
  pipeline, not a replacement of the AO and AA part.
- Same images and comparison as record `three-r187` (640x400, `quality=high&film.grain=0&cloth=0`, scenes `veo-szene-nah-ki` at 3.2 s
  and `veo-szene-722` at 8.0 s). Pairs: own on r187 against N8AO on r187, and the original three 0.170.0 baseline against N8AO.
- Checks on the branch: `pnpm test`, `pnpm typecheck`, `pnpm lint`.

## Results

| Measure | own (GTAO + MSAA render + SMAA) | candidate (N8AO in three's composer) |
|---|---|---|
| Tests, typecheck, lint | pass | pass (575 tests) |
| Lines in `postfx.ts` | baseline | 20 deleted, 10 added, plus a 25-line type declaration file `web/app/types/n8ao.d.ts` (the package ships none for its default export); `occludes()` and the visibility hook become unused |
| Edge quality | MSAA render target then SMAA | worse: N8AO renders without MSAA, SMAA alone leaves visible stair-steps on shirt and leg outlines |
| Contact shading | GTAO, subtle | stronger and wider darkening around feet and between players, darker body contrast |
| Frame time on the NVIDIA card | 13.46 ms (r187: 13.26 ms) | 10.30 ms, -23.5 % (series 2: -15 %), see below |

Visual difference (same method as `three-r187`; noise floor of the baseline against itself: 0.17 % above 8 levels, mean 0.09 / 0.03):

| Pair | identical | more than 2 levels | more than 8 | more than 24 | mean abs diff (0-255) |
|---|---|---|---|---|---|
| r187 against N8AO, scene nah | 76.8 % | 9.5 % | 4.2 % | 1.3 % | 0.99 |
| r187 against N8AO, scene 722 | 85.9 % | 5.1 % | 2.1 % | 0.58 % | 0.46 |
| 0.170.0 baseline against N8AO, scene nah | 49.0 % | 11.3 % | 4.7 % | 1.4 % | 1.17 |
| 0.170.0 baseline against N8AO, scene 722 | 48.6 % | 6.8 % | 2.3 % | 0.6 % | 0.66 |

Described: the differences concentrate on the players' lower bodies and the ground around them (stronger occlusion) and on edges
(more aliasing); hair and faces look the same. Images: `data/work/eval/pmndrs-postprocessing-n8ao/` (`n8ao-*-own6.png`, difference
images `diff-r187-n8ao-*.png`, `diff-base-n8ao-*.png`, and the crop `crop-base-r187-n8ao-nah.png` with own, r187 and N8AO side by
side). The AO strength was a first guess and not tuned, so "stronger" is a statement about this setting, not about the library's limit.

## Migration cost

- Files: `web/app/lib/scene/postfx.ts` (30 lines changed) and the new type file; the AA half is a pipeline rewrite (about 55 lines of
  film passes plus `camera-look.ts` shaders) and was not done.
- Tests: existing ones pass; the AO-specific code has no test.
- Dependencies added: 2 (`n8ao` 299 KB of distribution, 1.1 MB unpacked; `postprocessing` 2.7 MB unpacked).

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

Series 1 (all kept windows, ms):

| Build | runs | windows | mean | sd | min-max | vs three 0.170.0 own |
|---|---|---|---|---|---|---|
| own, three 0.170.0 (GTAO, MSAA 4, SMAA) | 7 | 35 | 13.46 | 0.21 | 13.1-14.4 | - |
| own on three 0.187.0 | 5 | 25 | 13.26 | 0.15 | 13.0-13.6 | -1.5 % |
| own on r187, MSAA off | 3 | 15 | 12.57 | 0.07 | 12.5-12.7 | -6.6 % |
| N8AO on r187 (no MSAA target) | 7 | 35 | 10.30 | 0.34 | 9.8-11.3 | -23.5 % |

Series 2 (tool medians, 3 rounds, cloth and grain off): own 12.7, 12.9, 12.9 (mean 12.8); N8AO 10.6, 11.2, 10.9 (mean 10.9, -15 %);
own on r187 with MSAA off 12.1, 12.4, 12.2 (mean 12.2).

N8AO is clearly faster, outside the noise in both series (every N8AO window is below every own window). Where the gain comes from: about
7 % is the missing MSAA scene target (own on r187 with MSAA off against with MSAA); the remaining 18 % (10.3 against 12.6 ms) is the AO
pass itself (N8AO's depth-based AO, 16 samples and 8 denoise taps, against GTAO with 16 samples). The 24 % is therefore partly the
price of the edge quality: N8AO cannot use the MSAA target, and SMAA alone leaves the stair-steps seen in Results. The same
frame from the four builds is in `fr-base.png`, `fr-r187nomsaa.png`, `fr-n8ao.png`: the N8AO frame shows the stronger contact shading
under the feet and between the players and a light halo along the white line; the AO strength was not tuned. N8AO has an
`accumulate` option for still cameras, not used here (the camera follows a player).

## Decision

KEEP OWN: the frame-time measurement does not change the verdict. N8AO passes the frame-time condition easily (10.30 ms against 13.46 ms,
-23.5 % in series 1, -15 % in series 2, every window faster than every own window), but about 7 points of that come from dropping the MSAA
scene target, which is what makes the edges worse (stair-steps on shirt and leg outlines), the AO half alone is 18 % faster than GTAO
(10.3 against 12.6 ms with MSAA off in both), the AO is stronger and was not tuned, the AA half would need a rewrite of the whole composer
(about 55 lines plus the shaders in `camera-look.ts`), and two dependencies are added for 20 deleted lines. Our own pipeline already runs
at 75 fps without a cap on the card, so the saved 3 ms buys nothing visible on this machine. If a slower device ever needs the budget,
N8AO for the AO half (with tuned strength and a replacement for the MSAA edges) is the lever with a measured size: about 2.3 ms at 1280x800.

## Licence

- `n8ao`: `LICENSE` file is CC0 1.0 Universal, while the `license` field of its `package.json` says ISC; the two disagree, the file
  text was taken (public domain dedication, no restriction either way).
- `postprocessing`: Zlib (`LICENSE.md`, "Copyright © 2015 Raoul van Rüschen"). Nothing forbidden for our use.
