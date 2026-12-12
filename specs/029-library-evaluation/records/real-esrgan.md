# Evaluation record: real-esrgan

## Candidate

- Source: https://github.com/xinntao/Real-ESRGAN (blind image super-resolution, trained on synthetic degradations)
- Pinned commit: `a4abfb2979a7bbff3f69f58f58ae324608821e27` (clone at `data/work/eval/real-esrgan/src`); runs on BasicSR commit
  `8d56e3a045f9fb3e1d8872f92ee4a4f07f886b0a` (`basicsr 1.4.2`, installed `--no-deps` from the clone into the same environment)
- Checkpoints (GitHub releases): `RealESRGAN_x4plus.pth` sha256 `4fa0d38905f75ac06eb49a7951b426670021be3018265fd191d2125df9d682f1` (67 MB, RRDBNet,
  23 blocks) and `realesr-general-x4v3.pth` sha256 `8dc7edb9ac80ccdc30c3a5dca6616509367f05fbc184ad95b731f05bece96292` (4.9 MB, SRVGGNetCompact)
- Environment: `data/work/eval/real-esrgan/venv` (Python 3.12, `torch 2.11.0+cu128`, opencv-python-headless, numpy). Runs fit the card easily.
- Scripts (git-ignored): `data/work/eval/real-esrgan/run_sr.py`; measure `data/work/eval/seedvr2/sr_eval.py` (shared by the three SR records:
  `seedvr2`, `real-esrgan`, `basicvsr`), `export_crops.py`, `lr_consistency.py`, `compare_img.py`

## Question

Own component: the far-crop texture of the player, `tools/veo_looks.py` / `tools/looks_eval.py` (texture mean, best-6 and single-view builds
from the video crops). Deciding measure (register, class M): colour deviation on held-out frames (`tools/looks_eval.py`) at least 10 % lower, or
equal with fewer own lines; invented edges or detail count against.

## Method

- Crops: scene 705 (panorama, far players, 63 to 100 px wide crops with 24 px padding), `tools/looks_eval.py collect` with the scene video,
  detections, own camera `camera-eigen.json` and background; players own-6, own-9, opponent-7, opponent-66 (all four far players of the
  panorama). 4,079 crops were collected for 6 players; for the comparison the four players above, test frames = the held-out blocks of
  `looks_eval.is_test`, training frames = every 4th training crop (143 to 169 per player, 630 in all) so that the three SR candidates run on
  the same inputs.
- Own: the looks_eval texture builders, unchanged, on the original crops: `mean (so far)`, `best 6 per spot`, `views: 1 frame each`.
- Candidate: the same builders on the training crops replaced by the 4x super-resolved crop (the surface sample positions `uv` scaled by 4;
  bilinear sampling of the larger image). The held-out test frames stay original and are aligned and compared exactly as in `looks_eval.measure`
  (`align`, `error`, `sharpness`). So detail that is not in the video but made up by the network raises the deviation.
- Real-ESRGAN `x4plus` and `general-x4v3`, fp16, whole crop (no tiles), on the card under the lock.
- Noise: the own value of one group (kit, trunk) changes from 20.43 to 20.62 when the training subset shifts by one frame (every 4th starting at
  offset 0, 1, 2: 20.57, 20.43, 20.62), so a difference of about 0.2 levels (1 %) is noise. The three-way run has one set of shared coverage
  for all variants, which is why its own numbers differ slightly from a run of own alone.
- Command: `python data/work/eval/seedvr2/sr_eval.py real-esrgan-x4plus 4 data/work/eval/seedvr2/out real-esrgan-general-x4v3 4 data/work/eval/seedvr2/out`

## Results

Mean absolute colour deviation of the held-out test frames from the texture, colour levels (lower is better), mean over 4 players, all test frames:

