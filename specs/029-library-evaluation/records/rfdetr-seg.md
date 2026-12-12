# Evaluation record: rfdetr-seg

## Candidate

- Source: https://github.com/roboflow/rf-detr (PyPI `rfdetr`), instance segmentation models `RFDETRSegMedium` and `RFDETRSegLarge` (COCO-trained, class 1 = person).
- Pinned: `rfdetr==1.13.1` (PyPI wheel; `supervision 0.33.2`, `torch 2.15.0+cu132`, `torchvision 0.29.2`, `numpy 2.5.5`; 61 packages in the environment).
- Checkpoints (downloaded by the package from Roboflow's public storage, MD5-checked by the package, cached outside the repository in the user cache folder `~/.cache/roboflow/models/`): `rf-detr-seg-medium.pt` 143,024,058 bytes sha256 `3ad325094735f431aee9962a8d204d68eb5bfc393d53e7e836e70998fef5ea58`; `rf-detr-seg-large.pt` 145,055,866 bytes sha256 `ca7b7c630ba22496067cc4f034c4e70c8e47fd7adcea04c3a49aa8c1755cbe6b`.
- Environment: `data/work/eval/rfdetr-seg/venv` (Python 3.12, `uv venv`, 5.8 GB on disk, nearly all torch with its CUDA libraries). Scripts: `masks_rfdetr.py` (stage 1, this folder), `masks_own.py` (own masks, same format), `../sam3-masks/stage2.py` (held-out scoring), `../sam3-masks/compare_masks.py` (mask comparison and overlays), `summ.py`; outputs `stage2_nah.json`, `stage2_s705.json`, `cmp_*.json`, `cmp_*_random.png`, `cmp_*_worst_iou.png`, per-model logs. All git-ignored.

## Question

Own component: `tools/person_masks.py` (YOLO11x-seg `models/yolo11x-seg.pt`, crop upscaled three times, `imgsz=640`, `conf=0.15`, mask of the person containing most of the visible body spots, at least 30 % of them). Deciding measure: `tools/looks_eval.py measure --masks`, held-out colour deviation of the texture built with the person mask. Threshold class M: colour deviation on held-out frames at least 10 % lower, or equal with fewer own lines; invented edges or detail count against.

## Method

1. Crops: `tools/looks_eval.py collect` (unchanged, own pipeline inputs: crop, visible spots, weights per frame and player) on two scenes. Near scene `nah` (scene folder `veo-szene-nah-eigen`, the scene the masks were built for, 19 players, 5,074 crops, median camera distance per player 14 to 67 m) and far panorama scene 705 (8 players, 6,013 crops, 25 to 51 m). Own calibration `camera-eigen.json`; no Veo data. (Players of 705: opponent-7, -66, -1003, -1012, own-9, -1001, -1002, -6.)
2. Masks per crop from each source in the same way: own = `person_masks.person_masks` unchanged (stage 1 `masks_own.py`); RF-DETR = same input (crop x3), same threshold 0.15, class person, same selection rule (mask with the largest share of the visible spots, at least 30 %), same 3 x 3 dilation (`masks_rfdetr.py`). So only the model differs.
3. Scoring: the held-out measure of `looks_eval.py` re-used unchanged through `stage2.py`: texture built from the training blocks (`is_test`: every fifth 25-frame block is test), with `use_mask` for the variants and none for the baseline; held-out error per body part group after alignment, on shared coverage; all variants of a player share the coverage. Variants: no mask, own mask, RF-DETR Medium, RF-DETR Large. `looks_eval.py measure --masks` itself computes twelve texture variants per player; only the two relevant ones ("mean" and "with person mask") were computed, with the same functions.
4. Mask quality: per crop IoU of the candidate mask against the own mask (no ground truth masks exist; agreement is not correctness), how often no mask is found, overlays of both outlines on random crops and on the 12 lowest-IoU crops (viewed).
5. GPU: runs under the shared lock, one hold per batch of jobs. During the runs the card was shared with other agents, so times are order of magnitude. The own run was first tried with batch 16 (the batch of `looks_eval.add_masks`) and ran out of memory while a foreign process held 5 GB of the card; repeated later with batch 4 (nah) and 8 (705) when more was free.

## Results

Held-out colour deviation (colour levels, smaller is better, mean over players of the mean of the four body part groups; all test frames):

| Scene | no mask | own mask | RF-DETR Medium | RF-DETR Large | best candidate against own |
|---|---|---|---|---|---|
| nah (near, 19 players) | 14.443 | 14.433 | 14.429 | 14.429 | -0.03 % |
| 705 (far, 8 players) | 21.591 | 21.556 | 21.555 | 21.555 | -0.005 % |

Sharp test frames only: nah 14.335 / 14.326 / 14.322 / 14.322, 705 22.103 / 22.080 / 22.074 / 22.075. By distance (players split by median camera distance): nearer half of nah 17.476 own, 17.472 Medium, 17.473 Large (no mask 17.493); farther half 11.694 / 11.690 / 11.690 (11.699); 705 nearer half 24.198 / 24.202 / 24.203, farther half 18.914 / 18.908 / 18.907. Arms (where the forearm blotches of 019 were): mean change against no mask -0.018 (own), -0.032 (Medium), -0.032 (Large) levels on nah, -0.06 on 705 for all three; largest single-player gain 0.5 levels, for all three. Coverage of the texture unchanged (70.5 to 70.6 % on nah, 98.1 % on 705).

So the measure does not move: every mask variant is within 0.1 % of having no mask at all, and the three mask sources are within 0.03 % of each other. The earlier note in the git history ("changes the held-out error by less than 0.1") holds for both models. Noise: the earlier noise statement of the register (one to two points) is for tracking; here the differences between variants are three orders of magnitude below the 10 % threshold, so there is no reading to challenge.

Mask agreement and hit rate (against the own masks on crops where both exist):

| Scene | crops | no mask found: own / Medium / Large | both found | IoU mean / median / 10th percentile | share IoU < 0.5 |
|---|---|---|---|---|---|
| nah | 5,074 | 240 (4.7 %) / 77 (1.5 %) / 71 (1.4 %) | 4,819 | 0.906 / 0.921 / 0.859 (Medium) | 0.6 % |
| 705 | 6,013 | 848 (14.1 %) / 205 (3.4 %) / 200 (3.3 %) | 5,143 | 0.885 / 0.910 / 0.813 (Medium) | 1.3 % |

Median IoU by crop height (nah, Medium): 60 to 90 px 0.875 (334 crops), 90 to 130 px 0.911, over 130 px 0.935; 705: 0.862 (39), 0.901, 0.923; so agreement falls for the smaller players, as expected, but stays high. RF-DETR masks are 4 to 5 % smaller in area (median area ratio 0.95 to 0.96) than the own, which are dilated by the same one pixel. The overlays (viewed) show nearly the same outlines everywhere; the low-IoU crops are duels where the two models split the overlapping players differently (a boundary between a red and a green player; neither is clearly right in the 12 viewed cases), plus crops with a player at the crop border. Nothing invented: these are segmentations, no generated detail.

The own model finds no mask for a much larger share of far-player crops (14 % in scene 705). Those crops then get no masking in the texture (all pixels count), so RF-DETR would mask 11 percentage points more of the far crops. The deciding measure does not show a benefit from this either.

Run time and memory (stage 1 only, GPU shared with other jobs, order of magnitude; the own time includes the x3 upscaling and the spot selection of `person_masks()`, the RF-DETR time is the model call only, so the gap is somewhat overstated): own 76.5 ms per crop on nah (batch 4), 52.3 ms on 705 (batch 8), peak allocator memory 0.91 and 1.58 GiB; RF-DETR Medium 24.3 and 23.8 ms, 0.54 GiB; Large 32.9 and 31.2 ms, 0.69 GiB (batch 4). All fit in 3 GB.

## Migration cost

- Code: `tools/person_masks.py` `segmenter()` and the model call in `person_masks()` (about 12 lines change); the 40 lines of selection, resize and dilation stay. No fewer lines.
- Dependencies: `rfdetr` and `supervision` come with 60 more packages (the existing `ultralytics` for the detector tiles stays for the detector and for any other use); weights 143 MB (Medium) against 125 MB for `yolo11x-seg.pt`.
- Tests: `tests/` for `person_masks` would need a model-free path as today; nothing exists for the model call.
- Nothing was changed in `tools/`.

## Decision

KEEP OWN: held-out colour deviation is 14.429 against 14.433 (near scene, 19 players) and 21.555 against 21.556 (far scene, 8 players), a difference of 0.03 % and 0.005 % against the threshold of 10 %, and the number of own lines does not shrink. Borderline reading to challenge: RF-DETR finds a mask in 98.5 % (near) and 96.6 % (far) of crops against 95.3 % and 85.9 % for the YOLO model, runs about two to three times faster per crop with a third to 60 % of the peak memory and is Apache-2.0 against the AGPL-3.0 of the `ultralytics` weights; none of this moves the deciding measure, because the texture deviation hardly depends on any mask in these scenes (no mask against own mask: 0.07 %). If masks are ever needed where they matter (duels), RF-DETR is a drop-in with the same selection code; that is a separate decision and would have to be measured on a duel-specific truth (hand-made masks), which does not exist.

## Licence

- `rfdetr` code, Nano to Large detection models and all segmentation sizes (Nano to 2XLarge): Apache-2.0 (GitHub and PyPI metadata, README statement "commercially usable under Apache 2.0"). The Atto, Femto, Pico, XL and 2XL detection models (not segmentation) are under PML 1.0 through the optional `rfdetr[plus]` extra, not used here. The two segmentation checkpoints used are Apache-2.0 per the README; no separate weight licence file was read beyond that statement. COCO-trained (COCO annotations CC BY 4.0, images Flickr terms); the training data terms were not audited.
- For comparison, the own model: Ultralytics YOLO11 weights and code are AGPL-3.0 (stated in the RF-DETR README; the ultralytics licence for the own weights was not re-read in this evaluation).
- Cost or action: none.
