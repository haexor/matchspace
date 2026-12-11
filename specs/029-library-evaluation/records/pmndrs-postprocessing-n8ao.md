# Evaluation record: pmndrs-postprocessing-n8ao

## Candidate

- Source: https://github.com/N8python/n8ao (npm `n8ao`) and https://github.com/pmndrs/postprocessing (npm `postprocessing`).
- Pinned versions: n8ao 2.1.1, postprocessing 6.39.6 (peer dependency of n8ao), on three 0.187.0 (record `three-r187`).
- Environment: throwaway worktree (branch `029-eval-web`, deleted after the evaluation); software WebGL (Mesa) in the Nix devShell's
  Chromium, no graphics card used. Source read from `data/work/eval/pmndrs/node_modules/`.

## Question

Own component: `web/app/lib/scene/postfx.ts` (RenderPass with MSAA target, `GTAOPass` with a visibility hook, `SMAAPass`, film passes on
three's `EffectComposer`). Deciding measure (register, group R): ambient occlusion and edge quality on the same images as
`three-r187`, and the number of lines replaced. Frame time is group B (needs the card), not measured.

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
| Frame time | not measured (group B) | not measured (group B) |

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

## Decision

KEEP OWN: N8AO swaps in cleanly for the AO half and gives stronger contact shading, but it removes our MSAA beauty pass (worse edges),
the AA half needs a rewrite of the whole composer, and it adds two dependencies for 20 deleted lines; provisional on visuals and tests
only, frame time is group B and still to be measured on the card (N8AO can be cheaper than GTAO, which could change the decision for
the AO part).

## Licence

- `n8ao`: `LICENSE` file is CC0 1.0 Universal, while the `license` field of its `package.json` says ISC; the two disagree, the file
  text was taken (public domain dedication, no restriction either way).
- `postprocessing`: Zlib (`LICENSE.md`, "Copyright © 2015 Raoul van Rüschen"). Nothing forbidden for our use.
