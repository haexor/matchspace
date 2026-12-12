# Evaluation record: human3r

## Candidate

- Source: https://github.com/fanegg/Human3R (Human3R, a CUT3R backbone with Multi-HMR style SMPL-X heads, 4D humans and scene from video)
- Pinned commit: `402f2b2c7f20514e99cb42e4126c46b4ff75593f` (clone in `data/work/eval/human3r/src`, default-branch head on 2026-12-11)
- Checkpoint: `human3r_896L.pth`, 4,670,554,642 bytes, sha256 prefix 1c5d89077d773447, from the repository's own Hugging Face release (`faneggg/human3r`,
  public, no login). 1,167 M parameters; "All keys matched successfully" on load.
- Body model: SMPL-X neutral v1.1 from the files supplied by the coordinator (`data/work/eval/smpl-models/`), symlinked into the repository's
  expected model folder. `smpl_mean_params.npz`: the repository's own copy sits in a Drive folder that was not fetched; the standard file bundled in the
  already cloned TRAM repository (`data/work/eval/tram/src/data/smpl/`) was used instead (same standard SPIN file; not a separate download).
- Environment: `data/work/eval/human3r/venv` (Python 3.11, torch, numpy 1.26.4, roma, smplx, timm, hydra-core and the repository's other
  requirements; 6.0 GB; checkpoint 4.4 GB). The project environment was not touched.
- Deviations from the repository's demo, all in the Method: stubs for the optional renderers (gsplat, pyrender, pyvista, viser), `torch.load` with
  `weights_only=False`, the CUDA RoPE kernel (`curope`) not built so the repository's pure PyTorch fallback runs with a patch (`rope_patch.py`: the
  fallback fails for the pose-token position -1; the patch uses the absolute position and the sign for the sine), per-player crops instead of whole frames.

## Question

Own component: the body-pose step, `tools/veo_body.py` (SAM 3D Body, MHR70 per person and frame, boxes from the player's path) with the unchanged
chain `tools/body_pose.py`, `tools/scene_poses.py`, `tools/pose_limits.py`. Does Human3R's SMPL-X posture, fed through the chain, beat it on
joint-range violations, contact slip and planted share (`tools/motion_report.py` family), split by player distance? Class B: improve by at
least a quarter of the remaining gap on near AND far players, nothing else worse; a tie or a loss is KEEP OWN. The open problem is the distant
small player (scene 705: median 61 px).

## Method

Human3R is a recurrent video model that expects whole frames with people at normal size. At 61 px a player would be about 15 to 27 px in the model
input, so the test uses per-player crops (the same crop idea as the own SAM step, same boxes): for each row (player, frame, lens, box) of the own
`*.body.npz`, a 512 x 384 crop (4:3, box height about 2/3 of the crop, cubic interpolation); the crops of one player in frame order are the views of
one recurrent forward in chunks of 25 views (state reset between chunks). Per view the person nearest the crop centre is kept (several are often
in the crop: 880 views had one person, 285 two, 39 three, 438 none on scene 705). Joints: the repository's SMPL-X layer (neutral), 127 joints in the
camera of the view (`data/work/eval/human3r/run_h3r.py`).

Conversion (`to_body_npz.py`; first version kept as `to_body_npz_landmarks.py`): the model's depth and translation are not consistent with the crop
geometry (it places the person at about 1.6 m), so the joints are turned about the camera origin by the minimal rotation that takes the ray through
the centre of the 22 body joints to the ray through the box centre of the real lens camera, and moved along that ray until the nose to ankle-middle
extent equals 0.88 of the player height of the box; directions are kept as read. SMPL-X joints to MHR70 slots: pelvis from hips; hips 1/2, knees 4/5,
ankles 7/8, neck 12, shoulders 16/17, elbows 18/19, wrists 20/21, nose 55, ears 59/58, toes 60,61 and 63,64 (big, small), heels 62 and 65 (landmark
vertices of SMPL-X). `kp2d = f * xy / z + lens centre`, `cam_t = 0`. Then the unchanged chain (`tools/veo_scene.py`, own tracking), as for WHAM
(see `records/wham.md`, same measure script `data/work/eval/wham/measure.py`, same far / mid / near split by box height: far under 60 px, mid 60 to 85,
near 85 and above). Where Human3R found no person (27 % of views on scene 705, 34 % on far players) the chain falls back exactly as it does for
SAM readings that are missing; nothing was filled in by hand.

Bias to state. (a) The SMPL-X toe and heel landmark vertices are laterally asymmetric in the model's own template (heel 2.4 cm outward on the left,
0.9 cm on the right, measured on the rest pose), which makes the left ankle read about 20 degrees more rolled than the right: ankle eversion
exceeds the limit in nearly all read frames. A second conversion from the skeleton (ankle to ball-of-foot joint) removed the asymmetry but pitches
the foot (excess up to 60 degrees), so neither version gives a clean foot. Joint-range numbers with all joints are therefore not used; without the
ankle joints see the table. Planted share and slip barely changed between the two versions (far planted jog 0.161 with landmarks and 0.203 with the
skeleton foot; the landmark version is reported). (b) Crops in a recurrent model: each crop is a new view of a different camera, which a
video model with a camera head does not expect; the person's own motion is what is wanted, so this is a choice of this test and not a rule of the
method. (c) Samples are small: scene 705 frames 0 to 99, 17 measured players (far 9, mid 5, near 3); scene nah only a subset, 11 players for frames 0 to 49
(far 3, mid 2, near 5), because of run time. Fifty frames is short for planted-share bands. `tools/fidelity_*.py` could not be run in this worktree
(needs the built viewer and looks): NOT MEASURED.

