# Evaluation record: protomotions

## Candidate

- Source: NVlabs ProtoMotions 3 (https://github.com/NVlabs/ProtoMotions), pretrained physics-based motion tracker.
- Pinned version: commit `ad3be4df7d0841c30d2cb1e26d2a60262ce43b6d` (shallow clone, 2026-12-11), `protomotions` 3.1.0.
- Checkpoint: `data/pretrained_models/motion_tracker/anatomic_soma_bones_fsq/inference_last.ckpt` ("Anatomical SOMA BONES-SEED FSQ tracker",
  the one released tracker whose card says "verified in MuJoCo"), sha256 `c13e56e85494f8c93fe9eed5b07cadef7281c2eb1188231755f858e1d0f340f0`
  (114,675,901 bytes; the repository stores it in Git LFS, fetched from the LFS media URL of the pinned commit, hash equals the pointer's
  `oid`). Mini motion pack for the sanity run: `data/motion_for_trackers/anatomic_soma_bones_seed_mini.pt`, sha256
  `8694871c8dc85f707ef2deda31583811f01ab765d10f9f6dbdcb039105b445ac`.
- Environment: `data/work/eval/protomotions/venv` (Python 3.10, `uv`; torch 2.14.1 CPU build, mujoco 3.17.0, ProtoMotions installed
  editable with the `mujoco` extra; 100 packages, 1.7 GB venv, 230 MB source). Clone in `data/work/eval/protomotions/src`.
  No GPU used: the backend is MuJoCo (CPU, one environment). The tracker was trained in IsaacLab; IsaacLab (Isaac Sim) and Newton
  were not installed (the card: "Newton and IsaacGym were not evaluated").
- Own scripts (git-ignored, `data/work/eval/protomotions/work/`): `export_player.py` (one player's joints out of a scene),
  `build_reference.py` (IK of our 20 joints onto the 52-hinge SOMA humanoid with MuJoCo, writes a ProtoMotions motion file),
  `run_tracker.sh` (runs the tracker), `analyze.py` (own versus IK reference versus simulated, with the report measures of `tools/`).

## Question

Own component: `tools/foot_planting.py`, `tools/foot_pose.py`, `tools/gait_*.py` (register row `protomotions`). Question: can a physics
tracker take our noisy, video-derived poses and return motion that is more natural by the 027/028 measures (contact slip, planted
share, steps in human range, joint range, crouch), i.e. physically consistent feet and balance? Threshold class B: improve at least a
quarter of the remaining gap to the 027/028 targets, on near and far players, nothing else worse.

## Method

1. Sanity run of the shipped tracker on the shipped mini pack in MuJoCo
   (`inference_agent.py --simulator mujoco --headless --num-envs 1 --full-eval`).
2. A bridge from our poses to the tracker's input. The tracker consumes the 53 bodies of the anatomical SOMA humanoid
   (positions, rotations, velocities, 52 hinge angles at 30 fps). Our poses are 20 joint positions. `build_reference.py`
   scales a player to the humanoid (leg length ratio 1.11 to 1.28), rebuilds the targets with the humanoid's bone lengths along
   our bone directions, solves each frame by damped least-squares inverse kinematics on the MuJoCo model (joint limits of the model,
   warm start from the previous frame), optionally low-passes the result (3 to 6 Hz), snaps the lowest sole onto the ground in
   stance frames and writes positions, rotations, velocities and foot contacts. Inverse-kinematics residual: 8 mm
   mean on versions D to F (3 to 5 cm in versions A to C; 18 to 21 mm in version G, which uses a stronger posture prior).
3. Control for the bridge: the same bridge applied to two real mocap clips of the mini pack (walk, jog; joints read out of the
   humanoid, then IK again) must still be trackable.
4. Our poses: the 028 US1 candidate scenes (`veo-szene-705-028-us1`, `veo-szene-nah2-ki-028-us1`, the latest own motion of the
   028 work), 5 runners (jogging 2.0 to 3.9 m/s: 705 own-15, own-2, opponent-42; nah2-ki opponent-66, own-7) and 5 walkers
   (1.06 to 1.52 m/s, 705 opponent-4, opponent-11, opponent-14, own-12, own-19); full clips of 12 to 25 s.
5. Measures on the simulated motion, mapped back to our 20 joints and unscaled (`analyze.py`): the report measures of
   `gait_measure.player_gait` (contact slip, standing-ankle slip, planted share, bounce), `joint_ranges` (share of frames beyond a
   range, largest excess), crouch share and the count of gait measures with 90 % of steps inside (`gait_nature`), compared on the frames
   the simulation survived, for three versions of the same frames: own (our motion), IK reference (what the tracker was asked to
   follow), simulated. Pelvis and ankle position error between simulated and reference.
6. Anything that favours a side: the bridge is mine and position-only (a video pose has no limb twist; twist and wrist, head and
   foot rolls come out of the IK prior), the humanoid has other proportions and joint limits than the human table of 027, MuJoCo is not
   the training simulator, the machine was at load average 35 to 57 on 24 cores.

## Results

Sanity run and control (the pipeline is sound):

| Run | Result |
|---|---|
| shipped mini pack, 10 BONES-SEED clips, 1743 frames, MuJoCo | success 10 of 10, mean body position error 4.4 cm (max 14.6 cm; the card says 4.5 cm and 14 cm); wall time 3 min 16 s on about 15 busy cores for 58 s of motion |
| two mini-pack clips (walk, jog) through my IK bridge, then tracked | success 2 of 2, mean error 3.8 cm, max 12.2 cm (IK residual 5 to 6 mm) |

Our poses, frames survived before the tracker's failure rule fired (any body more than 0.5 m off the reference), 30 fps, versions of
the bridge in the order tried (clip lengths 749 frames for 705, 358 for nah2-ki):

| Bridge version | runners: opponent-42, own-15, own-2 (705), opponent-66, own-7 (nah2-ki) | walkers: opponent-11, opponent-14, opponent-4, own-12, own-19 |
|---|---|---|
| A: scaled joints as targets, 6 Hz low-pass | 121, 13, 121, 113, 89 | |
| B: targets with the humanoid's bone lengths, IK 20 iterations | 121, 12, 168, 11, 91 | |
| C: B plus per-frame ground snap | 121, 13, 166, 11, 91 | |
| D: C plus mid-hip as pelvis target (the first versions pitched the pelvis) | 121, 13, 121, 13, 89 | |
| E: D plus the sole offset of the mocap (1.8 cm) | 121, 13, 121, 64, 88 | |
| F: E, walkers only | | 378, 17, 103, 201, 140 |
| G: F with 3 Hz low-pass and a stronger posture prior | | 379, 40, 139, 600 (completed), 143 |

35 clip runs, 1 completed (own-12, the slowest walker, 600 of 749 frames counted as success by the evaluator's mean-error rule; no
other run came near the end). Survival in the 34 failed runs: 0.4 to 12.6 s (runners at most 5.6 s). The failures start at the feet: first the swinging foot is 20 to 40 cm
off, then the body follows.

Measures on the frames that survived (walkers, version G, 3 Hz; 4 clips with at least 45 frames; "own" here is our motion on the same
frames, measured by the same script, so its slip is not the report's scene median):

| Clip (frames) | version | contact slip m/s | ankle slip m/s | planted share l/r (walk) | frames beyond a joint range | crouch of frames | jitter knee / ankle (cm per frame) |
|---|---|---|---|---|---|---|---|
| opponent-11 (379) | own | 0.00 | 0.15 | 0.50 / 0.46 | 0.0 % | 2 % | 2.9 / 3.1 |
| | IK reference | 0.18 | 0.20 | 0.52 / 0.48 | 0.0 % | 1 % | 0.8 / 1.3 |
| | simulated | 0.12 | 0.34 | 0.59 / 0.54 | 24.0 % (27° deepest) | 28 % | 1.4 / 1.9 |
| opponent-4 (139) | own | 0.17 | 0.28 | 0.28 / 0.37 | 0.0 % | 12 % | 2.8 / 4.3 |
| | IK reference | 0.66 | 0.64 | 0.34 / 0.40 | 1.4 % | 5 % | 0.8 / 1.7 |
| | simulated | 0.17 | 0.40 | 0.43 / 0.53 | 24.5 % (23°) | 54 % | 2.0 / 2.8 |
| own-12 (600) | own | 0.00 | 0.12 | 0.39 / 0.47 | 0.3 % | 11 % | 3.7 / 3.7 |
| | IK reference | 0.13 | 0.11 | 0.39 / 0.47 | 2.8 % | 9 % | 0.9 / 1.4 |
| | simulated | 0.07 | 0.17 | 0.50 / 0.52 | 27.7 % (40°) | 29 % | 1.5 / 2.3 |
| own-19 (143) | own | 0.11 | 0.34 | 0.21 / 0.21 | 0.0 % | 20 % | 2.8 / 4.6 |
| | IK reference | 0.48 | 0.64 | 0.29 / 0.29 | 0.0 % | 15 % | 0.8 / 1.5 |
| | simulated | 0.20 | 0.45 | 0.48 / 0.50 | 31.5 % (27°) | 52 % | 2.2 / 3.0 |

Reading: where the tracker survives, the simulated motion is smoother (jitter roughly halved against our own, but the 3 Hz IK
reference alone is smoother still), the planted share of walkers rises towards the 0.60 of the published norm (0.21 to 0.50 to
0.43 to 0.59; the share counts a foot as standing by the pipeline's rule on the ankle's height and speed, which a crouched figure
also satisfies), and contact slip is no better than our own (0.07 to 0.20 m/s against our 0.00 to 0.17; target 0.05). It is worse on
joint range (24 to 32 % of frames beyond a human range of the 027 table against 0 to 0.3 % for our motion), on crouch (28 to 54 %
against 2 to 20 %; target at most 5 %), on standing-ankle slip (0.17 to 0.45 against 0.12 to 0.34), and pelvis and ankle follow the
reference only to 7 to 12 cm and 11 to 22 cm. Part of the range excess is the humanoid's own posture and limits, not the tracker's
fault; that is a cost of using it (a second skeleton with other ranges), not an advantage. The runners (the cases that matter for the hero
scenes) all fell within 5.6 s, so there is no measurement on near or far players where it runs.

Noise: the tracker is deterministic given the reference; the run times vary with machine load (a factor of two or more). Survival
differs with the bridge version by tens of frames per clip, which is why all versions are listed; none reached the end of a runner.
What could still change the outcome and was not tried: IsaacLab or Newton (the training simulator; the card says transfer is
expected only for the G1 tracker), true limb rotations (our poses have none), a tracker retrained on our data (the card: training used
24 A100s on 142 k clips), and a second skeleton (MHR/SMPL) tracker.

## Migration cost

- Code: a bridge from the 20-joint pose to the humanoid (about 185 lines here, position-only IK, not production quality), a reader back to
  our joints (about 100 lines), a motion-file writer; no change to `tools/` was made. In a pipeline it would be a new offline stage per
  player and scene, in a Python 3.10 environment of its own.
- Dependencies added: 100 packages, 1.7 GB venv (torch, mujoco, lightning, tensordict, wandb, dm-control, trimesh and others), 230 MB
  source and 115 MB of weights; the pipeline's own `.venv` stays untouched.
- Run time: about 3.4 s of wall time per second of clip on about 15 busy cores for the tracker alone (MuJoCo CPU, one environment), plus
  IK of about 10 ms per frame in Python (20 iterations). Re-timed on the released, quiet machine (2026-12-12, control clips, 2 clips,
  10.3 s of motion): 26 s wall on about 15 cores (405 s of CPU), that is 2.5 s wall and about 39 CPU-seconds per second of clip; success 2 of 2,
  mean error 3.9 cm (3.8 cm before). The result is the same, only the wall time is better.
- A body: tracking needs the 53-body humanoid with rotations; our player-specific bodies (kit, height, child proportions) would be
  scaled onto it and back, with the loss that the tracker's output has other bone lengths than the player.

## Decision

KEEP OWN: through a bridge that passes the control (2 of 2 mocap clips tracked to 3.8 cm), the pretrained tracker could not follow our
poses: 1 of 35 runs completed, none of the 25 runner runs lasted longer than 5.6 s (the 34 failed runs lasted 0.4 to 12.6 s, nothing close to the end of a
clip), and on the frames where it survived it is worse than our motion on joint range (24 to 32 % of frames beyond a human range
against 0 to 0.3 %), crouch (28 to 54 % against 2 to 20 %) and standing-foot slip (0.07 to 0.20 m/s against 0.00 to 0.17, target 0.05),
while it reduces jitter and lifts the planted share of walkers from 0.21 to 0.50 up to 0.43 to 0.59. A physics tracker is the right
tool for the later "what if" simulation goal, but not for cleaning noisy single-camera poses now; it amplifies the noise it is given.
Wiedervorlage: when full-body rotations (a body model fit with limb twist, feature 017's template) and the training simulator
(IsaacLab) are available; the sanity run shows the released tracker works, so this is a fair retry then.

## Licence

Code: Apache-2.0 (`LICENSE.md`, SPDX headers of the sources). Pretrained weights: NVIDIA Open Model License (the model card's License
section, `LICENSE.pdf` beside it, version of 2025-10-24; `legal/MODEL-LICENSING.md`): "Models are commercially usable", derivative models
allowed, NVIDIA claims no ownership of outputs; terminates on patent or copyright litigation against the model and on bypassing a guardrail;
attribution notice required ("Licensed by NVIDIA Corporation under the NVIDIA Open Model License") when redistributing. Robot asset
`anatomic_soma.xml`: Apache-2.0 per its SPDX header; the training data (BONES-SEED) and other robot assets "retain their separate
terms" (model card); the SMPL humanoid of this repository needs SMPL files and is SMPL-licensed (not used here). Nothing forbids our
intended use for this tracker; no cost. Action if adopted: ship the licence and notice files with the weights.
