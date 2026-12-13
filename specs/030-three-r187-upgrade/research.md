# Research: Three r187 Upgrade

## R1. What changes when three moves to r187

Decision: use the 029 findings as the work list; no further exploration needed before coding.
Rationale: `specs/029-library-evaluation/records/three-r187.md` already lists the breakages and fixes: the physical-lighting line (energy-conserving diffuse with `( 1.0 - F )`, transmission now
`material.diffuseContribution`), `GTAOPass` internals (private `_overrideVisibility`), `SMAAPass` without constructor arguments, `setSize` typing, and `PCFSoftShadowMap` removed. The ten other files with custom
shader code and all twelve `#include` chunk names still match.
Alternatives considered: a stepwise upgrade through intermediate releases (rejected: the measured end point is r187 and the intermediate steps add work without information).

## R2. The soft-shadow replacement

Decision: choose the replacement for `PCFSoftShadowMap` (used only by the match viewer through the default in `useThreeStage.ts`; squad, player and compare already pass `PCFShadowMap`) in the first coding step
by reading the r187 shadow source in the installed package, then let the owner judge old against new blind. Candidates: r187's `PCFShadowMap` (what the removed constant falls back to) and `VSMShadowMap`.
Rationale: what the fallback looks like in r187 is not known without reading the source; the owner's blind verdict decides, not a guess.
Alternatives considered: keep the removed constant (rejected: it warns and silently falls back).

Source read (three 0.187.0, `renderers/webgl/WebGLShadowMap.js`, `shaders/ShaderChunk/shadowmap_pars_fragment.glsl.js`): `PCFSoftShadowMap` is deprecated since r186; the shadow map sets the type to `PCFShadowMap` with a warning.
`PCFShadowMap` now compares in hardware (depth texture with compare function, linear filter) and takes 5 samples on a Vogel disk whose radius is `shadow.radius` texels (default 1), rotated per pixel by interleaved gradient noise
(static per pixel, not per frame). `VSMShadowMap` is a variance map without a noise pattern, but needs every receiver to cast and can bleed light. The project sets no `shadow.radius`, so the match viewer's shadows move from the old
soft filter to this one; squad, player and compare already used `PCFShadowMap` and change with the version as well.
Decision for the first build: `PCFShadowMap` (the same as the fallback the 029 measurement used and the same as three of the four stages already pass). The owner's blind verdict on shadow pairs decides whether it stays;
if the old shadow edge is preferred, the global re-tune candidates are a larger `shadow.radius` on the sun and `VSMShadowMap`.

## R3. How the blind comparison is built

Decision: a local tool, `tools/blind_compare.py`, takes a manifest of pairs (old file, new file, change name, kind) and writes: neutral numbered files (`p01-a.png`, `p01-b.png`, clips as `.mp4`) re-encoded so
that no metadata remains, a single self-contained `index.html` (keyboard: 1 = A better, 2 = B better, 0 = no difference, optional note, progress shown, verdicts kept in the browser and exported as `verdicts.json`),
and `key.json` outside the served folder. Side assignment uses a seeded random draw (seed stored in the key). Control pairs are two separate renders of the same old build. `reveal` joins the verdicts with the key and, only then,
the measured numbers.
Rationale: no new dependency, no server, nothing leaves the machine, works offline; a static page is enough for about 30 judgements.
Alternatives considered: a Nuxt page in the viewer (rejected: adds app UI, i18n and design obligations for a one-off review, and the viewer build itself is the thing under test); extending `photo_ai_bench.py` (rejected: unrelated tool, does not hide sources).

## R4. Which changes go into the blind set

Decision: pairs for the full picture (old against new, two scenes), the skin and fabric lighting (close crops of skin, jersey, shorts), shadows (close player shadow on the pitch), edges and ambient occlusion (distance
shot), plus short clips for shadows and edges, plus a few more pairs that a pixel difference map flags above the 24-level threshold. Two controls (old against a second render of old).
Rationale: spec User Story 2 asks for every visible change; the difference map finds the ones a human guess would miss.
Alternatives considered: only the lighting change (rejected: the owner wants to judge all changes).

## R5. Frame time

Decision: reuse the 029 method: interleaved old and new, `--prime --headed --no-vsync --windows 5`, three rounds, machine free, first window dropped.
Rationale: 029 showed this gives a spread of about 0.2 ms; a +10 % threshold is far outside it.

## R6. Where the numbers come from, and when they are shown

Decision: fidelity colour difference (`fidelity_report.py --against baseline`), changed-pixel shares, console warnings and frame time are collected before the owner judges but are written only to a file the assistant does not
read aloud or summarise until `reveal` has run. They are never placed next to a pair in the blind page.
Rationale: FR-013 and SC-007.
