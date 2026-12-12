# Evaluation record: physhmr

## Candidate

- Source: PhysHMR, "Learning Humanoid Control Policies from Vision for Physically Plausible Human Motion Reconstruction", Qiao Feng,
  Yiming Huang, Yufu Wang, Jiatao Gu, Lingjie Liu (arXiv 2510.02566, SIGGRAPH Asia 2025), code https://github.com/fengq1a0/physhmr,
  project page https://fengq1a0.github.io/projects/physhmr/index.html.
- Pinned version: repository `fengq1a0/physhmr` at commit `c58cc3a491aec9e61e99e136f63a310555e4f79e` (shallow clone, 2026-12-11).
- Checkpoints (Google Drive ids from `download_data.sh`, fetched with `gdown` without any login on 2026-12-12), sha256:
  PhysHMR model `Humanoid_00067500.pth` (234 MB) `7f1a8d0c212883b56ff9910b827d647f5b5e5bfe44e37bda215072166d6525b8`,
  PHC teacher `phc_3/Humanoid_00258000.pth` (439 MB) `6ba462b07542b4b45f00d1ccfbb3b1afb2427bd8c050c9f8360a76c0d3f9692b`,
  `phc_comp_3/Humanoid_00023501.pth` (268 MB) `98ed45fc91b7dd723fca121d20f250263899b658fd16949921d9ffd147fcbf52`;
  test data `AIST++_test.pkl` (1.34 GB) `aec3b9c9d756c5aa87e824215222133f47a7ba784392d02803a4461cdc8cb2a3`; PHC sample data
  `amass_isaac_gender_betas_unique.pkl` `96ef0daa385ff47fb5be350bac63cdfd1aa135642a6d42f1ec578c77fc5b5e78`,
  `amass_isaac_gender_betas.pkl` `9c289a027f74348599ad4ec75cf7d6a802a065d85e245cb7f4fd03088d95d20f`. `J_regressor.npy` is named in the README but
  has no download line in `download_data.sh`; only the visualiser reads it, so it was not fetched.
- Isaac Gym Preview 4: NVIDIA download link (`developer.nvidia.com/isaac-gym-preview-4`, redirects to a signed `developer.download.nvidia.com`
  URL, no login), 201 MB, sha256 `c51d77ac1144b91b356f439c7313d8d59468147e37187ebffe7cdbc3154fdb8f`.
- Environment: `data/work/eval/physhmr/venv` (uv, Python 3.8.20, torch 2.4.1+cu121, numpy 1.24.4, isaacgym Preview 4 editable with the README's
  `np.float` fix, hydra-core 1.3.8, rl-games 1.1.4, SMPLSim `b5c08720503ad5fff64050c4d289c42d947fcf8d`, smplx fork
  `a5b8e4ac14f79f3f33fd2cf2a16e6f507146b813`, chumpy `580566eafc9ac68b2614b64d6f7aaa84eebb70da`; 7.6 GB venv, 0.65 GB Isaac Gym, 0.85 GB
  downloads; `freeze.txt` next to it). SMPL v1.1.0 and SMPL-X v1.1 model files copied (not modified) from `data/work/eval/smpl-models/` into
  `physhmr/src/data/smpl/` under the names the README asks for. Note: `import isaacgym` works only with `LD_LIBRARY_PATH` pointing at the
  uv Python's `lib` directory (libpython3.8). The repository's `phc/run_hydra.py` does not run under `python -I` (it imports `env.util` from
  the script directory), so it runs without `-I`; it reads only the files listed above.

## Question

Own component: `tools/foot_planting.py`, `tools/foot_pose.py`, `tools/gait_*.py` (register row `physhmr`). Deciding measure: contact
slip, planted share, steps in human range (`tools/gait_report.py`, `tools/nature_report.py` on the 027/028 scenes). Threshold class B.

## Method

1. Read the repository: README, `download_data.sh`, `scripts/test.sh`, `scripts/data_process/preprocess_physhmr.py`, `requirements.txt`, the licence files.
2. Built the environment (above) after the owner released the machine and the SMPL / SMPL-X files were placed on disk. `import isaacgym`,
   `torch.cuda.is_available()` (True) and `gymapi.Gym` work on this machine (RTX A2000 8 GB, driver 13.5).