Cost: weights on the card 4,469 MiB (fp32), peak 4,951 to 4,956 MiB in every run (card 8 GB; it fits only when no other large job holds the card);
load 10 s on the card (CPU load alone peaks at about 8.9 GB resident). About 1.2 s per view on a shared card (1,642 views in 1,939 s; 525 views in
618 s), order of magnitude. The first CPU attempt (fp32) loaded but was not run to completion.

## Results

Scene 705 (frames 0 to 99), own SAM chain versus Human3R through the same chain; planted-share target (jog) 0.38:

| Measure | group | own | Human3R | target |
|---|---|---|---|---|
| planted share jog | far (9 players) | 0.194 | 0.161 | 0.38 |
| planted share jog | mid (5) | 0.312 | 0.191 | 0.38 |
| planted share jog | near (3) | 0.353 | 0.276 | 0.38 |
| knee jitter (deg) | far / near | 4.24 / 6.14 | 5.91 / 7.80 | lower |
| ankle jitter (deg) | far / near | 6.76 / 7.67 | 9.05 / 12.50 | lower |
| slip median | far / near | 0.363 / 0.336 | 0.315 / 0.487 | lower |
| contact slip median | far / near | 0.075 / 0.030 | 0.056 / 0.056 | lower |
| raw joint-range share, without ankle joints | far / mid / near | 0.000 / 0.000 / 0.000 | 0.000 / 0.003 / 0.004 | 0 |
| views without a person | far / mid / near | 0 | 34 % / 25 % / 9 % | 0 |

Scene nah, 11-player subset, frames 0 to 49 (far 3, mid 2, near 5 players):

| Measure | group | own | Human3R | target |
|---|---|---|---|---|
| planted share jog | far | 0.319 | 0.262 | 0.38 |
| planted share jog | mid | 0.394 | 0.000 | 0.38 |
| planted share jog | near | 0.345 | 0.236 | 0.38 |
| knee jitter (deg) | far / near | 3.56 / 5.18 | 5.72 / 6.30 | lower |
| ankle jitter (deg) | far / near | 4.59 / 6.07 | 7.75 / 6.68 | lower |
| contact slip median | far / near | 0.000 / 0.050 | 0.055 / 0.247 | lower |
| raw joint-range share, without ankle joints | far / mid / near | (own, all players) 0.000 / 0.000 / 0.003 | 0.000 / 0.000 / 0.017 | 0 |

Reading: on the distant players Human3R does not move the planted share toward the target (scene 705 far 0.194 to 0.161, nah far 0.319 to 0.262)
and is rougher (knee jitter far 4.24 to 5.91 on scene 705, 3.56 to 5.72 on nah); on near players it is worse in planted share and jitter on both
scenes. The slip and contact-slip changes on scene 705 far are small and point both ways. It misses the person in a third of the far crops. None of
the differences is in the direction of "better by a quarter of the gap"; the samples are small (3 to 9 players per group), so the size of the
"worse" differences is indicative only.

## Migration cost

Estimated, not measured: a 4.4 GB checkpoint and 6 GB environment, a SMPL-X asset under its own licence, an adapter (the two conversions here, about
150 lines), and crop batching; the model needs 5 GB of the 8 GB card for a forward, which rules out running next to the other card users, and the
RoPE CUDA kernel would have to be built for the pose tokens. About 1.2 s per player-frame (shared card) is about 3 times the WHAM stack.
Several days to a production-quality wrapper, if it ever won.

## Decision

KEEP OWN. Planted share on the far players does not improve on either scene (scene 705 0.194 to 0.161, nah 0.319 to 0.262, target 0.38), near players
get worse (planted jog 0.353 to 0.276 and 0.345 to 0.236), and knee and ankle jitter are higher in every group (far knee 4.24 to 5.91; near ankle 7.67
to 12.50). Nothing is borderline: no group of the primary measures improves by a quarter of the gap. The joint-range comparison with all
joints is dominated by a foot-landmark asymmetry of the SMPL-X template and is not used; without the ankle joints it is zero or near zero for
both. Fidelity renders NOT MEASURED. Not tested, so not claimed: Human3R on whole frames at larger scale, its world-grounded trajectory (the
own chain takes position from the track), and any other crop size.

## Licence

Code and weights: the repository's `LICENSE` (sha256 prefix 53039195) is CC BY-NC-SA 4.0 for the CUT3R-derived parts plus the NAVER licence of
Multi-HMR (non-commercial, research). Needs SMPL-X (non-commercial research licence of the Max Planck Institute for Intelligent Systems; commercial use
via Meshcapade, price not published). What it forbids for a product: all commercial use of code, checkpoint and SMPL-X without separate permission;
share-alike on derivatives of the CUT3R parts. Action and cost: not usable in a commercial product without negotiating with NAVER, the CUT3R authors
and Meshcapade; prices unknown. Licence is not a filter in this evaluation; the decision above is on the measurement.
