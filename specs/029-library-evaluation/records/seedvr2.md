# Evaluation record: seedvr2

## Candidate

- Source: https://github.com/numz/ComfyUI-SeedVR2_VideoUpscaler (stand-alone CLI `inference_cli.py` of the SeedVR2 one-step diffusion restorer, ByteDance
  SeedVR2 weights)
- Pinned commit: `f7362118d67db1045f4374428a0f5c814c7d0b7a` (clone at `data/work/eval/seedvr2/src`)
- Checkpoints: `seedvr2_ema_3b-Q4_K_M.gguf` sha256 `e665e3909de1a8c88a69c609bca9d43ff5a134647face2ce4497640cc3597f0e` (3B DiT, 4-bit GGUF, 1.99 GB; chosen to
  fit the 8 GB card), `ema_vae_fp16.safetensors` sha256 `20678548f420d98d26f11442d3528f8b8c94e57ee046ef93dbb7633da8612ca1`
- Environment: `data/work/eval/seedvr2/venv` (Python 3.12, `torch 2.11.0+cu128`, diffusers 0.43, gguf)
- Scripts (git-ignored): `data/work/eval/seedvr2/run_seedvr2.py` (wrapper that sets the allocator and prints peak GPU memory), `export_crops.py`, `sr_eval.py`,
  `lr_consistency.py`, `compare_img.py`

## Question

Own component: the far-crop texture of the player, `tools/veo_looks.py` / `tools/looks_eval.py`. Deciding measure (register, class M): colour deviation on
held-out frames (`tools/looks_eval.py`) at least 10 % lower, or equal with fewer own lines; invented edges or detail count against.

## Method

- Same crops and measure as `real-esrgan.md` and `basicvsr.md` (scene 705, held-out test blocks, training frames = every 4th training crop, texture builders
  unchanged, test frames original), but only players own-6 and own-9 (143 and 169 training crops, 312 in all): the two players on which the model was run.
  Opponent-7 and opponent-66 were not run.
- SeedVR2 3B (Q4_K_M), one frame at a time (`--batch_size 1`), `--resolution 320` (shortest edge 320 px, which is 4.0x to 4.1x for 77 to 80 px
  wide crops), DiT and VAE offloaded to the CPU between uses, DiT and VAE cache on, seed 42, no tiling and no block swap. The output size varies per crop;
  the surface positions `uv` are scaled by the per-crop ratio (`sr_eval.py` scale 0).
- The `own` baseline is computed in the same run for the same two players (own numbers differ from the four-player tables of the other records).
- Noise: about 1 % (see `real-esrgan.md`).
- Command: `PLAYERS=own-6,own-9 python data/work/eval/seedvr2/sr_eval.py seedvr2-3b-q4 0 data/work/eval/seedvr2/out`

## Results

Mean absolute colour deviation of the held-out frames from the texture, colour levels (lower is better), mean of the four groups, own-6 and own-9, all test
frames:

| Build | own | SeedVR2 3B Q4 | vs own |
|---|---|---|---|
| mean | 15.16 | 16.18 | +6.7 % |
| best 6 | 15.41 | 16.59 | +7.7 % |
| views 1 | 16.32 | 17.33 | +6.2 % |

- Per player (trunk, mean build): own-6 17.13 against 18.99 (+10.9 %), own-9 13.49 against 14.52 (+7.6 %). Every group is worse on both players (trunk +9 %,
  head +3 %, arms +6 %, legs +9 % on the mean build).
- Low-resolution consistency (output scaled back to the crop size): 31.1 dB mean, minimum 27.2 dB. The output is a repaint of the crop, not a sharper version.
- Texture sharpness figure: own 7.3, SeedVR2 7.0 (no sharper texture either).
- Visual review (`data/work/eval/seedvr2/compare_own-9_seedvr2-3b-q4.png`, crop and 4x on top, texture tiles below): the output is a photo-like person with
  a clear face, hair, an armband with a mark on it and a small mark on the shorts, darker and more saturated red than the video shows. The crop had a blur
  for a face and no readable marks. That is invented detail (face, armband mark, shorts mark), and it is the cause of the worse deviation: the colours
  are re-painted.
- Cost: 2.2 s per crop on the card; 320 s for 143 crops and 400 s for 169 crops (load shared). Peak GPU memory 2,398 and 3,279 MiB allocated, 6,810 and 7,622 MiB
  reserved (no tiling, no block swap, allocator in native mode). Fits the 8 GB card as run, but the reserved figure leaves almost no room for anything else.
  The 7B model and the 3B fp16 model were not tried.

## Migration cost

A generative restoration stage per crop in `tools/veo_looks.py` before texture sampling: a 4 GB model set (GGUF plus VAE), CUDA, a per-crop ratio for `uv`, the
runtime and licence of a ComfyUI-derived CLI (or the underlying SeedVR2 code with its own dependencies), and a place to keep the 4x crops. The own stage is
CPU numpy.

## Decision

KEEP OWN: the texture built from SeedVR2 crops has +6.2 to +7.7 % higher colour deviation on held-out frames than the own texture on both players run (needed: 10 % lower;
noise 1 %), the output is 31 dB consistent with the crop, and it invents a face and printed marks. Limits: two players of one scene (705), one seed, 3B Q4 weights
only; the 7B model could behave differently, but I did not test that, and the invented face and marks are what a generative restorer does at this input size.

## Licence

Apache-2.0 (`LICENSE` of the clone; the upstream SeedVR2 repository states Apache-2.0 too; the weights page was not re-read here). No action needed. Not a reason
for the decision above.
