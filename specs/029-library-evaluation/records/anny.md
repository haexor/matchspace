# Evaluation record: anny

## Candidate

- Source: https://github.com/naver/anny (PyPI `anny`)
- Pinned version: 0.6.2, repository commit `8f35dc2df1c4062fd2fae86734f9705de50c0c2b` (2026-10-26), installed from that checkout
- Checkpoint: none to download for the default model; the package ships its data (`anny/data/`: MakeHuman and MPFB assets, the WHO-based
  `shape_calibration/boys.pth` and `girls.pth`, topologies, keypoints). First instantiation builds a blendshape cache (1.4 GB in
  `data/work/eval/anny/cache`, set with `ANNY_CACHE_DIR`; 85 s on CPU, later loads are faster).
- Environment: `data/work/eval/anny/venv` (Python 3.14.7, `uv venv`; `torch==2.15.0+cpu`, `warp-lang==1.20.0`, `roma`, `trimesh`, `scipy`,
  `pygltflib`; installed with `--index-strategy unsafe-best-match --extra-index-url https://download.pytorch.org/whl/cpu`). CPU only
  (`CUDA_VISIBLE_DEVICES` empty). Warp (a dependency) writes its kernel cache to `~/.cache/warp`, outside the environment.
- Scripts used (git-ignored): `data/work/eval/anny/template_skeleton.py`, `fit.py`, `fit_age.py`; outputs `template_lengths.json`, `players.json`,
  `fit_rows.json`, `fit_age_rows.json`, `fit.out`, `fit_age.out`

## Question

