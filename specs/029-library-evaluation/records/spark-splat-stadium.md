# Evaluation record: spark-splat-stadium

## Candidate

- Source: https://sparkjs.dev/ , https://github.com/sparkjsdev/spark (npm `@sparkjsdev/spark`).
- Pinned version: 2.4.0 (peer dependency `three >=0.180.0`); three 0.187.0 for the run, three 0.170.0 for the contrast run.
- Test splat: `penguin.spz` from https://sparkjs.dev/assets/splats/penguin.spz (2,520,338 bytes, 128,136 splats); a demo asset of the
  library, used for the test only and not kept in the repository.
- Environment: `data/work/eval/spark-splat-stadium/` (own `node_modules` with Spark and three 0.187.0, `three170/` with three 0.170.0,
  `page.html` the throwaway page, `probe.py` the Playwright driver). Browser: the Nix devShell's Chromium with Mesa software WebGL
  (no graphics card used).

## Question

Own component: `web/app/lib/scene/stadium.js` (turf, surroundings, backdrop panels). Deciding measure (register): feasibility next to
the stadium, threshold class F (it runs on our data and yields a result worth a follow-up feature, otherwise keep own or not runnable).

## Method

- `page.html` imports the real `stadium.js` (copied unchanged from `web/app/lib/scene/`), builds the stadium of scene
  `veo-szene-nah-ki` from its `meta.json`, adds Spark's `SparkRenderer` and a `SplatMesh` (the penguin, scaled to 1.6, standing on the
  pitch) and one ordinary three.js mesh (a red box behind it) to the same scene, and renders 60 frames with one `WebGLRenderer`.
- `probe.py` serves the page, runs it twice, once with each three version (import map), and saves an image and the page's step log.
- Commands (in the devShell): `.venv/bin/python data/work/eval/spark-splat-stadium/probe.py node_modules/three <out.png>` and the same
  with `three170/node_modules/three`.

## Results

| Run | three | Result |
|---|---|---|
| Spark 2.4.0 next to `buildStadium` | 0.187.0 | spark module, `stadium.js`, stadium, `SparkRenderer` and the 128,136 splats load without error; 60 frames render in software WebGL; the splat is depth-tested against the stadium meshes and the box (the box behind the penguin is hidden by it); image `data/work/eval/spark-splat-stadium/shot-r187.png` |
| Spark 2.4.0 | 0.170.0 (installed in the project) | fails at `new SparkRenderer`: `TypeError: THREE.Timer is not a constructor` (`THREE.Timer` exists from r179); the stadium itself builds, no splat is drawn |

Not measured: frame time (group B), splat quality on a splat of our own pitch (none exists: the recordings are one panorama camera per
game, which gives no multi-view capture to train a splat of the surroundings from).

## Migration cost

Dependencies added: 1 (`@sparkjsdev/spark`, 17 MB unpacked, `spark.module.min.js` 2.85 MB plus workers and a wasm sorter), plus the
three upgrade to at least 0.180 (record `three-r187`). Code: a `SparkRenderer` in the scene and `SplatMesh` objects, about 10 lines in a
scene builder; `stadium.js` unchanged. Tests: none needed for the feasibility.

## Decision

COMPLEMENT: Spark runs next to our stadium on three r187 and composes correctly with ordinary meshes (depth, one renderer), but only
from three 0.180 on, so it depends on adopting the three upgrade; a follow-up feature is worth it only if a splat of the real surroundings
can be captured, which the single-panorama recordings do not provide today.

## Licence

MIT (`@sparkjsdev/spark/LICENSE`, `package.json`). Nothing forbidden for our use; no cost. The demo splat is a sparkjs.dev asset with its
own terms and was not stored in the repository.
