# Evaluation record: sapiens2

## Candidate

- Source: https://github.com/facebookresearch/sapiens2 (Sapiens2, Meta, arXiv 2604.21681); weights on Hugging Face, ungated (no login needed)
- Pinned commit: `7e5bae88456ac418ff0e58e74106c9fe192055d4` (2026-05-24, default-branch head on 2026-12-11), clone in `data/work/eval/sapiens2/repo`, imported through `sys.path`, not pip installed
- Checkpoints used (sha256 equal to the Hugging Face ETag in each case), in `data/work/eval/sapiens2/ckpt/`:
  - `pose/sapiens2_0.4b_pose.safetensors`, 1,702,754,120 B, sha256 prefix `f1b7b0e5423d`
  - `pose/sapiens2_0.8b_pose.safetensors`, 3,394,878,784 B, sha256 prefix `530739a9a163`
  - `seg/sapiens2_0.4b_seg.safetensors`, 1,626,451,404 B, sha256 prefix `b85fdb50b7d6`
  - `pointmap/sapiens2_0.4b_pointmap.safetensors`, 2,114,748,328 B, sha256 prefix `0f512898e1fc`
  - the 1B pose checkpoint (about 6 GB) was started and then deleted unused, to stay under the 15 GB limit for one candidate
- Environment: `data/work/eval/sapiens2/venv`, Python 3.12, torch 2.14.1+cu130, numpy 2.5.4, opencv-python-headless 5.1.0, timm 1.0.32, safetensors 0.8.0, scipy 1.18.1; the project `.venv` was not touched. Size on disk: venv 5.8 GB, repo 0.24 GB, checkpoints 8.8 GB, together about 15 GB (all git-ignored)
- Hardware: RTX A2000 8 GB shared with other jobs; every GPU run under the flock lock. All timings below are order of magnitude (the card was busy with other agents)

## Question

