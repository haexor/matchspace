# Evaluation record: tram

## Candidate

- Source: https://github.com/yufu-wang/tram (TRAM, ECCV 2024)
- Pinned commit: `4861c112f3c148201326680a50c9199650da6088` (shallow clone in `data/work/eval/tram/src`, default-branch head on 2026-12-11)
- Checkpoints: the human-mesh model of TRAM is `vimo_checkpoint.pth.tar` (VIMO, the temporal HMR network, ViT-H backbone) from
  `scripts/download_models.sh`, hosted on Google Drive (file id `1fdeUxn_hK4ERGFwuksFpV_-_PHZJuoiW`). It could NOT be downloaded (see Decision).
  Not downloaded either: `droid.pth`, `camcalib_sa_biased_l2.ckpt` (Drive), `DEVA-propagation.pth` and `sam_vit_h_4b8939.pth` (public hosts);
  these belong to the camera / tracking steps, which are not needed for a static camera with our own boxes.
- Body model: the neutral SMPL model from the SMPLify package (supplied by the coordinator in `data/work/eval/smpl-models/`) would have been
  enough (`data/smpl/SMPL_NEUTRAL.pkl` is the only SMPL file `lib/models/smpl.py` loads; the extra regressors `J_regressor_extra.npy`,
  `J_regressor_h36m.npy`, `smpl_mean_params.npz` are in the repository's own `data/smpl/`).
- Environment: `data/work/eval/tram/` holds only the clone; no venv was built because the one required checkpoint is unobtainable.

## Question

Own component: the body-pose step, `tools/veo_body.py` (SAM 3D Body, MHR70 points per person and frame, boxes from the player's path) with the
downstream chain `tools/body_pose.py`, `tools/scene_poses.py`. Deciding measure (register row `tram`): `tools/motion_report.py` joint-range
violations, contact slip, planted share, `tools/fidelity_*.py`, split by player distance. Threshold class B: improve the report numbers by at
least a quarter of the remaining gap to the target of the feature that set it, on near and on far players, with nothing else worse.

## Method

Planned: VIMO (`lib/models/hmr_vimo.py`) on the same path-derived player boxes as the own pipeline, 16-frame windows per player, then the
SMPL camera-frame result converted to the `*.body.npz` schema and measured by the unchanged own chain (the procedure that was carried out for
WHAM, see `records/wham.md`). TRAM's camera step (masked DROID-SLAM) is not needed for a static camera; only the VIMO human step would run.

What was tried to obtain the checkpoint (2026-12-11):

1. `uvx gdown <file id>` for the VIMO file: "Cannot retrieve the public link of the file. You may need to change the permission to 'Anyone
   with the link', or have had many accesses."
2. A direct request to `https://drive.usercontent.google.com/download?id=1fdeUxn_hK4ERGFwuksFpV_-_PHZJuoiW&export=download&confirm=t` answers HTTP 302 to
   `https://accounts.google.com/ServiceLogin?...` (a Google sign-in), i.e. the file is not shared publicly any more; `camcalib_sa_biased_l2.ckpt`
   behaves the same. In the same session the WHAM checkpoints on Drive answered normally (HTTP 206), so this is specific to these files, not to
   the network.
3. No other source was tried (instruction: no other download sources, no credentials).

## Results

None. Without the VIMO weights the network cannot run and no number of the candidate exists.

## Migration cost

Not measured. If it ever won, the cost would be that of WHAM's (a second environment with torch and timm, a SMPL(-X) to MHR70 adapter of about
100 lines, the neutral SMPL file as a licensed asset), plus a 2.5 GB class ViT-H checkpoint.

## Decision

NOT RUNNABLE. Blocker: the TRAM/VIMO checkpoint `vimo_checkpoint.pth.tar` is on a Google Drive file that now requires a Google sign-in (HTTP 302
to `accounts.google.com/ServiceLogin`; gdown: "Cannot retrieve the public link of the file"). The SMPL neutral model is available and would have
been sufficient. To finish: the owner (or the TRAM authors, issue tracker of the repository) provides `vimo_checkpoint.pth.tar`; then the same harness as for
  WHAM applies (`data/work/eval/wham/`), about two hours of work. No statement about better or worse than the own pipeline is made.

## Reconstructing the local harness

No TRAM-specific runner was created because the required checkpoint could not be obtained. If it becomes available, create an isolated
environment under `data/work/eval/tram/`, adapt the path-derived player-box input and SMPL-to-MHR70 output conversion from the WHAM
evaluation harness under `data/work/eval/wham/`, and run the existing `motion_report.py` and fidelity measures named in this record.

## Licence

Code: MIT, Copyright (c) 2024 Yufu Wang (`data/work/eval/tram/src/LICENSE`, sha256 prefix 59c877cd). It needs the SMPL body model (non-commercial
research licence of the Max Planck Institute, per registered user; commercial use via Meshcapade, price not published) and third-party parts
with their own licences (DROID-SLAM BSD-3, SAM Apache-2.0, DEVA, BEDLAM-trained weights under the BEDLAM licence; not re-read here). What it
forbids for a product: commercial use of SMPL and of the BEDLAM-trained checkpoint without separate permission. Action and cost: free
registration for research; commercial price unknown.
