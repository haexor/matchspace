# Evaluation record: newton-cloth

## Candidate

- Source: Newton (NVIDIA Warp based physics, Linux Foundation project), https://github.com/newton-physics/newton, cloth solvers `SolverVBD` (vertex
  block descent, the cloth solver of Newton's own cloth examples) and `SolverXPBD`.
- Pinned version: `newton 1.8.0`, `warp-lang 1.20.0` (CUDA toolkit 13.4 runtime, driver 13.5), Python 3.12.
- Environment: reused from the earlier cloth trial (2026-12-03, branch `spike/cloth-engines`, spike worktree `matchspace.worktrees/spike-cloth`):
  `models/newton/.venv-newton`. Not changed. Our run scripts are copies of the trial's `cloth_newton.py` with environment switches for
  device, substeps, iterations and solver, plus an XPBD variant (git-ignored, `data/work/eval/newton-cloth/work/`).
- This is an offline hero-scene tool. It is not a candidate for the live viewer (see Decision).

## Question

Own components: `tools/template_cloth.py` (garment build and bind) and the browser cloth in `web/app/lib/scene/cloth/` (Jolt soft body with a
maximum distance to the skinned place). Question: can a general GPU cloth solver produce garment motion on the moving player that
meets the 025 targets (shorts never through the shirt, hem and shorts legs swing 1 to 4 cm and settle, no point beyond its maximum distance,
stretch below the limit), measured with the cloth report measures on the same scene (own-1008), and what does it cost per second of clip?
Threshold class B: improve at least a quarter of the remaining gap to those targets, nothing else worse.

## Method

