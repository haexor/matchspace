# Evaluation record: pnlcalib

## Candidate

- Source: https://github.com/mguti97/PnLCalib (keypoint and line detection with HRNet, then calibration with a point-and-line refinement)
- Pinned commit: `42088864170f75ea02e76d20e9a9a1db59edb3e3` (clone at `data/work/eval/pnlcalib/src`)
- Checkpoints (GitHub release v1.0.0, sha256): `SV_kp` `7ea78fa76aaf94976a8eca428d6e3c59697a93430cba1a4603e20284b61f5113`,
  `SV_lines` `d72f4ed71734a2e3df9fa084f666e9b8adaef21bf69bac8952d6d3f970ff7455`, `SV_FT_WC14_kp`
  `b14e4f6e1cab2b6c2e46a860c0c3c9d2bc9312945a3d3a8c5e029235590c5c4d`, `SV_FT_WC14_lines`
  `63a2093748c18364c67e8801c2f0556ebd2b72c4312940faeccec927c742b0a3` (in `data/work/eval/pnlcalib/weights`)
- Environment: `data/work/eval/pnlcalib/venv` (Python 3.11, `torch 2.15.0+cpu`, opencv-python-headless, numpy, scipy, pyyaml, matplotlib,
  tqdm, pillow, shapely, lsq-ellipse, munkres; 1.3 GB venv, 1.0 GB weights). CPU only (`CUDA_VISIBLE_DEVICES=` empty, `--device cpu`);
  the example image of the repository runs in 24 s end to end.
- Scripts (git-ignored, written for this record): `data/work/eval/common/virtual_view.py`, `data/work/eval/common/spots.py`,
  `data/work/eval/pnlcalib/run_views.py`, `data/work/eval/pnlcalib/eval_pnl.py`; results `data/work/eval/pnlcalib/results_*.json`,
  `data/work/eval/pnlcalib/eval_*.json`. A copy of the source with a 90 m x 55 m pitch table is `data/work/eval/pnlcalib/src90`.

## Question

Own component: `tools/veo_camera.py` (calibration of the two panorama lenses against the standard pitch lines) as checked by
`tools/line_check.py`. Deciding measure: ground-position error by `line_check.py` on the stored background image of the lenses.
Threshold class C: median ground-position error (depth and across) at least 20 % lower than the own value, on both lenses.

## Method

**Inputs.** `data/work/veo-2026-11-01/background.png` (2048 x 2048: the two lens halves, 2048 x 1024 each; the lower part of each half
is compressed vertically by the sensor mapping, see `tools/veo_camera.py`). It is the player-free median image used by the own chain.
The own camera is `data/work/veo-2026-11-01/camera-eigen.json` (fit: 20 of 20 lines found, line median 0.30 px).

**Yardstick (what is the same as `line_check.py`, what is not).** `line_check.find()` is run unchanged with the own camera on scenes
705 and 722 (`scene_705.det.json`, `scene_722.det.json` with identity and keypoints files) and the background image. It returns line
spots: a standing ankle within 1.5 px of a standard line that is really bright in the background image; the true position is the
point of the line under the foot. This gives 383 spots (scene 705: 209, scene 722: 174; lens 0 / left: 142, lens 1 / right: 241; lines:
far touchline 177, centre circle 91, six-metre box right 61, others 54). For each spot the pixel of the ankle (ground plane at
the ankle height 0.07 m, as in `line_check.py`) and the middle of the bottom edge of the box (ground plane z = 0) are mapped to the ground by
the camera under test; the error is the distance to the true point in depth (viewing direction of the own camera, positive = further)
and across, as in `line_check.depth_across`. Not run: the `scene` and `feet` sources of `line_check.py` (no finished scene folder
`web/data/veo-scene-705-own` exists in this checkout, and `feet` needs the own camera format); the ankle pixel and box bottom are
therefore mapped by my own code `data/work/eval/common/spots.py` for both own and candidate, with the same function for the own camera
(`veo_camera.to_ground`). Reported below: ankle source (box source: own median depth -0.84 m, i.e. the box bottom is not the ankle).
Limits: the spots are selected with the own camera (ankle within 1.5 px of the projected own line), so the own across error is
optimistic by construction (0.01 m); the depth error contains the real offset between ankle and line (about 0.3 m). A candidate is scored
only on spots that fall inside its view.

