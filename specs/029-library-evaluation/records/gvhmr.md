# Evaluation record: gvhmr

## Candidate

- Source: https://github.com/zju3dv/GVHMR (GVHMR, world-grounded human motion recovery from video, SIGGRAPH Asia 2024)
- Pinned commit: `ee960bb6e2ea2d381aa97f08e9b71ef320b624b1` (2026-09-15, default-branch head on 2026-12-11), shallow clone in `data/work/eval/gvhmr/src`
- Checkpoints obtained: `dpvo/dpvo.pth` (14,167,743 B, sha256 prefix 30d02dc2b88a; optional visual odometry, not needed for the static camera) and `yolo/yolov8x.pt` (136,867,539 B, sha256 prefix c4d5a3f000d7). Obtained on the retry of 2026-12-12 evening (one attempt per file): `gvhmr/gvhmr_siga24_release.ckpt` (Drive id `1c9iCeKFN4Kr6cMPJ9Ss6Jdc3SZFnO5NP`, the GVHMR network itself), 163,508,011 B, sha256 prefix `4fae7da2de38`, loads on CPU with `weights_only=True` (247 state-dict tensors). Checkpoints still NOT obtained (Google Drive files named in `docs/INSTALL.md`): `hmr2/epoch=10-step=25000.ckpt` (`1X5hvVqvqI9tvjUCb2oAlZxtgIKD9kvsc`, image features), `vitpose/vitpose-h-multi-coco.pth` (`1sR8xZD9wrZczdDVo6zKscNLwvarIRhP5`, 2D keypoints). No hashes possible for the missing files
- Body models: SMPL-X neutral, male and female `.npz` linked from `data/work/eval/smpl-models/smplx/models/smplx/` into `src/inputs/checkpoints/body_models/smplx/` (provided by the coordinator, originals untouched). The SMPL (not X) files in `body_models/smpl/` were not linked: the demo path (`tools/demo/demo.py`) uses SMPL-X only
- Environment (built, `data/work/eval/gvhmr/venv`, about 6 GB with the clone): Python 3.10, torch 2.3.0+cu121, pytorch3d 0.7.6 wheel, numpy 1.23.5, timm 0.9.12, lightning, hydra, ultralytics 8.2.42, pycolmap, lapx, cython_bbox, wis3d; chumpy dropped (the SMPL-X `.npz` files do not need it). Verified on CPU: `hmr4d.utils.preproc` imports, and the GVHMR network builds from its hydra config with 40.85 M parameters (`DemoPL`) with SMPL-X neutral loaded. Weights could not be loaded

## Question