Own component: `tools/body_build.py`, `tools/body_girth.py`, `tools/template_build.py` (preset and reshape code: the MakeHuman macro
presets of `tools/template_presets.json`, the viewer's uniform leg scale and the girth class). Deciding measure: stature, limb lengths and
silhouette fit of Anny against the template reshaping for the youth players of our scenes. Threshold class B (the shape and fit numbers
are used; a silhouette-level comparison is only reported if possible).

## Method

Inputs: the stored poses of 117 youth players (preset `youth-14-male*`, referees excluded, at least 25 posed frames) of six scenes of the
main checkout's `web/data/`: `veo-szene-705`, `veo-szene-722`, `veo-szene-4928-luft`, `veo-szene-nah-ki`, `veo-szene-nah2-ki`,
`veo-szene-wurf-ki` (19, 18, 21, 19, 20 and 20 players; the same real player is not linked across scenes). Per player the median bone
lengths of the 20-joint skeleton: thigh, shank, upper arm, forearm, torso (pelvis to base of neck), shoulder width, hip width; stature as the
project takes it (`body_volumes.stature`: median thigh length divided by `SHARE["thigh"] * CHAIN_SHARE`).

Limits of these inputs: the stored lengths are not independent measurements. The height of a player comes from the box measurement of
`tools/scene_boxes.py` (clipped there to 1.45-1.95 m) and the limb lengths are the template shares `pose_limits.SHARE` times that height,
within the build factors of `tools/body_build.py` (0.93-1.07). So "the stored lengths" are the project's own skeleton, not ground truth, and
Veo data is not used anywhere. Joint conventions also differ a little between the pose skeleton and the two rigs (shoulder width, upper arm),
which shows as a common offset in both the own and the Anny numbers.

Own (template reshaping), as the viewer does it: the figure `template-youth-14-male.glb` (MakeHuman age 14, male, muscle 0.55, weight 0.45,
proportions 0.6) is scaled by one factor k = player leg (thigh + shank) / template leg (0.705 m) and its limb parts are placed between the
player's own joints. The "stretch" of a limb part is stored length / (k * template length): 1 means the template needs no stretching
there. Template joint positions are read from the GLB skeleton (`pelvis`, `thigh_l`, `calf_l`, `foot_l`, `upperarm_l`, `lowerarm_l`,
`hand_l`, `neck_01`, left and right).

Anny (`anny.Anny()`, default rig and topology, float32, phenotypes gender 0 = male, muscle 0.55, weight 0.45, proportions 0.6 as the
template; the age in years goes through Anny's own `MorphologicalAgeMapping`): the same limb lengths from `rest_bone_heads`
(`upperleg01`, `lowerleg01`, `foot`, `upperarm01`, `lowerarm01`, `wrist`, `neck01`) and the stature from the rest vertices' height.
Fits per player, each by least squares on the logarithms of the 7 lengths (Nelder-Mead, parameters clipped to [0, 1]):
A = age 14 y, only the height parameter set so that the stature equals the player's (bisection); B = age 14 y, height and proportions free;
C = age and height free; D = age, height and proportions free; C and D were run with the age allowed in 12-16 y (the range asked for) and
in 10-16 y (to see where the fit wants to go). Plausibility: the percentile of each stature in Anny's
WHO-calibrated height distribution for boys (`shape_calibration/boys.pth`, Beta distribution per age) at 12, 14 and 16 years.

## Results

Stored statures of the 117 players: minimum 1.39 m, median 1.51 m, maximum 1.65 m (5/25/50/75/95 percent: 1.40, 1.456, 1.506, 1.56, 1.636).
Each scene has the same range (about 1.39-1.40 to 1.62-1.65), a sign that the pipeline bounds them.

Proportions as shares of body height, at the template's macro settings:

| Share of height | Own template (MakeHuman 14 y, MPFB) | Anny 0.6.2 (14 y, same macros) | Pose skeleton (`SHARE`) |
|---|---|---|---|
| thigh | 0.248 | 0.244 | 0.241 |
| shank | 0.258 | 0.248 | 0.236 |
| upper arm | 0.144 | 0.155 | 0.155 |
| forearm | 0.146 | 0.149 | 0.132 |
| torso | 0.333 | 0.325 | 0.300 |
| shoulder width | 0.222 | 0.205 | 0.174 |
| hip width | 0.130 | 0.132 | 0.120 |

The two MakeHuman-lineage models agree within 0.011 of height on the five lengths and within 0.017 on shoulder width (relative differences: upper arm 7 percent,
shoulder width 8 percent, shank 4 percent). The absolute stature at the template macros differs: the template figure is 1.393 m high (its size is set
afterwards by k), Anny at age 14 and height parameter 0.5 is 1.777 m, because Anny's height parameter 0.5 is not the median: the package's calibrated median for boys of 14 years lies at
parameter 0.384, which gives 1.656 m.

Stretch needed to put the model's limbs on the stored skeleton, per player, median over 117 players (RMS is over the seven lengths of one
player; the five lengths are thigh, shank, upper arm, forearm, torso):

| Model | RMS of the 7 stretches, median (5th-95th percentile) | RMS of the 5 lengths, median | Largest single stretch | Median absolute stretch minus 1 per limb (thigh, shank, upper arm, forearm, torso, shoulder width, hip width) |
|---|---|---|---|---|
| Own template, scaled by leg | 9.1 % (8.4-11.0) | 6.8 % | 26.0 % | 3.1, 3.0, 14.0, 4.4, 4.5, 16.9, 1.8 % |
| Anny A (age 14 y, only height set) | 13.6 % (10.8-16.3) | 9.5 % | 28.0 % | 14.2, 9.9, 1.8, 11.7, 1.5, 20.7, 15.2 % |
| Anny B (age 14 y, height + proportions free) | 11.7 % (9.0-14.7) | 9.8 % | 24.9 % | 17.7, 6.2, 2.0, 11.8, 2.9, 8.6, 18.2 % |
| Anny C, age 12-16 y and height free | 10.0 % (7.5-12.8) | 7.3 % | 22.8 % | 12.7, 6.4, 4.4, 7.3, 1.8, 15.3, 12.0 % |
| Anny D, age 12-16 y, height and proportions free | 9.1 % (6.8-11.7) | 7.0 % | 22.8 % | 12.1, 3.6, 3.4, 8.9, 1.3, 5.1, 16.0 % |
| Anny C, age 10-16 y and height free | 7.6 % (5.3-10.2) | 5.4 % | 19.1 % | 8.1, 4.5, 4.9, 5.1, 3.1, 11.4, 10.0 % |
| Anny D, age 10-16 y, height and proportions free | 7.2 % (5.2-9.6) | 5.2 % | 21.0 % | 7.8, 2.4, 4.5, 6.6, 1.0, 5.0, 13.7 % |

With the age free, every fit ends at the lower end of the allowed range: at 12.0 y for all 117 players when 12-16 y is allowed and at
10.0 y for all 117 when 10-16 y is allowed (the height parameter is then 0.33-0.56, 1.39-1.65 m, where the package's calibrated 10-year-old
boys range from 1.273 m (3rd percentile) through 1.401 m (median) to 1.545 m (97th percentile)). So the stored limb ratios resemble those of a
child younger than the 12-16 years asked about, not a 14-year-old; the better numbers of the 10-16 y fits come from that, not from a
plausible age. Anny B pushes the proportions parameter to its upper bound (1.0) for 114 of the 117 players, which says that the stored skeleton's limb
ratios lie outside what the proportions slider can reach at age 14; the unclipped fit values are 0.96-1.30 (median 1.09).
Height of the drawn figure against the stored stature: own template (scaled by leg) median 0.943 of the stature (0.923-0.952), a definition
offset between the pose skeleton's chain and the mesh height, not an error of the viewer, which fits the skeleton; Anny A is 1.000 by
construction, Anny B 0.987 (0.951-1.010).

Anny's calibrated stature of boys (package data; other macros fixed at the template's, so approximate), 3rd percentile / median / 97th percentile:
12 y 1.378 / 1.519 / 1.675 m; 13 y 1.446 / 1.587 / 1.744 m; 14 y 1.513 / 1.656 / 1.813 m; 15 y 1.580 / 1.724 / 1.882 m; 16 y 1.643 / 1.788 / 1.946 m.
Plausibility of the stored statures for age 12-16 under that calibration: at 12 years the median player sits at the 44th percentile and all 117 lie between the 3rd and 97th
percentile; at 14 years the median is at the 2nd percentile (64 players below the 3rd, 53 inside); at 16 years 114 of 117 are below the 3rd.
The statures therefore fit a 12-year-old population (or a younger or smaller-than-average 13-14-year-old one); nothing in the repository
tells the players' ages (the team preset says 14 for all), and the stored statures carry the box measurement's error, so this is a
consistency check, not a finding about the players.