**What the candidate gets as input.** It expects broadcast-like pinhole images. Two input kinds:
1. *Virtual views* (main approach): rectilinear views rendered from the background image with the own lens model (distortion, sensor
   mapping, `data/work/eval/common/virtual_view.py`), 960 x 540 px, rotated about the lens axes (yaw -40, -20, 0, 20, 40 degrees, pitch
   -10 and +10 degrees, field of view 70 and 90 degrees; 20 views per lens, 40 in total). No pitch knowledge was used to choose the
   views. This is favourable to the candidate and not independent of the own chain: the undistortion comes from the own lens data.
   A view pixel is mapped back to the lens pixel by the own model, so errors are measured on the same spots.
2. *Raw lens images* (2048 x 1024, resized by the library to 960 x 540): the candidate would have to cope with the distortion itself.

**Settings tried (3 approaches plus variants).**
- A: virtual views, `SV_kp`/`SV_lines`, default thresholds (keypoint 0.3434, line 0.7867), library's pitch table 105 m x 68 m, with PnL
  refinement (`--pnl_refine` equivalent: `heuristic_voting(refine_lines=True)`).
- B: as A with the pitch table changed to the 90 m x 55 m of this pitch (goal-line features 7.5 m towards the centre, touchlines to
  27.5 m; only the tables in `utils/utils_calib.py`; the penalty and goal areas are standard size and unchanged).
- C: as A with lower thresholds (keypoint 0.2, line 0.6).
- D: as A with the `SV_FT_WC14_*` weights.
Library frame to own frame: the library's frame has z down, so its y and z are mirrored (own = (x, -y)); the sign of x cannot be told
apart by a symmetric pitch, and both signs were evaluated; the table gives the sign with the lower error (chosen with the help of the own
camera, so this is a best case for the candidate; in run A the other sign was worse by more than 25 m in all three cases).
Commands: `cd data/work/eval/pnlcalib && PNL_SRC=src90 venv/bin/python run_views.py results_sv90.json weights/SV_kp weights/SV_lines`
(A and D without `PNL_SRC`, C with `KP_TH=0.2 LINE_TH=0.6`); evaluation
`.venv/bin/python data/work/eval/pnlcalib/eval_pnl.py data/work/eval/pnlcalib/results_sv.json data/work/eval/pnlcalib/eval_sv.json`.

## Results

Own camera on the 383 spots, ankle source: median depth error +0.22 m (spread 0.77 m), across 0.01 m, median distance 0.41 m;
lens 0 (left) 0.56 m (142 spots), lens 1 (right) 0.32 m (241 spots); scene 705 0.52 m, scene 722 0.30 m.
Own camera position (-0.07, -37.0, 5.5) m.

| Run (views that returned a camera, of 40 virtual views) | lens, view (yaw, pitch, field of view) | spots in view | candidate median distance to true point | own on the same lens | camera position found (own frame, m) |
|---|---|---|---|---|---|
| A (3 of 40) | 0, (20, 10, 70) | 142 | 16.6 m | 0.56 m | (0.4, -40.9, 5.6) |
| A | 1, (-40, 10, 70) | 172 | 1.29 m | 0.32 m | (-0.1, -31.5, 4.8) |
| A | 1, (-20, 10, 70) | 241 | 0.75 m | 0.32 m | (-0.1, -43.5, 6.2) |
| B, 90 x 55 table (3 of 40, one degenerate) | 0, (20, 10, 70) | 142 | 4.64 m | 0.56 m | (0.5, -49.2, 6.9) |
| B | 1, (-20, 10, 70) | 241 | 3.78 m | 0.32 m | (-0.3, -46.6, 7.1) |
| C, lower thresholds (6 of 40) | 0, (20, 10, 70) | 142 | 2.70 m | 0.56 m | (0.1, -48.8, 6.6) |
| C | 0, (40, 10, 70) | 138 | 2.80 m | 0.56 m | (-0.3, -49.1, 7.0) |
| C | 1, (-40, 10, 70) | 155 | 29.6 m | 0.32 m | (-1.8, -45.5, 4.8) |
| C | 1, (-40, 10, 90) | 241 | 24.0 m | 0.32 m | (-11.8, -96.5, 60.6) |
| C | 1, (-20, 10, 70) | 241 | 6.59 m | 0.32 m | (-0.2, -51.8, 8.1) |
| C | 1, (0, 10, 90) | 221 | 30.9 m | 0.32 m | (4.6, 89.5, 19.3) |
| D, `SV_FT_WC14` weights | all 40 views | - | no camera returned (0 of 40) | - | - |
| Raw lens image, A | lens 1 | 241 | degenerate result (focal length 4e-5) | 0.32 m | unusable |
| Raw lens image, B | lens 1 | 86 | 48.1 m | 0.32 m | (-1.8, -35.1, 8.5) |
| Raw lens image, C | lens 1 | 241 | 9.8 m | 0.32 m | (3.2, -45.1, 10.3) |

