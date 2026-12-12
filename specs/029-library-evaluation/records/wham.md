# Evaluation record: wham

## Candidate

- Source: https://github.com/yohanshin/WHAM (WHAM, CVPR 2024)
- Pinned commit: `2b54f7797391c94876848b905ed875b154c4a295` (clone in `data/work/eval/wham/src`, default-branch head on 2026-12-11)
- Checkpoints (all from the repository's own Google Drive links, public at the time; sizes in bytes, sha256 prefix):
  `wham_vit_bedlam_w_3dpw.pth.tar` 527,307,587 (91d250d2d298b00f), `hmr2a.ckpt` 2,709,494,041 (2dcf79638109781d),
  `vitpose-h-multi-coco.pth` 2,549,075,546 (50e33f4077ef2a6b), `body_models.tar.gz` 963,523 (533a8b6b05ba3bc3; joint regressors, mean parameters).
  Not downloaded: `dpvo.pth` and `yolov8x.pt` (SLAM and detector; not needed, see Method).
- Body model: SMPL neutral from the SMPLify package supplied by the coordinator (`data/work/eval/smpl-models/smpl-neutral-only/SMPL_NEUTRAL.pkl`,
  sha256 prefix 98e65c74ad9b99878313). The pickle references `chumpy`; a chumpy-free copy was written with a small stub unpickler
  (`data/work/eval/smpl-converted/convert.py`), the arrays are the same.
- Environment: `data/work/eval/wham/venv` (Python 3.11, torch 2.15.0+cu132, torchvision 0.29.2, numpy 2.4.6, opencv-headless 5.1.0.95, timm 1.0.32,
  smplx 0.1.28; venv 5.7 GB, checkpoints and body-model data 6.0 GB on disk). The project environment was not touched.
- Deviations from the repository's demo, all disclosed in the Method: own minimal ViTPose-H port, fp32, no SLAM, no SMPLify refinement, boxes from the
  own pipeline.

## Question

Own component: the body-pose step, `tools/veo_body.py` (SAM 3D Body, MHR70 points per person and frame, boxes from the player's path) with the
downstream chain `tools/body_pose.py`, `tools/scene_poses.py`, `tools/pose_limits.py`. Does WHAM's camera-frame SMPL posture, fed through the
unchanged chain, beat it on joint-range violations, contact slip and planted share (`tools/motion_report.py` family), split by player distance?
Threshold class B: improve by at least a quarter of the remaining gap to the target on near AND far players, nothing else worse; a tie or a loss is
KEEP OWN. The open problem is the distant small player: in scene 705 the player height from the own boxes is median 61 px (95th percentile 91 px, none at 120 px or more).

## Method

Same inputs: the rows (player, frame, lens, box) of the own `*.body.npz` are the WHAM inputs (identical boxes, identical video frames). Scenes:
`veo-szene-nah-ki` ("nah": 18 players, box height 51 to 141 px, frames 0 to 124 of 250 measured) and scene 705 (frames 0 to 99; 17 measured players, median 61 px).
Scene 722 has no own SAM readings, so it could not be compared.

WHAM stages (`data/work/eval/wham/run_wham.py`): (1) ViTPose-H keypoints per box with an own minimal port of the network (`vitpose.py`; WHAM's backbone,
box padding 1.25, flip test, argmax with quarter-pixel shift; not the UDP variant, no mmpose), (2) WHAM's own preprocessing (bounding box from the keypoints,
median filter, HMR2 ViT-H features incl. flipped input) and its network with flip evaluation as in the demo. Static camera, so zero angular velocity,
no DPVO, no SMPLify. One track per (player, lens, run of at least 8 consecutive frames); the local pinhole focal at the box centre comes from the
calibrated lens model (`tools/veo_camera.py`), principal point at the lens image centre. Run in fp32 (a fp16 attempt failed with a dtype mismatch in
the HMR2 encoder; the card was free, fp32 fits). Only the camera-frame posture is used; WHAM's world trajectory is discarded because the own chain
takes position from the track.

Conversion (`to_body_npz.py`): SMPL joints (smplx, 45 incl. vertex joints) to the MHR70 slots that `tools/body_pose.py` reads: hips 1/2, knees 4/5,
ankles 7/8, neck 12, shoulders 16/17, elbows 18/19, wrists 20/21, nose 24, ears 28/27, toes 29/32 (big) and 30/33 (small), heels 31/34; other slots
get the pelvis point; `kp2d = f * xy / z + lens centre`, `cam_t = 0`. The conversion was checked against the vertices WHAM returned (max difference
4e-6 m) and, on a 30-frame test, SMPL joints reprojected onto the ViTPose keypoints at a median 2.26 px (2.7 % of player height), which validates the
axes and signs. Then the unchanged chain (`tools/veo_scene.py`, same arguments as the own baseline, own tracking) built a scene from the candidate
readings; the own baseline was rebuilt the same way with the same code on the same day.

Measures (`data/work/eval/wham/measure.py`, same code for every label, from `tools/gait_measure.py`, `tools/joint_ranges.py`, `tools/pose_limits.py`):
post-chain joint-range share; raw joint-range share (the raw readings' bone directions, before smoothing and clamping, judged by the same rule; added
because the chain's joint limits make the post-chain share 0 for any input); gait: slip, contact slip, planted share by pace band against the expected
(walk .60, jog .38, sprint .27), knee and ankle jitter. Players are pooled by the median box height of the player in the own readings:
far under 60 px, mid 60 to 85 px, near 85 px and above.

Biases to state: (a) SMPL toe and heel vertex joints differ from MHR's foot keypoints, which can move the foot-contact measures against the candidate
or for it; (b) the candidate's ViTPose input is the model WHAM was trained with, own SAM works on the image directly; (c) the sample is small:
nah far 4 players (500 player-frames), mid 6, near 7; scene 705 far 9 (900 player-frames), mid 5, near 3. `tools/fidelity_*.py` (render against
video through the real viewer) could not be run in this worktree (it needs the built viewer and looks), so it is NOT MEASURED. A first run of the
conversion built a scene without the candidate readings by mistake (a missing file link); its numbers were discarded and everything below comes from
the corrected builds (build log shows "Body model: 1986 persons assigned" for nah, 1630 for 705).
Time and memory (order of magnitude, shared machine): 1,642 rows (scene 705) took 596 s (ViTPose 263 s on the card, WHAM network 311 s on the CPU),
peak 2,685 MiB on the card in fp32; about 0.36 s per player-frame overall.

## Results

Scene 705 (frames 0 to 99; distant players are the case that matters), own SAM chain versus WHAM through the same chain:

| Measure | group | own | WHAM | target |
|---|---|---|---|---|
| planted share jog | far (9 players) | 0.194 | 0.314 | 0.38 |
| planted share jog | mid (5) | 0.312 | 0.330 | 0.38 |
| planted share jog | near (3) | 0.353 | 0.311 | 0.38 |
| raw joint-range share, all joints | far | 0.000 | 0.012 | 0 |
| raw joint-range share, all joints | near | 0.003 | 0.064 | 0 |
| raw joint-range share, without ankle joints | far / near | 0.000 / 0.000 | 0.000 / 0.003 | 0 |
| knee jitter (deg) | far | 4.24 | 5.99 | lower |
| knee jitter (deg) | near | 6.14 | 8.10 | lower |
| ankle jitter (deg) | near | 7.67 | 10.16 | lower |
| slip median | far / near | 0.363 / 0.336 | 0.288 / 0.455 | lower |
| contact slip median | far / near | 0.075 / 0.030 | 0.000 / 0.025 | lower |
| post-chain joint-range share | all | 0.000 | 0.000 | 0 |

Scene "nah" (frames 0 to 124):

| Measure | group | own | WHAM | target |
|---|---|---|---|---|
| planted share jog | far (4 players) | 0.339 | 0.341 | 0.38 |
| planted share jog | mid (6) | 0.319 | 0.317 | 0.38 |
| planted share jog | near (7) | 0.329 | 0.342 | 0.38 |
| raw joint-range share, all joints | far / mid / near | 0.006 / 0.012 / 0.084 | 0.009 / 0.014 / 0.023 | 0 |
| raw joint-range share, without ankle joints | far / mid / near | 0.000 / 0.000 / 0.001 | 0.000 / 0.000 / 0.002 | 0 |
| knee jitter (deg) | far / near | 5.27 / 5.38 | 5.18 / 5.72 | lower |
| ankle jitter (deg) | far / near | 5.20 / 5.87 | 5.49 / 6.36 | lower |
| slip median | far / near | 0.220 / 0.210 | 0.167 / 0.153 | lower |
| contact slip median | far / near | 0.020 / 0.125 | 0.000 / 0.056 | lower |
| planted share sprint | near | 0.302 | 0.253 | 0.27 |

Reading: on the distant players of scene 705 WHAM raises the planted jog share from 0.194 to 0.314 (64 % of the gap to 0.38) and lowers slip and
contact slip, but the same players get a higher knee jitter (4.24 to 5.99). The raw joint-range share is almost entirely ankle roll (eversion and
foot turn-in): without the ankle joints both sides are at 0.000 to 0.003 in every group, so the all-joint share compares foot landmarks
(MHR foot keypoints against SMPL vertex joints), not the postures, and is not used for the decision. On nah's four far players the two are equal
(planted jog 0.339 versus 0.341). On near players WHAM is worse in jitter on both scenes and in planted jog on the three near players of scene 705
(0.353 to 0.311); on nah near its planted jog is slightly higher (0.329 to 0.342, a tenth of the gap to 0.38 closed). Per-group player counts are
small; differences of about 0.03 in planted share between groups are inside what a different handful of players would give.

## Migration cost

Estimated, not measured: replaces the SAM 3D Body step by a ViTPose-H plus HMR2 plus WHAM stack (three checkpoints, about 5.8 GB), a SMPL
asset under its own licence and a SMPL to MHR70 adapter (about 100 lines, `data/work/eval/wham/to_body_npz.py`); the downstream chain stays. The
WHAM network runs on the CPU in the form used here (about 0.2 s per player-frame, the rest is ViTPose and HMR2 on the card), about 0.36 s per
player-frame in all; a 20-second scene with 18 players is minutes, a full half of 22 players (about 1.5 million player-frames) would be of the
order of 150 hours at this speed, so it is a scene-level tool unless the network is batched on the card. Production would also need ViTPose either as the repository's mmpose dependency or the own port
reviewed. Roughly two to three days to a production-quality wrapper, if it ever won.

## Decision

KEEP OWN. By the class B rule the candidate must improve near and far and make nothing else worse. It does not: it improves the far planted
share on scene 705 (0.194 to 0.314, 64 % of the gap) and not on nah (0.339 to 0.341), and it is worse in knee and ankle jitter on near players of
both scenes (knee 6.14 to 8.10 on scene 705 and 5.38 to 5.72 on nah) and in planted jog on the near players of scene 705 (0.353 to 0.311). The
raw joint-range difference (all joints) is a foot-landmark artifact and is not counted for or against. Borderline: far planted share on scene 705
alone would qualify; it is a single scene with 9 players and it comes with higher jitter, so it is reported but not adopted. A possible COMPLEMENT
use (WHAM only for far players) was not tested and is not claimed. Fidelity renders NOT MEASURED.

## Licence

Code: MIT, Copyright (c) 2023 Soyong Shin (`data/work/eval/wham/src/LICENSE`, sha256 prefix 3b67efe2). It needs the SMPL body model (non-commercial
research licence of the Max Planck Institute for Intelligent Systems, accepted per registered user; commercial use needs a licence via Meshcapade,
price not published) and third-party parts with their own licences (the optional YOLOv8 weights are AGPL-3.0 from Ultralytics and were not used here;
ViTPose, HMR2 and DPVO were not re-read). The checkpoints are trained on BEDLAM and 3DPW, which carry their own terms (not re-read). What it forbids
for a product: commercial use of the SMPL parts without the Meshcapade licence. Action and cost: free registration for research evaluation;
commercial price unknown.
