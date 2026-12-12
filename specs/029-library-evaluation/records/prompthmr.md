# Evaluation record: prompthmr

## Candidate

- Source: https://github.com/yufu-wang/PromptHMR (PromptHMR, CVPR 2025; video pipeline with world coordinates, PromptHMR-Vid)
- Pinned commit: `3b566b7dbb28ce506c7ea972c18693f4c705ce8c` (2026-01-28, default-branch head on 2026-12-11), shallow clone in `data/work/eval/prompthmr/src`
- Checkpoints obtained: `data/pretrain/config.yaml` (346 B). NOT obtained: the PromptHMR image checkpoint `checkpoint.ckpt` (Drive id `1uQwMCkkqtyQIwuBeWwE83XcOlISKbTHB`, Google Drive answers "too many users have viewed or downloaded this file recently"), the video head `phmr_vid` (Drive folder named in the README), camera calibration, DROID-calib, ViTPose-H and SAM ViT-H weights from `scripts/fetch_data.sh` (all Google Drive folders or `dl.fbaipublicfiles.com`). The BEDLAM2 video checkpoints `phmr_b1.ckpt`, `phmr_b1b2.ckpt`, `phmr_b2.ckpt` are offered on `download.is.tue.mpg.de`, which needs a Max Planck account login; the owner's login is not ours to use, so these are `BLOCKED: account login`. No hashes possible for the missing files
- Body models: SMPL-X neutral present under `data/work/eval/smpl-models/smplx/models/smplx/` (provided by the coordinator), expected by the repository at `data/body_models/smplx/SMPLX_NEUTRAL.npz`; not linked because no run was possible
- Environment: only the clone, 14 MB, in `data/work/eval/prompthmr/src`. No venv: `scripts/install.sh` expects conda, Python 3.11, torch 2.4.0+cu121 or 2.6.0+cu126, detectron2 (source build), `smpl-rs`, `gloss-rs`, `open3d`, `pyrender`, and for the world video pipeline prebuilt wheels (DROID-SLAM, Metric3D). Building this was not started, because the weights are the blocker and it would only have confirmed imports

## Question

