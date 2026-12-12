# Evaluation record: cleanmdm

## Candidate

- Source: CleanMDM, "Clean Motion Diffusion Model for Multimodal Motion Cleanup", Zhe Li, Shicheng Wang, Bowen Cai, Huan Fu
  (arXiv 2610.05411v1, 2026-10-04; https://arxiv.org/abs/2610.05411, HTML https://arxiv.org/html/2610.05411).
- Pinned version: paper v1, HTML as fetched on 2026-12-11 (sha256 prefix `4b27e40d613ad0c8`, copy in
  `data/work/eval/cleanmdm/paper.html`, git-ignored).
- Checkpoint: none published. The paper's text carries no link to code, weights or a project page, and says nothing like "code will be
  released" (searched the whole HTML for `github`, `code`, `release`, `available`; only arXiv's own page links turn up). A GitHub
  search for the name and for the title found no repository (`gh search repos`, 2026-12-11).
- Environment: `data/work/eval/cleanmdm/` (paper copy, `own_baseline.py`, `own_all.py`, `own_all.json`: the own numbers below).
  No model environment: there is nothing to install.

## Question

Own component: `tools/foot_planting.py`, `tools/foot_pose.py`, `tools/gait_*.py` (register row `cleanmdm`). Deciding measure: contact slip,
planted share, steps in human range on the scenes of the 027/028 reports (`tools/gait_report.py`, `tools/nature_report.py`). Threshold class
B: improve at least a quarter of the remaining gap to the 027/028 targets, on near and far players, with nothing else worse.

## Method

1. Looked for runnable artefacts (paper, repository, checkpoints): none exist (above).
2. Because nothing runs, the measurable part is where the own motion stands against the numbers the paper reports, and which of the
   paper's ideas our code already has. The own side is measured read-only on the stored scenes (the six real scenes of 027/028, merged
   state, and the 028 US1 candidates `veo-szene-<scene>-028-us1`): `data/work/eval/cleanmdm/own_all.py` calls
   `gait_report.section` and `nature_report.section` of this worktree and adds the paper's own foot-skating ratio (appendix A.5: share of
   near-ground foot-joint samples, height at most 8 cm above the ground, whose horizontal speed exceeds 0.1 m/s; here with ankle and toe
   joints of the 20-joint skeleton).
3. The paper's metric is calibrated on mocap that went through the same arithmetic: the two BONES-SEED clips of the ProtoMotions mini
   pack (walking and jogging, SOMA23 body, ankle and toe-base joints), see `records/protomotions.md`.

## Results

What the paper reports (Table 1, its datasets AMASS and MotionLLaMA, synthetic corruptions; "Skate" as above):

| | Skate (lower is better) | Jitter | ground penetration frequency |
|---|---|---|---|
| ground truth | 0.13 | 3.73 | 0 |
| CleanMDM, auto cleanup | 0.18 | 6.28 | 0.03 % |
| CleanMDM + Mesh-Aware Contact Projection (MACP) | 0.14 | 3.74 | 0 |
| StableMotion (their baseline) | 0.20 | 7.90 | 0 |

Own motion, same formula (12 scene folders, 12,000 to 64,000 near-ground foot samples each):

| Measure | merged scenes (6) | 028 US1 candidates (6) |
|---|---|---|
| paper-style Skate (ankle and toe, 8 cm, 0.1 m/s) | 0.53 to 0.63 | 0.54 to 0.63 |
| same formula on mocap (BONES-SEED walk / jog clip, `ctrl_0`, `ctrl_1`) | 0.26 / 0.34 | |
| own contact slip (`contactSlip`, 027 SC-011, target at most 0.05 m/s) | 0.000 to 0.030 m/s | 0.000 to 0.025 m/s |
| own joint range, share of player-frames beyond a range (target at most 0.5 %) | 0.56 to 1.97 % | 0.00 to 0.02 % |
| crouch of moving frames (target at most 5 %) | 5.1 to 12.4 % | 5.1 to 12.8 % |

