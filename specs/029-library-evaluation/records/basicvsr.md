# Evaluation record: basicvsr

## Candidate

- Source: https://github.com/XPixelGroup/BasicSR (BasicSR, `basicsr/archs/basicvsr_arch.py`; BasicVSR, bidirectional recurrent video super-resolution
  with SPyNet optical flow), checkpoint `BasicVSR_REDS4` (x4)
- Pinned commit: `8d56e3a045f9fb3e1d8872f92ee4a4f07f886b0a` (clone at `data/work/eval/basicvsr/src`)
- Checkpoint: `BasicVSR_REDS4-543c8261.pth` sha256 `543c826113a9efdc971572320a9e259833fc230f843d94f7ef7270c92b5ea4dc` (from the Google Drive link of the
  BasicSR model zoo; the SPyNet weights are inside the checkpoint, the separate GitHub-release SPyNet file returned 404 and is not needed)
- Environment: `data/work/eval/basicvsr/venv` (Python 3.12, `torch 2.11.0+cu128`, BasicSR installed from the clone, opencv-python-headless)
- Scripts (git-ignored): `data/work/eval/basicvsr/run_vsr.py`; measure `data/work/eval/seedvr2/sr_eval.py` (shared by the three SR records), `lr_consistency.py`,
  `compare_img.py`

## Question

Own component: the far-crop texture of the player, `tools/veo_looks.py` / `tools/looks_eval.py` (texture mean, best-6 and single-view builds
from the video crops). Deciding measure (register, class M): colour deviation on held-out frames (`tools/looks_eval.py`) at least 10 % lower, or
equal with fewer own lines; invented edges or detail count against. BasicVSR is the one video model of the SR trio: it uses the neighbouring
frames, so it can add detail that really was in the video (as opposed to a single-frame model that repaints).

## Method

- Same crops, same players, same test frames and same texture builders as `real-esrgan.md`: scene 705, own-6, own-9, opponent-7, opponent-66,
  training frames = every 4th training crop (630 in all), held-out test frames = `looks_eval.is_test` blocks, deviation measured exactly as in
  `looks_eval.measure`; the training crops are replaced by 4x output and the surface positions `uv` scaled by 4.
- BasicVSR input: the consecutive training crops of the player (runs of consecutive frames, chunks of 25), padded at the bottom and right (edge
  replicate) to the largest crop of the chunk and cropped back afterwards, fp32. It therefore sees every training frame of the run, 4 times
  as many as the own baseline builds from (the own baseline uses only the every-4th subset): this favours BasicVSR. Only the 630 frames of the
  subset are written and used for the texture.
- Noise: about 0.2 levels (1 %) (the own trunk value changes from 20.43 to 20.62 when the training subset shifts by one frame). The three-way
  run has one set of shared coverage for all variants, so compare only within it (its own numbers: 20.46, 20.68, 21.46).
- Command: `python data/work/eval/seedvr2/sr_eval.py real-esrgan-x4plus 4 data/work/eval/seedvr2/out real-esrgan-general-x4v3 4 data/work/eval/seedvr2/out basicvsr 4 data/work/eval/seedvr2/out`

## Results

Mean absolute colour deviation of the held-out frames from the texture, colour levels (lower is better), mean of the four groups
(Trunk, Head, Arms, Legs) over 4 players, all test frames, same run:

| Build | own | BasicVSR | vs own | Real-ESRGAN x4plus | general-x4v3 |
|---|---|---|---|---|---|
| mean | 20.46 | 20.41 | -0.2 % | 20.54 (+0.4 %) | 20.62 (+0.8 %) |
| best 6 | 20.68 | 20.75 | +0.3 % | 21.00 (+1.5 %) | 21.22 (+2.6 %) |
| views 1 | 21.46 | 21.70 | +1.1 % | 21.62 (+0.7 %) | 21.86 (+1.9 %) |

- Group values of the mean build: own Trunk 19.84, Head 19.32, Arms 22.76, Legs 19.92; BasicVSR 19.79, 19.45, 22.56, 19.85 (all within 0.2, noise).
- Per player (trunk, mean build): own 16.43 / 13.25 / 25.54 / 24.13, BasicVSR 16.19 / 13.12 / 25.74 / 24.10 (own-6, own-9, opponent-7, opponent-66):
  differences of at most 0.25, mixed in sign.
- Texture sharpness figure (torso steepness): own 10.1, BasicVSR 12.5 (best 6: 13.9 against 16.6; views 1: 15.5 against 18.1), a sharper texture
  without a lower deviation.
- Low-resolution consistency (output scaled back to the crop size, PSNR against the crop): BasicVSR 43.0 dB mean (minimum 38.9 dB), against 31.0 dB for
  Real-ESRGAN. The output keeps the content of the crops: no repainting.
- Visual review (`data/work/eval/seedvr2/compare_own-9_basicvsr.png`, crop bicubic and 4x on top, texture tiles below): the 4x crop is
  crisper (line and boot edges), no invented marks, no digits or letters appear; the tiles are slightly sharper and noisier at the number
  patch. Invented detail: none seen; what is added is contrast at edges that the video does show.
- Cost: 630 crops in 91 s on the card (25-frame chunks, fp32, load shared); peak GPU memory 520 MiB allocated, 1,398 MiB reserved.

## Migration cost

A video-model call per player run in `tools/veo_looks.py` before the texture sampling: chunks of consecutive crops with equal padding (about 40
lines, including the bookkeeping of frames that are missing from a run), scale `uv` by 4, keep the 4x crops (about 2 MB each), CUDA in the
currently CPU-only texture stage, BasicSR as a dependency (or a vendored BasicVSR plus SPyNet, not counted) and a 25 MB checkpoint. Not
worth it without a measured gain.

## Decision

KEEP OWN: BasicVSR is faithful (43 dB consistent with the crops, no invented detail seen) and cleaner than Real-ESRGAN, but the held-out
colour deviation does not improve: -0.2 % (mean build), +0.3 % (best 6), +1.1 % (views 1) against the needed -10 % (noise 1 %), on all four
players. The texture is sharper (steepness 12.5 against 10.1) but the deviation measure, which counts what the video shows on other frames,
does not reward it. One scene only (705); scene 722 not collected, and a gain would have to show on both.

## Licence

BasicSR code: Apache-2.0 (`LICENSE.txt` of the clone). Some included third-party parts carry other licences (an NVIDIA source licence, non-commercial,
for its StyleGAN2 ops, not used by BasicVSR; see `LICENSE/` of the clone). The `BasicVSR_REDS4` checkpoint: no separate licence file found; it
belongs to the project's Apache-2.0 distribution as far as the README states. Not a reason for the decision above.