1. Re-used the trial's setup: player own-1008 walking, first 100 frames (4 s at 25 fps), the garments as the trial's remeshed sheet
   (`data/work/cloth/own-1008.remesh.npz`, isotropic 1.2 cm remesh, 7728 vertices, 1322 of them held to their skinned place), the body as 52
   rigid kinematic parts (one triangle mesh per bone, as in Newton's cloth-on-humanoid example), the garment's material values those of Newton's
   own hanging-cloth example (not tuned). Self-contact between shirt and shorts on in VBD.
2. Ran it again on the remeshed sheet (the trial's attempt used the 1 cm irregular unremeshed sheet), on the CPU because the GPU was occupied
   at that time, with two solvers: `SolverVBD` (10 substeps, 10 iterations) and `SolverXPBD` (10 substeps, 10 iterations, no self-contact in
   this variant). Outputs `data/work/eval/newton-cloth/{vbd,xpbd}-remesh-cpu.npz`.
3. Measured with the numpy port of the cloth report measures (`data/work/eval/contourcraft/work/cloth_metrics.py`): per region (hem, sleeves,
   shorts legs, held) distance from the bound place (p95, max), edge stretch against the bound kit (p95), shorts outside shirt, garment
   inside body. The bound kit itself (cloth off) is run through the same code for the baseline noise (3.5 % shorts outside shirt, 4.7 % shirt
   inside body).
4. Compared with the stored output of the trial (VBD on the GPU, unremeshed, 2026-12-03) and with the stored browser cloth report
   `data/work/cloth-025/us2-r7.json` (own-1008, 250 frames, 20 players, 2026-12-04); the report could not be re-run in this worktree (no
   `node_modules`; the only built viewer predates the cloth feature).
5. GPU reruns (default settings for a current GPU time; 30 substeps and 30 iterations to see whether the divergence is a step-size problem) were
   queued behind the shared GPU lock (output `data/work/eval/newton-cloth/vbd-gpu-default.npz` and `vbd-gpu-s30i30.npz`, about 14 jobs were waiting)
   and had not run when this record was written.

## Results

All on own-1008, 100 frames.

| measure | Newton VBD, remeshed (CPU) | Newton XPBD, remeshed (CPU) | Newton VBD, trial (GPU, unremeshed) | own browser cloth (stored) |
| --- | --- | --- | --- | --- |
| hem, distance from bound place p95 / max | 9.0 m / 9.5 m | 7449 m / 10633 m | 6.4 m / 6.8 m | 1.6 cm / 3.1 cm |
| sleeves, distance p95 | 7.1 m | 9075 m | 6.8 m | 0.77 cm |
| shorts legs, distance p95 | 7.4 m | 7081 m | 6.1 m | 0.81 cm |
| held region, distance p95: shirt (collar, shoulders) / shorts (waist) | 0 / 5.6 m | 0 / 3117 m | not measured here | 0 |
| edge stretch p95 hem / sleeves / shorts legs | 1197 % / 2024 % / 665 % | huge (exploded) | shirt 1754 %, shorts 2082 % | 14.8 % / 8.8 % / 3.6 % |
| shorts outside shirt | 31.9 % | 0.1 % (meaningless, exploded) | 29.6 % | 0 frames |
| wall time for 100 frames | 13413 s (CPU, 3.7 h) | 3277 s (CPU, 55 min) | 228 s (GPU) | 2.345 ms per player per step |

- Both solvers fail on this scene as set up. The free garment leaves the player within the 4 s and ends metres away (the shirt's held
  vertices stay at 0 because they are driven by position each substep; the shorts' waist region, which includes vertices only weakly held, does not).
  A garment 6 to 9 m from where the body is, with edges stretched 6 to 20 times, is a numerical divergence, not a drape.
- The failure does not depend on the mesh: it happens on the 1 cm irregular sheet (trial) and on the isotropic 1.2 cm remesh, and
  with two different solvers. It does depend on the setup that is common to all runs: untuned material values, vertices driven by setting
  their positions each substep (the solver's velocities are stale), and a rigid-part body. I did not find which of these Newton needs
  changed; a tuned setup was out of the 2 hour box (each CPU run took 1 to 4 hours, the GPU was busy).
- Cost: VBD on the GPU needed 228 s for 4 s of clip in the trial, that is about 57 s per second of clip, and it gave a failed result. The CPU
  runs are not a meaningful cost number (shared, heavily loaded machine) but took 3350 s per second of clip (VBD) and 820 s (XPBD). Browser cloth: 2.345 ms per
  player per step, about 0.06 to 0.07 s of CPU per second of clip, so Newton VBD on the GPU is about 800 times more expensive per
  second of clip, and its result is unusable.
- The GPU reruns of method step 5 did not run before this record was written, so the GPU time is the trial's (228 s, unremeshed) and
  whether more substeps cure the divergence is open. It does not change the decision: the CPU runs on the remeshed sheet, with both
  solvers, show the same failure as the trial's GPU run.
- Visual: the trial's sheet `data/work/cloth/sheet-trial.png` shows the Newton garment as a cape that trails behind the player. I did not
  render the CPU runs; their numbers are of the same size as the trial's failure.

## Migration cost

Not worth estimating in weeks: there is no working configuration to migrate. A working one would need the solver stable on the moving
kinematic body (the Newton examples hang cloth in the air or drape it on a static or slowly posed body), a vertex-animation bake path into
the viewer (there is none for garments), and the same offline stages as for ContourCraft (export, prepare, remesh, simulate, bake). New
dependencies: Warp and Newton (a 1 to 3 GB environment, NVIDIA GPU for useful speed).

## Decision

KEEP OWN. This is an offline hero-scene tool, not for the live viewer; the cost question is moot because the result fails:
the free garment ends 6 to 9 m from the player with 6 to 20 times stretched edges (our cloth: 1 to 3 cm, 3.6 to 14.8 % stretch), in both
solvers and in all three runs, and the cost is about 57 s of GPU per clip-second (VBD) against about 0.07 s of CPU for the browser cloth.
A threshold B improvement is impossible when the output is not a garment. Newton may well work with a tuned setup
(Newton's own `cloth_h1` example drapes cloth on a moving humanoid), so this reading is "not working in our hands in the time box", not
"cannot work". Revisit only if the owner wants a hero-clip mode and a tuned VBD setup is somebody's task; ContourCraft is the more
promising offline route (see `records/contourcraft.md`).

## Licence

Apache-2.0 (Newton and Warp code). No cost or action needed. The humanoid body in our runs is derived from our own template build, not
from a Newton asset.