Own component: the body-pose step `tools/veo_body.py` (SAM 3D Body, MHR70 points per person and frame, boxes from the player's path) with the downstream chain `tools/body_pose.py`, `tools/scene_poses.py`, `tools/pose_limits.py`. Deciding measure (register row `prompthmr`): `tools/motion_report.py` joint-range violations (feature 027 section), contact slip and planted share (`tools/gait_report.py`), `tools/fidelity_*.py`, split by player distance (near 90 px and above, mid 60 to 90 px, far below 60 px). Threshold class B: report numbers improve by at least a quarter of the remaining gap to the target of the feature that set it, on near and on far players, with nothing else worse. The open problem is the distant small player: in scene 705 the own boxes give a player height of median 61 px (5th to 95th percentile 50 to 92 px, 411 readings of every fourth frame, `data/work/eval/sapiens2/work/crops_s705.pkl`).

## Method

Planned: PromptHMR is promptable per image (boxes, masks or text as prompts, SAM-style), so our path boxes can be used as prompts directly, which is the closest of the SMPL candidates to how `tools/veo_body.py` works (`scripts/demo_phmr.py`: `load_model_from_folder`, `prepare_batch(img_size=896)`, SMPL-X output). The video variant adds a temporal head (GVHMR-derived) and a world-coordinate pipeline (SLAM, metric depth) that a static camera does not need. Plan: image mode per frame with the path boxes as prompts, SMPL-X output converted to the `*.body.npz` schema with the shared adapter, the unchanged own chain, `tools/motion_report.py` split by distance band, and optionally the video head for the temporal smoothness comparison.

What was prepared: `smplx-adapter/smplx_to_body.py` (shared with the GVHMR record: SMPL-X parameters to 70 MHR70 points, tested on the zero pose only) and `chain/run_chain.sh`. The same mapping caveat applies: joints outside the shared set (nose, ears, heels, toes) come from mesh landmarks and would be left out of the joint-range comparison.

Attempted download of the missing files (2026-12-11 and 2026-12-12 morning; no account, no credentials, no mirrors):

1. `gdown` on `checkpoint.ckpt` (id `1uQwMCkkqtyQIwuBeWwE83XcOlISKbTHB`): "Too many users have viewed or downloaded this file recently", no file bytes; repeated on 2026-12-12 morning and evening, same answer. `config.yaml` of the same folder came through, which shows the folder is reachable and only the large files are rate limited. A limit of the host, not an account wall.
2. The BEDLAM2 video weights on `download.is.tue.mpg.de` need the Max Planck account, so they were not requested.
3. Third-party copies of the weights exist on Hugging Face accounts; not used for the same reasons as in `gvhmr.md` (unverified pickles, redistribution against the licence, no-mirror rule).

## Results

None. Nothing could be run, so there is no number for the candidate on any distance band and no comparison with the own numbers is made.

| Item | Finding |
|---|---|
| Public code | cloned, licence file read (see Licence) |
| `checkpoint.ckpt`, video head, ViTPose-H, SAM ViT-H, calibration | not downloadable (Drive quota), tried on two days |
| BEDLAM2 video checkpoints | BLOCKED: account login (Max Planck), not used |
| Body model | SMPL-X present (provided) |
| Environment | not built (conda, detectron2, smpl-rs); no run to justify it |
| VRAM need | not measured. Image mode runs at 896 px with a SAM-style prompt encoder; unknown whether it fits next to other jobs on the 8 GB card |
| Player size in our video | scene 705: median 61 px, 95th percentile 92 px; the 896 px input means a 61 px player is a small part of the image the model sees (if full frames are fed) or is upscaled (if crops are fed); which one the demo does was not tested |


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

Not measured. Expected if it won: a second environment (conda, Python 3.11, torch 2.4 or 2.6, detectron2, smpl-rs and further packages; the world-video extras are not needed for a static camera), about 4 GB of checkpoints plus SAM ViT-H (2.5 GB), SMPL-X as a licensed asset, the SMPL-X to MHR70 adapter (written, unvalidated on real output), and dropping its world trajectory. Training code is not released, so the model could not be adapted to small players.

## Decision

NOT RUNNABLE. Blockers, by file: (1) `checkpoint.ckpt` (Drive id `1uQwMCkkqtyQIwuBeWwE83XcOlISKbTHB`) and the other Drive weights are refused with a quota error (Google side, clears by itself); (2) the BEDLAM2 checkpoints `phmr_b1.ckpt`, `phmr_b1b2.ckpt`, `phmr_b2.ckpt` need a Max Planck account login, BLOCKED: account login. The SMPL-X blocker of the first attempt is gone. To finish: retry the Drive ids later or let the owner download the folders in a browser into `data/work/eval/prompthmr/src/data/pretrain/`; then build the conda-style environment (about one hour of installs, detectron2 and smpl-rs are the risk), run the image mode on the 705 and nah-ki boxes under the GPU lock, convert and measure (about two hours). No statement about better or worse than the own pipeline is made from measurement. Prior expectation, labelled as an expectation and not measured: box prompts fit our setup better than GVHMR's clip-level design, but nothing in the paper or code is aimed at 50 to 90 px bodies, and the licence (below) would rule out product use without an agreement.

## Licence

Code and weights: `data/work/eval/prompthmr/src/LICENSE` (sha256 prefix b88061ff2b38): Meshcapade, "Non-Commercial Scientific Research Use Only" (single-user, non-transferable; commercial, pornographic, military and surveillance use prohibited; derivatives, retrained and fine-tuned models inherit the restriction; no redistribution to third parties without written permission). Plus SMPL-X (non-commercial research licence of the Max Planck Institute), the BEDLAM2 weights (separate Max Planck terms behind the login, not read), and the licences of the pipeline's parts (SAM, SAM2, Metric3D, DROID-SLAM, detectron2, ultralytics which is AGPL). What it forbids for a product: all commercial use. Action and cost: a Meshcapade commercial licence (price not published); the SMPL commercial licence is also via Meshcapade.