3. Fetched all checkpoints and the data the test config reads (`sample_data/amass_isaac_gender_betas_unique.pkl`, found by running into the missing file).
4. Read what the model consumes. The data file (`AIST++_test.pkl`, 3233 clips of 100 frames) has, per clip: `img_feat` (100 x 512),
   `kp2d` (100 x 12 x 4), `camera`, `pose_aa`, `pose_quat_global`, `root_trans_offset`, `poses_g`, `trans_g`, `gender`, `scale`. The only
   converter, `scripts/data_process/preprocess_physhmr.py`, takes the output directory of **GVHMR** (`hmr4d_results.pt`: the feature
   `pred_context` and the SMPL parameters) **and the output directory of TRAM** (`camera.npy`, `hps/hps_track_0.npy`). So a run on our video needs
   both of the other candidates `gvhmr` and `tram` to have run on that video first.
5. Smoke test of the shipped test configuration (`scripts/test.sh`, with 8 AIST++ clips and 8 environments instead of 4200 clips and 512
   environments, written as `run_test.sh` in the environment directory) was queued behind the shared GPU lock (about 14 other jobs were waiting). A CPU-only run does not exist: with `CUDA_VISIBLE_DEVICES` empty the task fails in `to_torch` ("No CUDA
   GPUs are available"), the repository's task code needs a CUDA device.

## Results

No measurement of the candidate's output exists. What is established:

| Needed | State on 2026-12-12 |
|---|---|
| SMPL and SMPL-X model files | on disk (owner), copied in |
| Checkpoints and test data | all downloaded without login, hashes above |
| Python 3.8, torch 2.4.1 cu121, Isaac Gym, requirements | installed and importable; Isaac Gym runs on the RTX A2000 as far as `gymapi` goes |
| Shipped test run (8 clips, 8 environments) on this card | not finished at hand-back: queued behind the shared GPU lock, output `data/work/eval/physhmr/test8.log` |
| GVHMR output and TRAM output for one of our scenes (inputs of the preprocess script) | do not exist yet: no `hmr4d_results.pt`, `camera.npy` or `hps_track_0.npy` anywhere under `data/work/eval/` |

Even with the data, the candidate would not refine our poses. It replaces the whole reconstruction (video features in, a simulated SMPL
humanoid out), so the comparison would be PhysHMR (via GVHMR and TRAM) against `tools/veo_body.py` plus our gait stages on the same video, not
a post-process of our output. The nearest measurable stand-in for "a physics controller that follows a given kinematic reference" is
ProtoMotions' pretrained tracker, measured on our poses in `records/protomotions.md`: it could not follow our reference
(34 of 35 clip runs fell within 0.4 to 12.6 s, none of the runners lasted longer than 5.6 s), the same direction as the PhysHMR authors' own remark, quoted in the research report, that
tracking controllers can amplify noisy input.

## Migration cost

Measured so far: setting up the environment took about 30 minutes of wall time from the first command to a working import (7.6 GB venv, 1.5 GB data
and checkpoints), with two pitfalls (the `chumpy` git dependency needs a non-isolated build; `phc/run_hydra.py` needs the script directory on
the path). It adds Python 3.8, torch 2.4.1 cu121, Isaac Gym (proprietary), PHC, `smpl_sim`, `human_body_prior`, `rl-games==1.1.4` and about 25 further
requirements, a second and third Python environment next to the pipeline's own (GVHMR and TRAM each have their own), SMPL model files, and it
runs only on an NVIDIA GPU. The output is an SMPL-skeleton motion, so our MHR / 20-joint pipeline would need a converter in both directions.

## Decision

BLOCKED: the inputs of the PhysHMR preprocess script, GVHMR and TRAM output on one of our scenes, do not exist yet (they come from the
`gvhmr` and `tram` records, which are queued on the same GPU), and the shipped smoke run has not been through the shared GPU lock. This is not
a licence or account blocker any more: everything PhysHMR itself needs (SMPL files, Isaac Gym, all checkpoints) is on disk and imports.
Nothing was measured, so there is no number for contact slip, planted share or steps in range. When the GVHMR and TRAM outputs of one
scene exist, the next step is `preprocess_physhmr.py` on them, then `run_test.sh` with `MOTION=` that file, then the 027/028 measures against
`veo_body`. Expectation from `records/protomotions.md`: a tracker that cannot follow noisy football poses will not clean them; the likely
outcome is KEEP OWN, with a large migration cost (three extra environments, one of them proprietary).

## Licence

No licence file at the top level of the repository (`THIRD_PARTY_LICENSES/PHC_BSD-3-Clause-Clear.txt` covers the PHC code it builds
on: "BSD 3-Clause Clear License", Carnegie Mellon University and NVIDIA). Without a licence file the PhysHMR code is all rights reserved
(register treats it so). Cost or action: ask the authors for a licence before any productive use. Isaac Gym Preview 4 is NVIDIA
proprietary software (the download needs acceptance of its licence terms on the NVIDIA page); SMPL and SMPL-X are non-commercial research licences
(commercial use only through Meshcapade, price unknown).
