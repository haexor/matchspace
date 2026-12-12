# Evaluation record: gltf-transform

## Candidate

- Source: https://github.com/donmccurdy/glTF-Transform (npm `@gltf-transform/core`, `extensions`, `functions`, `cli`), https://github.com/zeux/meshoptimizer
  (`meshoptimizer` and the `gltfpack` tool), and for KTX2 the Khronos `ktx` tool (`toktx`).
- Pinned versions: @gltf-transform 4.5.1, meshoptimizer 1.3.0 (gltfpack 1.3.0), ktx-tools 4.4.2 (from the Nix package set), three 0.187.0 for the
  viewer check (record `three-r187`).
- Environment: `data/work/eval/gltf-transform/` (own `node_modules`, scripts `filter.mjs`, `topng.mjs`, `skins.mjs`, `run*.sh`, results in `sizes.txt`,
  `tex.txt`, images in `shots/`); the viewer check in the throwaway worktree (branch `029-eval-web`, deleted afterwards), software WebGL
  (Mesa), no graphics card used.

## Question

Own components: the shipped GLB figures `web/models/player/player.glb` and the five `template-*.glb` files (42.8 MB together), and the
scene texture atlases (`looks.png` 5.4 MB, `kit/own.png`). Deciding measure (register, group S): size before and after, and whether the
result still loads in the viewer.

## Method

- Six GLBs through four routes: (1) `gltf-transform meshopt` as the CLI default (quantizes positions and attributes); (2) `meshopt` in
  filter mode without quantization, webp textures kept (`filter.mjs`); (3) filter-mode meshopt plus KTX2 (ETC1S) textures, converted
  from the template's `EXT_texture_webp` through PNG first; (4) `gltfpack -cc`.
- Textures: `looks.png` and `kit/own.png` to ETC1S and UASTC KTX2 with `ktx create`, against lossless and q90 webp; quality as PSNR of the
  decoded level 0.
- Load check in the viewer (throwaway worktree, three 0.187.0): `KTX2Loader` plus `MeshoptDecoder` added to the GLB loading of
  `avatar.js` and `template.ts` (`web/app/lib/scene/gltf-loader.ts`, 34 lines, Basis transcoder 576 KB in `web/public/`), scene
  `veo-szene-nah-ki` at 3.2 s, same query and pixel comparison as record `three-r187` (noise floor 0.17 % of pixels above 8 levels).
  `--figure legacy` loads `player.glb`, the default loads the template figure.

## Results

File sizes in bytes (one figure and the sum of all six GLBs):

| Route | `player.glb` | `template-adult-female.glb` | five templates | six files |
|---|---|---|---|---|
| own (original) | 962,760 | 8,278,428 | 41,805,824 | 42,768,584 |
| 1 meshopt, quantized (CLI default) | 360,120 | 2,867,924 | not summed | 14,907,828 |
| 2 meshopt filter, webp kept | 494,272 | 4,899,796 | 24,795,072 (-40.7 %) | 25,289,344 (-40.9 %) |
| 3 meshopt filter plus KTX2 ETC1S | 487,488 | about 5.1 MB | about 25.7 MB | about 26.2 MB |
| 4 `gltfpack -cc` | 282,848 | not run | template-youth-14-male 2,109,192 | not summed |
| quantized meshopt plus KTX2 ETC1S | 353,340 | 3,102,476 | 15,545,524 | 15,898,864 |
| KTX2 ETC1S only (geometry untouched) | 952,240 | 8,506,908 | 42,772,796 | 43,725,036 |

(Route 3 file sizes are the sizes the tool wrote; the textures of the templates are only 0.88 MB of 8.4 MB in the original, so KTX2 does
not shrink the file, ETC1S is larger than webp: 0.88 MB becomes 1.06 MB. The size of the geometry and the morph targets, about 7.5 MB per
template, is what meshopt removes.) GPU texture memory, estimated by `gltf-transform inspect`: `player.glb` 7.3 MB to 0.9 MB, one
template 75.5 MB to 12.6 MB with KTX2.