| Build | variant | Trunk | Head | Arms | Legs | mean of 4 | vs own |
|---|---|---|---|---|---|---|---|
| mean | own | 19.93 | 19.35 | 22.82 | 19.95 | 20.51 | - |
| mean | x4plus | 20.05 | 19.84 | 22.70 | 19.80 | 20.60 | +0.4 % |
| mean | general-x4v3 | 20.02 | 20.17 | 22.91 | 19.60 | 20.68 | +0.8 % |
| best 6 | own | 20.02 | 20.05 | 22.83 | 20.04 | 20.74 | - |
| best 6 | x4plus | 20.47 | 20.90 | 22.89 | 19.98 | 21.06 | +1.5 % |
| best 6 | general-x4v3 | 20.58 | 21.27 | 23.26 | 19.98 | 21.27 | +2.6 % |
| views 1 | own | 20.83 | 20.89 | 23.54 | 20.80 | 21.52 | - |
| views 1 | x4plus | 21.03 | 21.87 | 23.29 | 20.49 | 21.67 | +0.7 % |
| views 1 | general-x4v3 | 21.11 | 22.40 | 23.73 | 20.41 | 21.91 | +1.8 % |

- Sharpness figure of the texture (torso steepness): own mean 10.1, x4plus 11.3, general 12.4; best 6: 13.9, 14.5, 15.6. The texture is a bit
  steeper, the deviation to what the video shows is not lower: that is the signature of detail that is not in the video.
- Low-resolution consistency (output scaled back to the crop size, PSNR against the crop): x4plus 30.98 dB, general-x4v3 30.85 dB on 630 crops.
  An output that kept the crop's content would be above 40 dB; 31 dB means the network repaints the crop (colours, edges).
- Per player (mean build, trunk): own 16.6 / 13.3 / 25.6 / 24.2 (own-6, own-9, opponent-7, opponent-66), x4plus 16.8 / 13.2 / 25.9 / 24.3: the
  differences are inside the 0.2 to 0.3 noise on every player; no player gains more than 0.3 levels.
- Visual (side-by-side of a crop and the texture tiles, `data/work/eval/seedvr2/compare_own-9_real-esrgan-x4plus_real-esrgan-general-x4v3.png`):
  the super-resolved crop is crisp (pitch lines, boot outline) but painterly; boots and socks pick up cleaner edges, small marks (a number,
  an armband) stay blobs; no letters or digits invented on the shirt. Invented detail is smoothness and sharp outlines, not new marks. The
  texture tiles built from them look the same as the own tiles at tile resolution: the limit is the 85 to 140 px player and the tile sampling,
  not the crop sharpness.
- Cost: 630 crops in 127 s (x4plus, load shared) and 11.5 s (general-x4v3); peak GPU memory 186 MiB allocated, 662 MiB reserved (x4plus).

## Migration cost

One model call per crop in `tools/veo_looks.py` before the texture sampling: scale the surface positions by 4, keep the 4x crops in memory
(16 times the pixels of the crop; about 2 MB per far crop) or on disk. New dependencies: `torch` with CUDA in the texture stage (the stage
is CPU numpy today), `basicsr` and `realesrgan` (or a 100-line vendored RRDBNet), 67 MB of weights; about 30 lines of integration. Not worth it
without a measured gain.

## Decision

KEEP OWN: the texture built from Real-ESRGAN crops has 0.4 to 2.6 % higher colour deviation on held-out frames than the own texture (needed:
10 % lower; noise 1 %), on all three builds and on every player, while the output is only 31 dB consistent with the crop it came from. Both
weights tried; no gain reaches the threshold on any of the four players (one scene only, 705; scene 722 was not collected because a gain is required on both).

## Licence

BSD 3-Clause (`LICENSE` in the repository, Copyright 2021 Xintao Wang). The weights are published in the repository's releases without a
separate licence text; they are covered by the repository licence (the README states nothing else). Commercial use allowed with the notice
and no endorsement; cost none. Not a reason for the decision above.