Run time: one Anny evaluation 16 ms mean on CPU (first call 118-159 ms, 85 s once for the cache); fits A and B for 117 players
took about 7.5 minutes; fits C and D (10-16 y) took a further 15.6 minutes (4 threads).

Silhouette fit: not possible here. A silhouette comparison against the `tools/fidelity_measure.py` masks needs the candidate drawn in the
viewer with a texture, a rig matched to the viewer's `BONE` table and the clothing, which does not exist for Anny (the Anny mesh has no
garments, hair, eyes, or the standard faces, and its `anny` rig has 104 bones against our 53). The topology option `makehuman` has 19,158
vertices (the MakeHuman base mesh, vertex order of the original base mesh, so `.mhclo` proxies could be fitted in principle; not tried),
our body mesh has 10,225. Only the skeleton-level numbers above are therefore available.

Noise statement: all models are deterministic; the fits are local optimisations with a fixed start, so a repeat gives the same numbers.
Differences of one to two percentage points in the RMS columns are not meaningful because the stored lengths carry the conventions noted
above and the build factors of up to 7 percent; the 2 to 5 percentage point gaps between own and Anny, and the parameter bounds being
hit, are larger than that but cannot be read as better or worse anatomy.

## Migration cost

- Anny cannot replace the preset and reshape code as it stands. The own chain is MPFB in Blender (`tools/template_build.py`,
  `tools/template_blender.py`, `tools/template_body.py`, `tools/template_cloth.py`, garments, hair cards, eyes, boots, standard faces,
  game-engine rig with the 22 bones of `pose-driver.ts`, the 026 `bodyModel` fitted per preset, texture atlas and GLB budget). Anny is a
  body only, on its own 104-bone rig, as a PyTorch module. Using it as the body would mean rebuilding the clothing and rig steps,
  `web/app/lib/scene/pose-driver.ts`, `body-model.ts`, the avatar-look mapping and the presets file; the figure check and the 026/027/028
  numbers would all have to be measured again.
- As an addition (a shape space for child bodies), what it would add is: a continuous age (infant to elder, calibrated height by age and sex
  from WHO data) and the proportions slider, for example to choose the template's age and height by the player's stature instead of
  scaling one 14-year-old figure by k. For this the candidate could be run offline once per player (16 ms per evaluation) and write
  a preset or the stretch into `build`, with no runtime dependency; the numbers above say the gain is not shown: the own template
  needs the same or less stretching against the stored skeleton (RMS on the five lengths 6.8 % against 7.0-7.3 % with the age free in 12-16 y,
  9.5-9.8 % at 14 y).
- Dependencies added if used offline: 1 package `anny` plus `torch` (776 MB), `warp-lang` (383 MB), `roma` and others; 1.5 GB for the
  environment, 1.4 GB of cache on first use, a Python 3.14 environment worked with the CPU wheel of torch. Files to change for the
  offline use: a new tool next to `tools/template_build.py`; nothing in `web/`.

## Decision

KEEP OWN: against the stored skeleton the own template needs the smaller stretch (RMS 9.1 % over seven lengths, 6.8 % over five, against
11.7-13.6 % and 9.5-9.8 % for Anny at 14 y, and 9.1-10.0 % and 7.0-7.3 % with the age free in 12-16 y), so Anny does not meet the class-B bar.
Taking zero stretch as the target (the repository has no report number for this) a quarter of the gap is 2.3 points over seven lengths (RMS 6.8 %):
the best Anny fit in the asked age range reaches 9.1 %, no gain; only with the age allowed down to 10 y does it reach 7.2 % (1.9 points, still
below the bar), and then at an age outside 12-16 for every player, with the fit's parameters at their bounds. A silhouette-level comparison is not
possible without building an Anny figure with garments and the viewer's rig. What Anny would add (and the own code lacks) is a
WHO-calibrated child shape space with a continuous age; that would be a COMPLEMENT for choosing the age and height of the template per
player offline, but nothing measured here shows a gain, so it is not adopted. Revisit if the owner wants age-dependent figures.

## Licence

Code: Apache-2.0 (`LICENSE` of the repository at the pinned commit). Data: the MakeHuman assets adapted from MPFB2 (`anny/data/mpfb2`)
are CC0 1.0 (`data/mpfb2/LICENSE.md` read in the installed package; the Face Units pack `faceunits01` is CC0 and the `soma` topology Apache-2.0
from SOMA-X according to the README, those files not opened); the calibration data under `shape_calibration` has no separate licence file (covered by the repository licence).
The README states that the optional `smplx` topology is downloaded from a separate archive for non-commercial use only; the default
model used here (topology `anny`, rig `anny`) does not use or download it. Nothing forbids our intended use of the default model; no
cost. (The register's note about "bundled smplx topology non-commercial" is only about the optional download, not bundled in 0.6.2.)
