# Evaluation record: contourcraft

## Candidate

- Source: ContourCraft (Grigorev et al., learned cloth simulation, successor of HOOD), https://github.com/Dolorousrtur/ContourCraft.
- Pinned version: commit `d606432c2f7e96b05664e6a4ffb9d1cb98705baf`. Weights: `contourcraft.pth` sha256
  `1ab8727a26652ce2f50965b89ddef1c8e1fc361ff05c820bf5d8d86d39ccc6df`, `hood_final.pth` sha256
  `155d2dd25e54756fc04b0d27996ebca3446b2a59d3a715bb1fb73407753ce5ea`.
- Environment: reused from the earlier cloth trial (2026-12-03, branch `spike/cloth-engines`, spike worktree `matchspace.worktrees/spike-cloth`):
  `models/ContourCraft/.venv-ccraft` (Python 3.10, torch 2.5 cu124, CCCollisions built with a nix build shell, one patch cudf to scipy in
  `utils/icontour.py`). Not changed for this record. Our run script is a copy of the trial's `cloth_contourcraft.py`
  (kept in `data/work/eval/contourcraft/work/`, git-ignored).
- This is an offline hero-scene tool. It is not a candidate for the live viewer (see Decision).

## Question

Own components: `tools/template_cloth.py` (garment build and bind) and the browser cloth in `web/app/lib/scene/cloth/` (Jolt soft body with a
maximum distance to the skinned place). Question: does a learned cloth simulator give garments that look more like fabric than our bounded
Jolt cloth, by the cloth report measures (`web/app/lib/scene/cloth/cloth-report.ts`) on the same scene (own-1008, walking), and what
does it cost per second of clip? Threshold class B: improve at least a quarter of the remaining gap to the 025 targets (SC-001 shorts never
through the shirt, SC-002 body not through garments, SC-003 hem and legs swing visibly and settle, SC-004 no point beyond its maximum distance
plus 6 mm, FR-005 stretch limit), nothing else worse.

## Method

1. Re-used the trial's inputs for own-1008 (first 100 frames, 4 s at 25 fps, z up, metres): the garment sheets
   `data/work/cloth/own-1008.remesh.npz` (isotropic remesh, edges 9 to 15 mm) and `own-1008.npz` (unremeshed), and the skinned (bound)
   kit and body from the same export. Nothing in `data/work/cloth/` was modified.
2. Ported the cloth report measures to numpy (`data/work/eval/contourcraft/work/cloth_metrics.py`): per region (hem, sleeves, shorts legs, held)
   the distance from the bound place (p95, max), edge stretch against the bound kit (p95), plus shorts outside shirt (share of shorts
   vertices that are outside the shirt surface where they should be under it), shirt and shorts inside the body (share and depth). The bound
   kit itself (cloth off) is run through the same code to give the baseline noise of the checks.
3. Metrics of the stored ContourCraft outputs of the trial (remeshed and unremeshed input).
4. Own browser cloth for the same scene: the stored cloth report `data/work/cloth-025/us2-r7.json` (own-1008, 250 frames, 20 players,
   2026-12-04). The browser report could not be re-run in this worktree (no `node_modules`; the only built viewer predates the cloth
   feature), so it is cited as stored, not re-measured.
5. Fresh ContourCraft rerun under the GPU lock (`flock`, guarded to start only with 5.5 GB free) with the same inputs, then the same metrics on its
   output. Table values are from this rerun; the stored output of the 2026-12-03 trial gave the same picture within 1 cm (hem p95 15.4 cm, legs 18.4 cm,
   stretch 20 / 38 / 68 %).
6. Looked at the trial's contact sheets `data/work/cloth/sheet-remesh.png` and `sheet-trial.png` myself.

## Results

All on own-1008, 100 frames, remeshed input unless stated.

| measure | bound kit (cloth off) | ContourCraft (remesh, fresh rerun 2026-12-12) | own browser cloth (stored report) |
| --- | --- | --- | --- |
| hem, distance from bound place p95 / max | 0 / 0 | 14.6 cm / 23.3 cm | 1.6 cm / 3.1 cm |
| sleeves, distance p95 / max | 0 / 0 | 15.7 cm / 19.8 cm | 0.77 cm / 1.1 cm |
| shorts legs, distance p95 / max | 0 / 0 | 17.0 cm / 23.3 cm | 0.81 cm / 1.3 cm |
| held (collar, shoulders, waist), distance p95 | 0 | shirt 4.6 cm, shorts 7.3 cm | 0 |
| edge stretch p95: hem / sleeves / shorts legs | 0 | 19.8 % / 37.3 % / 65.9 % | 14.8 % / 8.8 % / 3.6 % |
| shorts outside shirt (share of frames-vertices) | 3.5 % (metric noise) | 2.7 % | 0 frames |
| shirt inside body | 4.7 % (metric noise) | 0.4 % | 0 frames |
| shorts inside body | 4.3 % (metric noise) | 1.4 % | 0 frames |