Own component: the body-pose step `tools/veo_body.py` (SAM 3D Body, MHR70 points per person and frame, boxes from the player's path) with the downstream chain `tools/body_pose.py`, `tools/scene_poses.py`, `tools/pose_limits.py`. Deciding measure (register row `gvhmr`): `tools/motion_report.py` joint-range violations (feature 027 section), contact slip and planted share (`tools/gait_report.py`), `tools/fidelity_*.py`, split by player distance (near 90 px and above, mid 60 to 90 px, far below 60 px). Threshold class B: report numbers improve by at least a quarter of the remaining gap to the target of the feature that set it, on near and on far players, with nothing else worse. The open problem is the distant small player: in scene 705 the own boxes give a player height of median 61 px (5th to 95th percentile 50 to 92 px, 411 readings of every fourth frame, `data/work/eval/sapiens2/work/crops_s705.pkl`).

## Method

Planned: GVHMR takes a video and a track of one person (ViTPose-H 2D keypoints, HMR2 image features and its own transformer over the whole clip, with a static-camera switch) and returns SMPL-X parameters per frame (camera frame and a gravity-aligned world frame). One run per tracked player with the own path boxes as the track and the static camera switch, then a converter from SMPL-X to the `*.body.npz` schema of `tools/body_pose.py` (`kp3d` MHR70 in model-camera axes, `kp2d`, `cam_t`, `focal`, `box`, `lens`, `ids`), the unchanged own chain (`tools/veo_scene.py` swapped body file, no Veo input), then `tools/motion_report.py`, split by distance band.

What was prepared (all git-ignored, under `data/work/eval/`):

- `gvhmr/gvhmr_run.py`: phases `crops`, `pose`, `feats`, `net`, `conv` for scenes 705, nah and wurf. It uses the repository's own helpers (`get_bbx_xys_from_xyxy` with the 1.2 enlargement, `crop_and_resize`, `estimate_K`, `VitPoseExtractor`, `Extractor`, `DemoPL.predict`). Only the adapter part was run, the rest could not be, because the three network files are missing.
- `smplx-adapter/smplx_to_body.py`: SMPL-X parameters to the 70 MHR70 points (hips, knees, ankles, shoulders, elbows, wrists, neck from the SMPL-X joints; nose, eyes, ears, heels and toes from SMPL-X vertex landmarks). Tested on the zero pose only: shapes, handedness (person's left is +x in rest pose) and landmark presence. Mapping note: because the 70 points are derived from a different skeleton, joint-range and slip numbers would partly measure the mapping. The comparison would therefore be made on joints both skeletons share (hips, knees, ankles, shoulders, elbows, wrists) and slip on the ankle and heel, and the own chain's `pose_limits` clamps apply equally to both.
- `chain/run_chain.sh` for the body swap run. Lesson for whoever runs it: `pose_fit.fit` needs CUDA, so it must run under the GPU lock without clearing `CUDA_VISIBLE_DEVICES`.

Attempted download of the files (2026-12-11 evening, 2026-12-12 morning, midday and evening; no account, no credentials, no mirrors):

1. `gdown` on each of the three Drive file ids above and the `drive.usercontent.google.com` endpoint: every attempt answers that the file quota is exceeded ("Quota exceeded", Google's "too many users have viewed or downloaded this file recently"), no file bytes. Three attempts on three separate occasions, same answer. This is a limit on the host's side that clears by itself after some time; it is not an account wall.
2. Unofficial copies of these checkpoints exist on Hugging Face accounts of third parties. They were not used: they are unverified pickle files (a `.ckpt` loads arbitrary code), redistributed against the non-commercial licence of the authors, and the coordinator's rule is no mirrors.

## Results

None. The GVHMR network cannot be run without its weights, so there is no number for the candidate on any distance band and no comparison with the own numbers is made. The only candidate-side facts are the ones in the table.

| Item | Finding |
|---|---|
| Environment | built, imports verified, network instantiates (40.85 M parameters), CPU only |
| GVHMR weights | obtained on the evening retry of 2026-12-12 |
| HMR2 and ViTPose-H weights | not downloadable (Drive quota exceeded), three attempts on three occasions, refused again on the evening retry |
| Body model | SMPL-X present (provided), adapter to MHR70 written and tested on zero pose only |
| VRAM need | not measured; ViTPose-H alone measured elsewhere in this evaluation at 1.70 GiB peak (own `tools/veo_keypoints.Estimator`, huge model) |
| Player size in our video | scene 705: median 61 px, 95th percentile 92 px; GVHMR crops the enlarged box to 256 x 256 px for HMR2 (and 256 x 192 for ViTPose-H), so a 61 px player is upscaled by a factor of about 3.5 before the networks see it (from reading `hmr4d/utils/preproc`, not measured) |


Own baseline, measured on copies of the stored scenes with `tools/motion_report.py` (no candidate involved; this is what a candidate would have to beat), split by player height in px:

| Scene | Band | Players | Median height | Contact slip median (m/s) | Planted share (walk, jog) | Steps median |
|---|---|---|---|---|---|---|
| 705 | far, under 60 | 6 | 56 | 0.221 | 0.347 | 57 |
| 705 | mid, 60 to 90 | 8 | 66 | 0.201 | 0.383 | 64 |
| 705 | near, 90 and above | 3 | 93 | 0.221 | 0.365 | 51 |
| nah-ki | far | 4 | 54 | 0.242 | 0.410 | 24 |
| nah-ki | mid | 6 | 81 | 0.308 | 0.359 | 22 |
| nah-ki | near | 8 | 128 | 0.142 | 0.411 | 22 |

Joint-range violation share of the own chain: 0.678 % of player-frames on scene 705 (largest 88.2 degrees), 0.66 % on nah-ki (largest 11.8 degrees, 33 player-frames). These are the numbers a candidate must be compared with; no candidate number exists (see Results).

## Migration cost

Not measured. Expected if it won: a second environment (the built one: Python 3.10, torch 2.3.0+cu121, pytorch3d wheel, about 6 GB including the clone, plus about 3 GB of checkpoints), SMPL-X as a licensed extra asset, one run per player (single-person model), the SMPL-X to MHR70 adapter (written, about 100 lines, needs validation against real output), and a decision about its world trajectory, which the own chain would drop because position comes from the track. The 25 fps scene frames against the model's 30 fps training rate would need a resampling choice.

## Decision

NOT RUNNABLE. Blocker: two of the three checkpoints are only offered on Google Drive and the host still refuses them with a file quota error (`hmr2/epoch=10-step=25000.ckpt` id `1X5hvVqvqI9tvjUCb2oAlZxtgIKD9kvsc`, `vitpose/vitpose-h-multi-coco.pth` id `1sR8xZD9wrZczdDVo6zKscNLwvarIRhP5`); the third, `gvhmr_siga24_release.ckpt`, came through on the last retry but cannot run without the image features and keypoints of the other two (the model input is HMR2 features plus ViTPose-H keypoints). The body model blocker of the first attempt is gone since the coordinator supplied SMPL-X. To finish: retry the three ids later (the quota resets by itself) or let the owner download the Drive folder in a browser and place the files under `data/work/eval/gvhmr/src/inputs/checkpoints/gvhmr/`, `hmr2/` and `vitpose/`; after that the remaining work is about one to two hours: run `gvhmr_run.py`, convert, run the chain under the GPU lock, measure. No statement about better or worse than the own pipeline is made from measurement. Prior expectation, labelled as an expectation and not measured: a single-person model whose keypoint front end and image features are trained on large persons gives no reason to expect a gain at 50 to 90 px, where the own SAM readings already work on the same pixels; and the licence (below) would rule out product use without an agreement even if it won.

## Licence

Code and weights: `data/work/eval/gvhmr/src/LICENSE` (sha256 prefix 57c994b34175): Zhejiang University, "educational, research and non-profit purposes only"; any modification must be open source and prohibited for commercial use; commercial use by email to the authors (xwzhou@zju.edu.cn). Plus SMPL-X (non-commercial research licence of the Max Planck Institute; the files came through the owner's registration), plus the licences of the bundled third-party checkpoints (ViTPose, HMR2, YOLOv8 which is AGPL). What it forbids for a product: any commercial use. Action and cost: separate agreement with Zhejiang University (price not stated) and a commercial SMPL licence via Meshcapade (price not published).