Raw lens 0 returned no camera in any setting. Counts of the 42 images (40 virtual, 2 raw) that returned a camera: A 4 (3 virtual, 1 raw), B 4 (3, 1), C 7 (6, 1), D 0.

Reading: the library finds a camera for 8 to 15 % of the virtual views, the camera position is in most results near the real one (distance
behind the touchline 31 to 52 m against 37 m, height 4.8 to 8 m against 5.5 m; three results are far off) but the ground position is not: the best single result (0.75 m,
run A, lens 1) is 2.3 times the own error on that lens, the best on lens 0 is 2.7 m (4.8 times the own value). Same view, different
thresholds: lens 1 (-20, 10, 70) gives 0.75 m (A), 3.78 m (B) and 6.59 m (C), so the result is not stable. Neither lens reaches the
threshold (at least 20 % lower than own) in any run.
Noise and limits: one pass per setting (the library is deterministic except for its RANSAC step); the spread between settings for the
same view is far larger than any difference that could matter. The comparison favours the candidate (own lens model used to make the
views, sign of x chosen with the own camera, best view per lens reported); it still does not come near the own chain. The library is
trained on moving broadcast cameras with the pitch filling the view and a pinhole image; this camera is a stitched two-lens panorama.
Raw lens images fail as expected. The 90 x 55 table is my change of the library tables and was not checked against the library's
own tests; it did not help.

## Migration cost

No migration: not adopted. For reference, using it would add torch (CPU wheel several hundred MB, 1.3 GB venv), 265 MB of weights per
network (two networks), a GPL-2.0-or-later code dependency, and still need the own lens model to make the input views, so
`tools/veo_camera.py` could not be removed; the library would at best add a second opinion on a view, not replace a line of the own
chain. Run time 6 s per view on CPU (about 29 s under load).

## Decision

KEEP OWN: no setting reaches the class C threshold. Best result on lens 1 is 0.75 m against 0.32 m own, on lens 0 2.7 m against 0.56 m
own; only 3 to 6 of 40 views return a camera at all, the same view moves between 0.75 m and 6.6 m with thresholds, the fine-tuned
weights return none, raw lens images fail (48 m or degenerate), and a pitch table adapted to 90 x 55 m did not help. Not blocked: it
runs on CPU. A second opinion on a distortion-free view of a calibrated broadcast-like camera is the only use left, and none is needed.

## Licence

Read from `data/work/eval/pnlcalib/src/LICENSE` at the pinned commit: code under GNU General Public License version 2 or (at your
option) any later version (SPDX `GPL-2.0-or-later`; the file carries the GPL v2 text). Weights released on GitHub Releases:
CC BY 4.0 (README, section "License": use, redistribute and bundle for any purpose, commercial included, with attribution; trained on
SoccerNet-Calibration under an expired research agreement). Third-party: HRNet files (MIT, Microsoft), `sn_calibration/` for
evaluation only. Intended use: running it as a separate process in an offline tool would not link it into the product; copying its
code into the product would bring the copyleft along. Not adopted, so no action and no cost; if it were ever adopted, the
copyleft question would need a decision first.