Reading: the two right-hand columns come from different tools (numpy port against the TypeScript report), so the checks rows are only
comparable in order of magnitude; the bound kit column shows how large the noise of my port is (3.5 to 4.7 % on a kit that the
report calls clean). The distance and stretch rows are unambiguous.

- Unremeshed input: 53 s for 4 s of clip, stretch about 59 %, shorts outside shirt 9.4 % (the trial's own result, re-computed here).
  Remeshing is required.
- Time and memory (fresh rerun on the released machine, 2026-12-12, under the GPU lock): **36 s of simulation for the 4 s clip, about 9 s per
  second of clip** for one player (shirt plus shorts, 7728 cloth vertices, 7k-vertex body collider because the full body does not fit in
  8 GB), **peak 4578 MiB** of GPU memory (torch allocator). The trial recorded 37.75 s and 4.5 GB (6.7 GB unremeshed), the same. The earlier
  attempt with a foreign job holding 4.4 GB of the card ran out of memory at 3.05 GB allocated; it was not counted. The browser cloth costs
  2.345 ms per simulated player per step (stored report), about 0.06 to 0.07 s of CPU per second of clip per player at 25 to 30 steps
  per second. ContourCraft is therefore roughly **130 to 150 times** more expensive per second of clip, and it needs an NVIDIA GPU with
  4.6 GB free.
- Visual: in `sheet-remesh.png` the shirt hangs loose and flaps in a way that reads as fabric (more natural than our hem, which swings 1 to 3
  cm). The shorts, however, ride up and crumple like a skirt, the sleeves balloon, and the hem is 15 to 23 cm away from where the skinned kit
  puts it. It is not a bounded motion; there is no maximum distance.

## Migration cost

- Per hero clip: export the bound kit and body (the trial's `cloth_export.py`, about 14 min per player in the browser bake), prepare and remesh
  the sheets, run ContourCraft (about 9 s per clip-second, 4.6 GB), bake the result back into the viewer as vertex animation. The viewer has no
  vertex-animation path for garments today (the kit is skinned). Estimated 2 to 3 weeks for a bake path with the three offline stages, plus a
  fix for shorts riding up (not solved in the trial) and for stretch.
- New dependencies: torch 2.5 cu124, a CUDA extension (CCCollisions) built from source, a 1 to 2 GB environment, trained weights.
- Does not remove any of our code: the skinned kit and the bound place are still needed as the start state and the live fallback.

## Decision

KEEP OWN. These are offline hero-scene tools, not for the live viewer. For the live viewer our cloth costs 2.3 ms per player per step (SC-005 frame times of 33 and 50 ms with 20 players) and the
cost is 130 to 150 times too high (about 9 s of GPU per clip-second, 4.6 GB), so the question reduces to whether ContourCraft is worth it as an offline hero-clip step.
It is not, by the register's rule (clearly better and migration worth it): on the 025 measures it is worse on every row that
the targets cover (SC-004: p95 15 to 17 cm and at most 20 to 23 cm from the bound place against a limit of maximum distance plus 6 mm; stretch p95 20 to 66 %
against our 3.6 to 14.8 %), better only on shirt inside body (0.4 % against a noisy 4.7 % baseline) and on the looseness of the
shirt, which the targets do not measure and which I judged by eye on one sheet. The shorts, the main visual defect of the earlier trial, are
still skirt-like after the remesh. A looser shirt hem is a real visual gain for a hero clip, so this is the one place to revisit: if the owner
asks for a hero-clip mode, ContourCraft with a post-clamp to the maximum distance would be the first thing to try. Not today.

Borderline reading to challenge: the distance measure punishes any free drape by design, so "worse on SC-004" says only that it is
not bounded. The owner's SC-006 judgement (looks like fabric) was not run against ContourCraft clips.

## Licence

- Code: MIT.
- Trained weights (`contourcraft.pth`, `hood_final.pth`), the data they were trained on and the CCCollisions CUDA extension carry no
  licence statement. The weights are trained on SMPL-body (and AMASS-derived) data, so the SMPL licence terms may apply to a commercial use
  of the weights. Cost or action to get the right licence: write to the authors (ContourCraft repository) for a statement on weights
  and CCCollisions, and to the SMPL licensor (Max Planck, licence page of the SMPL body model) for the commercial terms; price unknown (the
  register row says "SMPL commercial licence, price unknown"). The mesh path used here needs no SMPL model files at run time, only the
  weights. Per the owner's rule the licence does not filter, it is carried as an action item.
