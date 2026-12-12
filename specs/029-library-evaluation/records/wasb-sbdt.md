# Evaluation record: wasb-sbdt

## Candidate

- Source: https://github.com/nttcom/WASB-SBDT (WASB, "Widely Applicable Strong Baseline for Sports Ball Detection and Tracking", BMVC 2023). Cloned at commit `923462cacdeb3353b84ddebdedb3f4b7a8553b0f` (2023-11-23, the latest).
- Checkpoint: `wasb_soccer_best.pth.tar` (the "WASB (Ours)" soccer entry of `MODEL_ZOO.md`, Google Drive id `1pg0MpMtKZ6ziYEr4oyfKYPOO3hjLw94l`), 6,102,633 bytes, sha256 `d0369572807c2baf751880d6cdf3cce9fc6283fa8d153f18af6baf4e64d2646c`. The download worked (the Drive file was not over quota).
- Environment: `data/work/eval/wasb-sbdt/venv` (Python 3.12, `torch 2.15.0+cu132`, numpy, opencv-python-headless, pillow; the repository asks for Python 3.8 / CUDA 11.3 / hydra, none of that was needed: only the vendored `src/models/hrnet.py` is imported and its config is a plain dict). Clone: `data/work/eval/wasb-sbdt/repo`; own driver `cands_wasb.py` (about 100 lines); outputs `out/wasb_705.json`, `out/wasb_722.json`; chain variants and logs `chain/`; checking montages `views/`.
- Network: HRNet (small channels 16/32/64/128), input three consecutive frames (9 channels) at 512 x 288, three heatmaps out (one per frame), blob centres above a score threshold (connected components, as the repository's `TracknetV2Postprocessor`). Step 3 (non-overlapping triplets), the repository default.

## Question

Own component: the ball search of `tools/veo_ball.py` (YOLO11m "sports ball" hits, white-share filter, static-spot filter, best temporal chain, rest and local follow-up fill). WASB as an extra candidate generator: does it add true ball positions that the own chain misses (recall) at the same precision, through `tools/detector_bench.py ball-merge` (gaps of the own track filled from the WASB track) and by putting its hits into the same chain? Threshold class P: coverage and purity at least +3 points on both scenes (or 30 % fewer errors), and no other measure worse by more than 1 point; a tie or a loss is KEEP OWN.

## Method

- Scenes 705 and 722 of `data/work/veo-2026-11-01` (750 frames each, two lenses of 2048 x 1024). `tools/ball_eval.py` could not be used: it scores ball contacts against a human-confirmed reference (`tools/ball_reference.py` file) and there is none for these two scenes (the `*.reference.json` files next to them are the person reference). Substitutes, both stated here so the reader can weigh them: (a) Veo's ball track as the built-in second opinion of `veo_ball.compare_veo` (median distance, frames more than 3 m away; Veo is not truth), and (b) my own look at crops of the frames in question: a 64 x 64 px crop around the reported pixel, enlarged x3 with a ring around the centre, one montage per variant and scene (`views/*.png`), judged by one reader as "a ball sits in the ring" or not. Boot tips and white socks are the typical look-alikes. No ground truth file exists; the precision figures below are therefore counts from my judgement, not a measurement against an annotation.
- WASB candidates (`cands_wasb.py`): the ball is 5 to 8 px in the panorama, so each lens is cut at native resolution into 512 x 288 tiles (overlap 64 and 48 px; 25 tiles per lens, 50 per frame), no resizing. Each tile of three frames goes through the network; blobs above 0.3 are kept as candidates `[lens, u, v, peak]` (about 12 per frame against 4.5 and 3.9 for the YOLO hits), later filtered at 0.3, 0.5 and 0.7.
- Chain variants (`make_variants.py`, `run_chain.py`, the unchanged `veo_ball.main` on the same video and camera, with an identical white-share filter, static filter and local follow-up search): `yolo` = own candidates (the stored cache of the scene), `wasb` = WASB candidates only, `union` = both candidate lists in one chain. Then `detector_bench.py ball-merge yolo.ball.npz wasb.ball.npz merged.npz BASE_MATCH START` (the requested path), with the WASB chain at the three thresholds.
- The own chain was re-run from the stored candidates with the current code as the baseline (`yolo`): it gives 483 of 750 frames on 705 and 246 on 722 (stored files: 450 and 214; 431 of 450 and 205 of 214 positions agree within 5 cm; the difference comes from the code changes since the stored run). All chain runs used `CUDA_VISIBLE_DEVICES=` (CPU for the follow-up YOLO crops) because the card queue was long; the follow-up search is the same model, so numbers may differ in the last digit from a card run, equally for both sides. The WASB inference itself ran on the card under `gpu.lock`: peak GPU memory 1,034 MiB (batch 4, fp32).
- Anything that favours one side: the own chain is the product of weeks of tuning on these two scenes (static spots, resting-ball rule, follow-up search); WASB comes untuned, trained on broadcast footage (ball larger and moving against a blurred background), run at native panorama scale. The tile sizes and the 3-frame input match the training input size, but I did not try rescaling the tiles (ball 1.5 to 2 times larger), fine-tuning, or a different threshold per tile.

## Results

Own chain (baseline), 750 frames each:

| Scene | Frames with ball | Veo: median distance | Veo: more than 3 m | My look at 24 random frames |
|---|---|---|---|---|
| 705 | 483 (64 %) | 0.24 m | 5 | 24 of 24 show the ball in the ring |
| 722 | 246 (33 %) | 0.31 m | 9 | 24 of 24 |

WASB raw candidates against the own chain: of the frames where the own chain has a ball, WASB has a candidate within 6 px at score 0.3 in 50 % (705) and 65 % (722), at 0.5 in 32 % and 46 %, at 0.7 in 15 % and 22 %; at 0.3 it also produces 11.9 and 11.6 candidates per frame (YOLO: 4.5 and 3.9). So its raw recall of the own track's frames is half or less, with many more false hits.

Chains, coverage in frames with a ball (of 750) and frames more than 3 m from Veo's track (own: 483 / 5 and 246 / 9):

| WASB threshold | 705 WASB only | 705 union | 722 WASB only | 722 union |
|---|---|---|---|---|
| 0.3 | 379 (51 %) / 262 | 449 (60 %) / 219 | 366 (49 %) / 180 | 384 (51 %) / 195 |
| 0.5 | 335 (45 %) / 224 | 427 (57 %) / 162 | 291 (39 %) / 158 | 349 (47 %) / 91 |
| 0.7 | 253 (34 %) / 170 | 461 (61 %) / 80 | 238 (32 %) / 80 | 265 (35 %) / 65 |

WASB alone is clearly worse than the own chain on both scenes (at its best, 722 at 0.3, it has more frames but 180 of them far from Veo). Putting its hits into the chain makes 705 worse in every setting (coverage below own, 77 to 144 own positions lost, tens to hundreds of frames far from Veo), and on 722 raises coverage by 2 to 18 points only together with 56 to 186 frames far from Veo. The reason is visible: the chain takes the highest-scoring path, and the many strong false WASB hits (boots, socks) win over true weak YOLO pieces.

Gap filling with `ball-merge` (own track plus WASB frames in the gaps; second line: frames more than 3 m from Veo, own 5 and 9):

| WASB threshold | 705 added frames / >3 m | 722 added frames / >3 m |
|---|---|---|
| 0.3 | +10 / 8 | +145 / 79 |
| 0.5 | +12 / 11 | +102 / 62 |
| 0.7 | +10 / 10 | +45 / 23 |

My look at the added frames (all added frames at 0.7, a random 48 and 12 at 0.5): 705 at 0.7: 4 of 10 show the ball; 722 at 0.7: about 25 of 45; 722 at 0.5: 21 of 48; 705 at 0.5: 3 of 12. Union chain added frames: 705 at 0.3: 4 of 48; 722 at 0.5: 20 of 48; WASB-only chain on 722 at 0.3: 14 of 48 (the three montages `views/added_*.png`). So WASB does find real ball frames that the own chain misses (on 722, where the own chain finds only a third; stretches at frames 516 to 545 and 648 to 661 in particular), but the share of true ones among the added frames is 25 to 56 %, against 48 of 48 for the own frames. In absolute terms the best setting (merge at 0.7) adds about 29 true frames over both scenes (true coverage gain about +3 points on 722 and +0.5 on 705) together with about 26 wrong ones. The Veo comparison agrees: 722 at 0.7 goes from 9 to 23 frames over 3 m.

Reading against class P: the reported coverage gain is not +3 points on both scenes (705: +1.3 points, 10 frames; 722: +6 points, 45 frames, of which about 20 wrong), and a measure gets worse (frames far from Veo rise from 5 to 10 and 9 to 23; my look puts about half of the added frames wrong), so the "same precision" condition fails. Noise: two scenes, one reader, a few hundred frames; the 705 numbers rest on 10 to 12 added frames, the 722 numbers on 45 to 145.

Run time (order of magnitude, the machine was shared and loaded): WASB inference 790 to 794 s per scene of 750 frames on the card (50 tiles per frame, three frames per input, batch 4), peak 1.0 GB; the own YOLO ball search is about 3 minutes per scene (README). The chain itself and the follow-up search take a few minutes per variant on CPU.

## Migration cost

- Adding it as a generator would put `cands_wasb.py` (about 100 lines) plus the vendored `src/models/hrnet.py` (534 lines, MIT) into `tools/`, write its hits into the `ballcands` cache form, and then still need a filter to cut the false boot and sock hits (the own chain's white-share filter does not remove them). Dependencies: none beyond torch (already in the project); weights 6 MB; no change of the Python version (the repository's 3.8 pin was not needed). Run time per scene: about 13 minutes of card time against about 3 minutes for the YOLO search, so roughly five times more ball search time.
- Files that would change: `tools/veo_ball.py` (second candidate source, thresholds), `tools/detector_bench.py` (already has `ball-merge`, nothing needed), `tests/` for the new reader. Nothing was added to the repository by this evaluation.

## Decision

KEEP OWN. WASB finds ball frames the own chain misses, but at far lower precision: of the frames it adds through `ball-merge`, 25 to 56 % show the ball by my look (best setting 0.7: about 29 true and 26 wrong frames over both scenes), frames more than 3 m from Veo rise from 5 to 10 (705) and 9 to 23 (722), and coverage rises only +1.3 and +6 points; as chain input it makes 705 worse in every setting. The own chain's frames were 48 of 48 correct in the same check. Borderline reading to challenge: on 722 alone, where the own chain finds only a third of the frames, a stricter WASB filter plus a rescaled-tile variant might reach a precision worth a follow-up (not tried: time box, and the 705 scene gets nothing out of it); a contact-level reference (`ball_reference`) for these scenes would make the comparison objective, but it does not exist.

## Licence

Code: MIT, "Copyright (c) 2023 NTT Communications Corporation" (`LICENSE.md` in the clone); the vendored HRNet file carries Microsoft's MIT header. Weights: `MODEL_ZOO.md` states no licence of its own for the checkpoints; they were trained on a soccer broadcast data set (Spagnolo et al., download page named in `GET_STARTED.md`) whose terms were not read. If it were ever adopted, the action is to ask NTT Communications for the weight and data terms in writing. No cost known.