Own components: the body-pose step `tools/veo_body.py` (SAM 3D Body, 3D MHR70 points per person and frame, boxes from the player's path) with the downstream chain `tools/body_pose.py`, `tools/scene_poses.py`, `tools/pose_limits.py`; the 2D reader `tools/veo_keypoints.py` (ViTPose-plus, 17 COCO points), the foot reader `tools/veo_feet.py` (RTMPose-x Halpe26, declines boxes under 60 px) and the person mask step (own yolo11x-seg). Deciding measures (register row `sapiens2`): class B on `tools/motion_report.py` and `tools/fidelity_*.py` split by player distance; class M (masks) for the segmentation head: held-out colour deviation at least 10 % lower than the own masks, or equal with fewer lines, invented edges count against. The open problem is the distant small player: scene 705 gives a player height of median 61 px (5th to 95th percentile 50 to 92 px).

What Sapiens2 really delivers (checked in the repository and by running it): the pose head is **2D only**: 308 keypoints per person, top-down on a box, input 1024 x 768. The index order is the Goliath order, which is the same as the MHR70 index order of SAM 3D Body for the body points (0 nose to 14 right ankle, 15 to 20 toes and heels, 41 right wrist, 62 left wrist, 69 neck); the first 17 are NOT COCO order, so the mapping to COCO goes through the MHR70 list. There is no 3D pose and no SMPL output. The pointmap head gives per-pixel XYZ in a camera frame, the seg head 29 body-part classes (no person instances).

Consequence for the class B measure: `tools/motion_report.py` reads 3D joint angles and foot contact from the 3D chain. A 2D head cannot feed it, so **class B cannot be computed for Sapiens2** and no number of that kind is claimed. What can be measured is stated in Method.

## Method

All crops are cut from the video at exactly the boxes, frames and lens of the own SAM readings (`data/work/eval/sapiens2/extract_crops.py`; patch around the box with a 1.8 margin): scene 705 (411 rows, every 4th frame 0 to 99; height 5th/25th/50th/75th/95th percentile 50/54/61/76/92 px), nah (531 rows, every 8th frame; 51/67/82/121/141 px), wurf (519 rows; 55/69/86/95/123 px), plus two packs of consecutive frames (scene 705 frames 40 to 63, nah frames 100 to 123) for jitter. Bands by box height: near 90 px and above, mid 60 to 90, far under 60.

1. **2D agreement** (`analyze_kp.py`): SAM 3D Body (own `kp2d`), own ViTPose-plus base and huge, Sapiens2 0.4B, on 13 joints (nose, shoulders, elbows, wrists, hips, knees, ankles). There is no ground truth. The reference of a method is the mean of the points of the OTHER families (SAM, ViTPose, Sapiens2), so a method is never scored against itself; the reference is itself an estimate from two methods. Rows where the three main readings put the torso more than 0.2 body heights apart (box misses the player) were dropped (9 of 1461). Errors are in units of the player height h (at far, 0.01 h is about 0.55 px).
2. **Temporal jitter** on consecutive frames: median length of the second difference of a point over three consecutive frames, in units of h. Smaller is steadier. It is not accuracy (a method that lags is steady too).
3. **Feet** (`feet_cmp.py`, `feet_rtm.py`): toe and heel points of SAM and Sapiens2; on nah also the stored output of the own foot reader (RTMPose-x), matched by video frame, lens and box.
4. **Masks, class M** (`masks_sapiens.py`): the seg head is run on every collected crop of the sam3-masks agent's looks_eval packs (scene 705: 6,013 crops, 8 players; nah: 5,074 crops, 19 players; both are the packs the other mask records use). Foreground is every class except background, the connected component that holds most of the player's visible texture spots (the same 30 % rule as `tools/person_masks.py`), 3 x 3 dilation. Then the held-out colour deviation with the sibling agent's `stage2.py`, own yolo11x-seg masks as the comparison, and a mask-to-mask IoU with its `compare_masks.py`.
5. **Downscale test** (`run_vitpose.py`, `run_sapiens_pose.py` with `SCALE`): near players (rows of 100 px and above in nah and wurf, 284 rows) are shrunk by area averaging to 0.5 and 0.35 of their size, so they are as small as a far player; each reader is rerun on the shrunk patch and compared with the full-size reference of the other families. This measures how a reader copes with fewer pixels, with the video's own noise kept but not the blur and compression a truly distant player has.
6. **Pointmap probe** (`pointmap_probe.py`, 160 random nah rows of 60 px and above; none under 60 px were sampled): the pointmap head (0.4B) on a 4:3 crop around the box, read at the Sapiens2 2D points (3 x 3 median), bone vectors compared with the 3D bones of SAM 3D Body rotated into the same crop axes (`body_pose.model_axes`). Reported: the angle between the two bone vectors and whether the depth component has the same sign.
7. Larger model: 0.8B pose on scene 705 only. Not run: see "Not done" below.

Mapping notes and what they favour: Sapiens2 and SAM 3D Body share the Goliath/MHR70 point definitions (hips, toes, heels), ViTPose and RTMPose use COCO or Halpe definitions. So agreement of Sapiens2 with SAM is partly a convention effect and favours Sapiens2 slightly in the leave-one-family-out table; ViTPose differs from both by definition, mostly at hips and ankles. The reference of Sapiens2 is SAM + ViTPose, which are both close to each other (about 0.015 h), so a method that sits in the middle of the three looks good.

## Results

Own baseline for the measure the class B test would use (own chain, `tools/motion_report.py` on copies of the stored scenes, split by player height; no candidate involved):

| Scene | Band | Players | Median height | Contact slip median (m/s) | Planted share (walk, jog) | Steps median |
|---|---|---|---|---|---|---|
| 705 | far, under 60 | 6 | 56 | 0.221 | 0.347 | 57 |
| 705 | mid, 60 to 90 | 8 | 66 | 0.201 | 0.383 | 64 |
| 705 | near, 90 and above | 3 | 93 | 0.221 | 0.365 | 51 |
| nah-ki | far | 4 | 54 | 0.242 | 0.410 | 24 |
| nah-ki | mid | 6 | 81 | 0.308 | 0.359 | 22 |
| nah-ki | near | 8 | 128 | 0.142 | 0.411 | 22 |

Joint-range violations of the own chain: 0.678 % of player-frames in scene 705 (largest 88.2 degrees), 0.66 % in nah-ki (largest 11.8 degrees). No Sapiens2 number exists for any of these.

**2D agreement with the other families, median error in units of h (share of joints within 0.05 h).** Rows per band: near 456, mid 637, far 359 (scene 705, nah and wurf pooled).

| Method | near | mid | far (under 60 px) |
|---|---|---|---|
| SAM 3D Body (own) | 0.0125 (95.2 %) | 0.0127 (96.1 %) | 0.0146 (93.1 %) |
| ViTPose-plus base (own) | 0.0140 (94.8 %) | 0.0141 (95.5 %) | 0.0164 (92.8 %) |
| ViTPose-plus huge | 0.0152 (95.5 %) | 0.0157 (96.3 %) | 0.0166 (93.1 %) |
| Sapiens2 0.4B | 0.0095 (95.2 %) | 0.0110 (96.6 %) | 0.0135 (93.7 %) |

Far players, by joint group (median in h): elbows and wrists SAM 0.0142, ViTPose base 0.0164, Sapiens2 0.0118; knees and ankles SAM 0.0162, ViTPose base 0.0205, huge 0.0239, Sapiens2 0.0164. At the far band the whole spread between methods is 0.0135 to 0.0166 h, that is about 0.7 to 0.9 px; the share within 0.05 h differs by at most 1 point. The 2D points of all families agree to about one pixel on a 55 px player; the table cannot say which is closer to the truth, and it shows no clear gain for Sapiens2 (lower by 0.001 to 0.003 h, which is 0.1 to 0.2 px and is partly the convention effect described above).

Looking at the images (`data/work/eval/sapiens2/work/overlay_far.png`, SAM red, ViTPose green, Sapiens2 cyan, 12 far crops): in six random far crops the three agree on shoulders, hips, knees and feet. The six worst disagreements are crops where the box holds two overlapping players or the player stands at the frame edge (replicated border pixels); there all three methods are unsure, so a large distance to the consensus says little about who is right.

**Larger model.** Sapiens2 0.8B pose on scene 705 only (411 rows, 201 of them far; reference SAM + ViTPose base): median disagreement near 0.0114 (27 rows), mid 0.0119 (183), far 0.0139 (201) h, against 0.4B 0.0110, 0.0124 and 0.0147 h; share within 0.05 h 93.5 % for both; the two sizes differ from each other by 0.0058 h. No gain beyond 0.0008 h at far; 942 ms per person, peak 1.92 GiB.

**Downscale (near rows shrunk to far size; median disagreement with the other families in h, share within 0.05 h; 284 rows).**

| Reader | full size | scale 0.5 | scale 0.35 |
|---|---|---|---|
| ViTPose-plus base (own) | 0.0136 (95.4 %) | 0.0188 (93.8 %) | 0.0248 (90.0 %) |
| ViTPose-plus huge | 0.0147 (96.5 %) | 0.0203 (95.0 %) | 0.0255 (91.2 %) |
| Sapiens2 0.4B | 0.0093 (96.4 %) | 0.0098 (96.6 %) | not run |

When the player is halved, ViTPose base loses 0.0052 h (38 %), Sapiens2 loses 0.0005 h (5 %) and keeps its share within 0.05 h. This is the one measured point in favour of Sapiens2: at far size its 2D points hold up better than the own ViTPose, whose input is 256 x 192 against 1024 x 768. Read with care: the reference of each reader excludes its own family, the shrunk patches are cleaner than real distant players, and a 0.0090 h difference is 0.5 px on a 55 px player.

**Jitter (median second difference, in h; consecutive frames, scene 705 and nah).**

| Method | near | mid | far |
|---|---|---|---|
| SAM 3D Body (own) | 0.0080 | 0.0153 | 0.0147 |
| ViTPose-plus base | 0.0105 | 0.0193 | 0.0190 |
| ViTPose-plus huge | 0.0097 | 0.0172 | 0.0166 |
| Sapiens2 0.4B | 0.0088 | 0.0185 | 0.0178 |

The own SAM readings are the steadiest in every band; Sapiens2 is second near and between the two ViTPose models mid and far.

**Feet (toe and heel points, median distance in h, share within 0.05 h), SAM vs Sapiens2, 1,456 rows.**

| Band | Rows | Toes | Heels | Ankles | Sapiens2 foot confidence (median) |
|---|---|---|---|---|---|
| near | 459 | 0.0148 (90.8 %) | 0.0139 (91.9 %) | 0.0097 | 0.86 |
| mid | 638 | 0.0175 (90.5 %) | 0.0183 (90.4 %) | 0.0135 | 0.80 |
| far | 359 | 0.0242 (82.0 %) | 0.0217 (83.0 %) | 0.0163 | 0.67 |

On the 381 nah rows where the own foot reader (RTMPose-x) has a reading (it skips boxes under 60 px, so there are only 7 rows below 60 px and nothing can be said for far): median distance in h, near and mid: toes SAM to Sapiens2 0.0132 and 0.0180, RTMPose to SAM 0.0220 and 0.0276, RTMPose to Sapiens2 0.0201 and 0.0317; heels SAM to Sapiens2 0.0132 and 0.0189, RTMPose to SAM 0.0124 and 0.0155, RTMPose to Sapiens2 0.0146 and 0.0203 (so at the heels RTMPose and SAM are the closest pair). Sapiens2 and SAM agree more with each other than either with RTMPose at the toes (not at the heels), which fits the shared point definition and is not evidence of accuracy. For the far band the foot points of Sapiens2 are a second reading where the own foot reader gives none; whether that would improve slip or planted share at far was not tested (it needs the 3D chain run with the extra points).

**Masks (class M, held-out colour deviation, lower is better; mean over players; distances are the median camera distance of the player in metres).**

| Pack | Players (distance) | none | own yolo11x-seg | Sapiens2 0.4B seg |
|---|---|---|---|---|
| scene 705 | 8 (24.5 to 50.7 m) | 21.591 | 21.557 | 21.586 |
| nah | 19 (13.9 to 67.2 m) | 14.444 | 14.434 | 14.440 |

Sapiens2 masks are 0.13 % (scene 705) and 0.04 % (nah) worse than the own masks on this measure, against a required 10 % improvement; every mask variant moves the measure by less than 0.2 % from "no mask", so the measure barely tells masks apart (the sibling mask records saw the same). By player distance: nearer half of the players vs farther half, scene 705 own 24.199 / 18.914, Sapiens2 24.221 / 18.950; nah own 17.480 / 11.693, Sapiens2 17.494 / 11.691; no difference in direction.

Mask against mask (own yolo as reference, which is not ground truth): median IoU 0.858 (scene 705) and 0.876 (nah); 12.5 % and 7.8 % of crops under IoU 0.5; by crop height on nah: 60 to 90 px 0.576 (325 crops), 90 to 130 px 0.866, 130 px and above 0.899. Crops with no mask at all: own 848 of 6,013 and 240 of 5,074, Sapiens2 279 and 102. Seen in the montages (`data/work/eval/sapiens2/work/cmp_s705_*.png`, `cmp_nah_*.png`, own red, Sapiens2 blue): on ordinary crops the outlines are nearly identical to the own ones; on the worst crops the Sapiens2 foreground merges neighbours (a bench of substitutes, a second player) or fills the whole crop, because the head gives body-part classes and no person instances; that is invented area (other people and pitch) and counts against it. Fixing it would need an instance step on top, which means more code than the own mask step.

**Pointmap lift (can the 3D be had from Sapiens2 instead of SAM 3D Body?).** 84 near rows, 76 mid rows. Angle between the Sapiens2-lifted bone and the SAM bone, median in degrees (share within 30 degrees): thighs and shanks near 13.0 to 14.6 (82 to 87 %), mid 9.1 to 13.3 (83 to 97 %); upper arms near 12.4 and 18.7, mid 11.8 and 20.3; the hip and shoulder spans, which are short and point mostly in depth, 51 to 66 degrees (13 to 25 %). All bones together: median 18.8 degrees near and 16.6 mid, 67 % and 71 % within 30 degrees. Depth sign agreement of the legs 0.72 to 0.95, of the arms 0.30 to 0.70 (about chance). This says the two estimators agree on limb direction to 10 to 20 degrees, which mostly comes from the shared 2D direction; it does not say which is right. The pointmap lengths came out at 7 to 12 % of the SAM bone lengths, a scale mismatch of my crop-to-pointmap conversion that was not resolved, so no length or metric claim is made. Cost: 669 ms per crop, peak 2.16 GiB, on top of the pose head. It gives points, not joint angles or limits.

Cost: pose 0.4B 727 ms per person incl. flip test (batch 1, bf16, shared GPU), peak 1.10 GiB; own ViTPose-plus base 35.6 ms (0.25 GiB), huge 92.5 ms (1.70 GiB) on the same crops; seg 254 ms per crop (1.07 GiB) against 52.3 ms for the own yolo11x-seg (1.58 GiB) in the sibling record. The chain's 15,000 boxes per scene would be about 3 hours with Sapiens2 pose against about 9 minutes with ViTPose base (same shared card, order of magnitude).

## Migration cost

Not worth it on these numbers. What it would take: a second environment (Python 3.12, torch 2.14, 5.8 GB, plus 1.7 GB for the pose weights and 1.6 GB for the seg weights; Sapiens2 imports from the repository clone, there is no wheel), a replacement of the estimator in `tools/veo_keypoints.py` (about 60 lines for the 1024 x 768 top-down input, the flip test and the Goliath to COCO mapping), a separate process because of the torch version, about 20 times the compute of ViTPose base. For masks an instance step on top of the part classes. Gains it could bring: a foot reading below 60 px and a hand/face-rich 308-point set (not used by the chain); none is shown by a measured downstream number.

## Decision

KEEP OWN. Reasons in numbers: (1) Sapiens2 pose is 2D only, so class B (`motion_report`, fidelity) cannot be computed and the 3D chain would still need SAM 3D Body. (2) As a 2D reader it is not clearly better: far-band median disagreement with the other families 0.0135 h against 0.0146 (SAM) and 0.0164 (ViTPose base), about 0.1 to 0.2 px, with the share within 0.05 h equal to within one point, and its frame-to-frame jitter at far (0.0178 h) is higher than the own SAM reading (0.0147 h); it costs 20 times the compute (727 against 35.6 ms per person). (3) The 3D that Sapiens2 can give, the pointmap lift, agrees with SAM within 30 degrees on 67 to 71 % of bones, with no length scale and depth signs at chance on the arms, and costs 669 ms and 2.16 GiB more per person. (4) As a mask source it is not better: colour deviation 21.586 against 21.557 (scene 705) and 14.440 against 14.434 (nah), against a required 10 % gain; the mask is class-only and merges neighbours (IoU 0.58 on 60 to 90 px crops, 7.8 % to 12.5 % of crops under 0.5). Borderline readings: (a) when near players are shrunk to far size Sapiens2's 2D points degrade 5 % against 38 % for the own ViTPose (0.0098 against 0.0188 h at half size), the one point that favours it; it does not reach the posture, which comes from SAM 3D Body, and the far-band table (0.0135 against 0.0164 h) shows the effect at about 0.2 px. (b) Its foot points on players under 60 px, where the own RTMPose foot reader stops, agree with SAM to 0.0242 h (82 % within 0.05 h) and could be a second reading; no downstream effect was measured, so this is not a COMPLEMENT. Not done: see below.

Not done (and why): the 0.35 scale run of the Sapiens2 pose (about 13 minutes of the shared GPU behind other agents' jobs); no claim is made about it. The 1B pose model was not run (weights deleted for the size limit). Not tried at all: a chain run with Sapiens2 2D points in place of ViTPose (the 2D points do not drive the 3D posture, which comes from SAM, so a motion_report difference is not expected).

## Licence

Code and weights: `data/work/eval/sapiens2/repo/LICENSE.md` (sha256 prefix `1c77a629ee16`), Hugging Face tag `sapiens2-license`: Meta's own agreement, not an OSI licence. Grants a non-exclusive, worldwide, royalty-free right to use, reproduce, distribute and modify; redistribution only under the same agreement, with acknowledgement in publications; Meta may audit and terminate, and may change the terms. The acceptable-use part prohibits, among others, surveillance, biometric processing, identifying or re-identifying individuals shown in the materials, deepfakes, inferring sensitive or demographic information about individuals, and military or ITAR use. What it forbids for this product: nothing about commercial use as such, but reading jersey numbers to identify players and the youth-player context should be reviewed against the identification clause before any adoption. Action and cost: legal read of the clause; no fee. Not decisive here because the decision is KEEP OWN on the numbers.