Texture atlases:

| File | original PNG | ETC1S KTX2 | UASTC KTX2 | webp lossless | webp q90 |
|---|---|---|---|---|---|
| `looks.png` (4096x1536) | 5,379,869 | 581,444 (34.17 dB) | 4,405,355 (49.07 dB) | 3,560,624 | 509,668 (39.33 dB) |
| `kit/own.png` | 1,316,997 | 94,421 | 1,089,469 | 940,346 | 59,874 |

Viewer load check, with the interleaving fix below (`data/work/eval/gltf-transform/shots/`):

| Variant | Result |
|---|---|
| 2 meshopt filter, webp kept, template figure | loads; 90.6 % of pixels identical to the original on three 0.187.0, 0.18 % above 8 levels, mean difference 0.099 of 255: the noise floor |
| KTX2 textures, legacy figure (`player.glb`) | loads; 91.9 % identical, mean 0.09: the noise floor |
| KTX2 textures, template figure | does not load: `template.ts` copies texture images into a 2D canvas (`drawImage`), which a compressed texture cannot be; the viewer logs "template figure not loaded, the previous figure is used instead" and shows the legacy figure |
| 1 quantized (default CLI) | does not load: the body model fails with `TypeError: Cannot read properties of null (reading 'x')` (code reading positions), the viewer logs "the body model or the looks could not be loaded" and shows the procedural capsule figure (the legacy shot is 83.2 % identical, mean difference 5.7, to the original) |
| 4 gltfpack | not tried in the viewer: it drops the custom vertex attributes `_MAXDIST` and `_COVERED` that the cloth code needs (warnings printed by the tool) |

Findings behind the failures:

- gltf-transform writes interleaved vertex buffers (stride 52) where our files have none; three then returns `InterleavedBufferAttribute`, and
  project code that reads `attribute.array` per vertex (garment cuts) throws `RangeError: offset is out of bounds`. A `deinterleave()` step
  after loading (included in the 34 lines) fixes it.
- `quantize()` (part of the CLI default `meshopt`) turns positions into normalized int16 with a node scale and duplicates the single skin per
  mesh (1 to 5 for the player, 1 to 17 for a template).
- The attempts that failed in the viewer: route 1 (quantized), route 3 without the interleaving fix, KTX2 on the template, gltfpack; the working
  route is 2.

## Migration cost

- Files: `web/app/lib/scene/gltf-loader.ts` (new, 34 lines: `MeshoptDecoder`, `KTX2Loader`, `deinterleave()`), `avatar.js` and `template.ts`
  (5 lines each to use it): 59 added lines in 5 files, the Basis transcoder (576 KB) only if KTX2 is used. A build step to produce the files
  (a 10-line script, `filter.mjs`) is needed for the six GLBs and whoever builds them (`web/models/player/build.py` writes them today).
- Tests: none exist for the loading; the viewer shots above are the check. KTX2 for the template additionally needs `template.ts` to
  stop drawing texture images into a canvas (not attempted).
- Dependencies added: runtime 0 (`MeshoptDecoder` and `KTX2Loader` come with three); build tool: `@gltf-transform/core`, `extensions`,
  `meshoptimizer` (devDependencies) and `ktx` for KTX2.

## Decision

KEEP OWN: meshopt in filter mode cuts the six figure files from 42.77 MB to 25.29 MB (-40.9 %), but class S requires equivalent output
with fewer own lines or removed special cases. The working route adds 59 lines across five files and a build step, so it does not meet
the registered rule. Reassess if a size-saving criterion is approved before a future evaluation; the default quantizing route, gltfpack
and KTX2 on the template do not load without further code changes, and KTX2 gives no file saving (webp is smaller), only GPU memory
(75.5 to 12.6 MB per template, estimated).

## Licence

- @gltf-transform: MIT (`LICENSE`, Don McCurdy).
- meshoptimizer and gltfpack: MIT (`LICENSE.md`, Arseny Kapoulkine).
- ktx tools (KTX-Software 4.4.2): Apache-2.0 (Nix package metadata).