The paper's Skate cannot be compared with our numbers: (a) its datasets are dance and studio mocap, ours are football runs; (b) the
formula counts a swinging toe that skims the grass as skating, which our `contactSlip` deliberately excludes (027 SC-011: "a swinging toe
near the grass just after push-off ... is no gliding"); mocap of walking and jogging already scores 0.26 to 0.34 on the same arithmetic
here, against 0.13 in the paper. What can be said: the standing-foot slip, which is what the paper's contact projection is built to remove,
is already at or under the 0.05 m/s target in all 12 scenes. The gaps that remain in 027/028 (push-off angle, crouch, joint turns of
the foot) are not contact-slip problems; the paper's method has no mechanism for them (it works on a joint-position stream and
knows contact only as a state).

Noise: the own numbers are deterministic; no candidate numbers exist.

### Ideas in the paper and whether the own code has them

| Idea (paper) | Own code |
|---|---|
| contact states per heel and toe decide where the foot must stay (from a contact estimator or upstream) | yes: `foot_planting.contacts`, `foot_planting.stance` (ankle height and speed against the body, 027 US3 added the stance "low and going back against the body"), heel and toe separately in `foot_pose` and `gait_measure.contactSlip` |
| sequence-level optimisation under an explicit ground-contact constraint instead of frame-local IK | partly: stances are held over their whole span with a fade of 5 frames (`foot_planting.FADE`), the 026 correction solves windows over time (`collision_solver`), legs are re-solved per frame with the held foot as constraint (`reach_leg`); there is no single sequence-wide objective |
| many sole vertices (54 per foot) instead of a foot keypoint | no: heel and toe points (SOLE heights 0.04 and 0.035 m in `foot_fit`); the table of heel and toe is enough for a flat pitch, and the template mesh's sole is grounded at build time |
| terrain height field instead of a plane | not needed: the pitch is flat (`ground_motion` keeps the height) |
| confidence-weighted fusion: keep reliable frames, regenerate unreliable ones | partly: per-frame trust of the body-model foot reading (`foot_pose.FOOT_TRUST`), gap filling in `scene_fill` |
| a learned latent motion prior with a quality discriminator (LMQD) | no, and it would need training data of football motion in a position stream of the SMPL 22-joint skeleton (AMASS plus MotionLLaMA, per the paper) that we do not have and, per the owner's rule, would not take from Veo |

## Migration cost

Not applicable as a drop-in: no code and no weights exist, so nothing can be installed. A re-implementation from the paper would need a
latent motion autoencoder and a masked diffusion model trained on SMPL-22 position streams (AMASS, MotionLLaMA), i.e. training on a
rented card (group C) and on data whose licence (AMASS: research, non-commercial) is outside the project's line. Only MACP, an
optimisation loop with a contact loss, is small, and the own planting code already does the same job on our data.

## Decision

NOT RUNNABLE: the paper has no released code, weights or project page (searched the HTML and GitHub on 2026-12-11), so no number of its
own can be measured here. Idea level: its contact projection is the same idea as the own stance hold, and the own standing-foot slip is
already 0.000 to 0.030 m/s (target 0.05) on the six real scenes (0.000 to 0.025 on the 028 US1 candidates), so the part of the paper
that addresses our measure is met; the remaining 027/028 gaps (push-off angle inside its range in 0.6 to 23 % of steps on 705, crouch 5.1 to 12.8 %) are not
what it targets. Wiedervorlage: if the authors publish code and weights, one rerun on `veo_body` poses (needs a 22-joint position
stream and a contact label per foot, both available) is cheap.

## Licence

No code or weights, so nothing to license. The paper is on arXiv (default arXiv licence; the HTML carries no Creative Commons mark).
Its training data AMASS is research, non-commercial, which would matter only for training such a model ourselves. No cost or action now.
