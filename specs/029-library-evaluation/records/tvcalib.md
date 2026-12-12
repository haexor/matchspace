# Evaluation record: tvcalib

## Candidate

- Source: https://github.com/mm4spa/tvcalib (segment-based camera calibration; DeepLabV3 line segmentation, then gradient descent on
  camera pose and field of view with an optional radial distortion k1, k2)
- Pinned commit: `1222c5230af2742395d74918ed6f34eb2b9bf7f9` (clone at `data/work/eval/tvcalib/src`); its submodule `sn_segmentation`
  (https://github.com/jtheiner/sn-calibration-segmentation) at `ffdb3088ffb6c89f28249f330d2e9ca6be3c8094`
- Checkpoint: segmentation model `train_59.pt` from the link in the repository README (https://tib.cloud/s/x68XnTcZmsY4Jpg/download/train_59.pt),
  sha256 `ec551dc181692e1758c953e9bffde718664cebd19f39b674918f7a4588ca9066` (467 MB, `data/work/eval/tvcalib/weights/train_59.pt`)
- Environment: `data/work/eval/tvcalib/venv` (Python 3.9, `torch 1.11.0+cpu`, `torchvision 0.12.0+cpu`, `kornia 0.6.3`,
  `pytorch-lightning 1.5.10`, `torchmetrics 0.7.3`, `SoccerNet 0.1.34`, `numpy 1.23.5`, pandas 1.4.1, scipy 1.8.0,
  opencv-python-headless 4.5.5.62, matplotlib 3.5.1, seaborn 0.11.2, `setuptools<70`; 1.3 GB). CPU only. Two fixes were needed to run
  at all and were done outside the library source: (1) the old torch wheel refuses to load on this kernel ("cannot enable executable
  stack"), the executable-stack flag of `venv/.../torch/lib/libtorch_cpu.so` was cleared; (2) the checkpoint was saved on a CUDA
  device, so `torch.load` is wrapped with `map_location="cpu"` in my script. The README environment (conda, torch 1.11, kornia 0.6.3)
  was otherwise followed.
- Scripts (git-ignored, written for this record): `data/work/eval/common/virtual_view.py`, `data/work/eval/common/spots.py`,
  `data/work/eval/tvcalib/run_views.py` (the steps of the repository's `inference.ipynb` as a script), `data/work/eval/tvcalib/eval_tv.py`;
  results `data/work/eval/tvcalib/res_*.json`, `data/work/eval/tvcalib/eval_*.json`

## Question

Own component: `tools/veo_camera.py` (calibration of the two panorama lenses against the standard pitch lines) as checked by
`tools/line_check.py`. Deciding measure: ground-position error by `line_check.py` on the stored background image of the lenses.
Threshold class C: median ground-position error (depth and across) at least 20 % lower than the own value, on both lenses.

## Method

**Inputs, own camera and yardstick** are the same as in `specs/029-library-evaluation/records/pnlcalib.md` (same 383 line spots of scenes
705 and 722 found by the unchanged `line_check.find()` with `data/work/veo-2026-11-01/camera-eigen.json` on
`data/work/veo-2026-11-01/background.png`; ankle pixel mapped to the ground plane at 0.07 m; error = distance to the true point under the
foot; own median distance 0.41 m overall, 0.56 m on lens 0, 0.32 m on lens 1). Limits as there: spots selected with the own camera (own
across error optimistic), the `scene` and `feet` sources of `line_check.py` not run, candidate scored only on spots inside its view.

**Candidate input.** The library expects 16:9 broadcast images (it resizes to 1280 x 720 and its point selection assumes 455 x 256).
- *Virtual views* (main approach): rectilinear views rendered from the background image with the own lens model, 1280 x 720 px, yaw -40, -20,
  0, 20, 40 degrees, pitch -10 and +10, field of view 70 and 90 degrees, 20 views per lens, 40 in total (not independent of the own chain:
  the undistortion comes from the own lens data; favourable to the candidate).
- *Raw lens images* (2048 x 1024, stretched to 1280 x 720 before the library sees them; lens distortion present).

**Settings (4 approaches).** Pipeline as in `inference.ipynb`: segmentation, extremity points, 2000 optimisation steps (AdamW, the
library's `get_cam_distr` prior "main camera, centre": camera 40 to 110 m from the centre line, 5 to 40 m high), one start per image
(the library starts at the mean of the prior; seed 0 for the point sampling).
- A: virtual views, library pitch 105 m x 68 m, no lens distortion.
- B: virtual views, pitch 90 m x 55 m given to the library through its own constructor
  (`SoccerPitchSNCircleCentralSplit(90, 55)`).
- C: raw lens images, 105 x 68 m, without and with the library's lens distortion (`--lens-dist`: k1 in [0, 0.5], k2 in [-0.1, 0.1]), and
  with 400 and 800 steps as well as 2000.
- D: raw lens images, 90 x 55 m, with lens distortion.
Library frame to own frame: z down, so y and z are mirrored (own = (x, -y)); the sign of x cannot be told apart on a symmetric pitch, both
were evaluated and the table gives the sign with the lower error (chosen with the own camera: best case for the candidate).
Commands: `cd data/work/eval/tvcalib && venv/bin/python run_views.py res_virtual_std.json`, `... res_virtual_90.json --length 90 --width 55`,
`... res_raw_std_ld.json --set raw --lens-dist [--steps 400]`; evaluation `.venv/bin/python data/work/eval/tvcalib/eval_tv.py
data/work/eval/tvcalib/res_virtual_std.json data/work/eval/tvcalib/eval_virtual_std.json`. For raw images with lens distortion the
distorted ankle pixel is undistorted with the returned k1, k2 (fixed-point inversion of the radial model) before the ground
intersection.

## Results

Own camera: position (-0.07, -37.0, 5.5) m; true field of view of the views 70 or 90 degrees.

| Run | Images | Images with at least 100 spots in view | Median distance to true point: best / median over those images | within 1 m / within 5 m | Camera positions returned |
|---|---|---|---|---|---|
| A: virtual, 105 x 68 | 40 | 9 | 7.3 m / 23.1 m | 0 / 0 | 17 to 342 m behind the centre line, height -13 to 113 m |
| B: virtual, 90 x 55 | 40 | 11 | 3.2 m / 32.7 m | 0 / 1 | 18 to 327 m, height -11 to 104 m |
| C: raw lens 1, 105 x 68, no distortion | 2 | 1 | 31.2 m | 0 / 0 | (1.8, -85.2, 18.1) |
| C: raw lens 1, with distortion, 2000 / 800 / 400 steps | 2 | 1 | 9.7 m (800 steps), 25.9 m (400), no valid result (2000: NaN) | 0 / 0 | (-0.6, -85.0, 29.3) at 800 steps |
| D: raw lens 1, 90 x 55, with distortion | 2 | 1 | 14.7 m | 0 / 0 | (24.3, -81.4, 62.7) |

Raw lens 0 with lens distortion: the optimisation turned to NaN in every setting (2000, 800, 400 steps, both pitch sizes), no camera.
Raw lens 0 without distortion: 19.4 m on 9 spots (camera (-59.4, -39.7, 2.7)).
The best single value of run B (3.2 m) comes from a view whose returned camera is 99 m high; the best of A (7.3 m) has a camera 172 m
away at 63 m height. The field of view returned for the first four views of run A is 141, 84, 60, 75 degrees for true 70 or 90.
Choice by the library's own measure (lowest reprojection loss per lens, as its self-verification would): run A lens 0 picks a camera
93 m behind the centre line (no spot in view), lens 1 a camera 96 m away at 19 m height with 17.4 m error; run B lens 1 13.9 m.
Own: 0.56 m (lens 0), 0.32 m (lens 1). The threshold (at least 20 % lower than own on both lenses) is missed by a factor of 6 or more (best image 3.2 m against 0.56 m; typical 10 to 30 times).
Run time on CPU: segmentation 40 images 80 to 100 s, calibration of 40 images 2000 steps 130 to 145 s (load average of the machine
was 40 to 70 during these runs, so the real figures are smaller).
Noise and limits: one pass per setting (point sampling seeded); the library has no random restart (start at the prior mean), and the
failures are not close calls: among images with at least 100 spots in view no run has more than one image under 5 m (a few images with 2 to 4 spots in view score
under 1 m, which is too few to count). The comparison favours the candidate (own lens model for the
views, sign of x chosen with the own camera, best views reported). The camera prior of the library (broadcast cameras 40 to 110 m
from the centre line and 5 to 40 m high, moving broadcast views with the pitch filling the image) does not describe this camera (37 m,
5.5 m); I did not retrain or change the prior. A start at the own camera (use as refinement of the own result) was not tried: the own fit
already has 0.30 px line median and the library would have to improve on that.

## Migration cost

No migration: not adopted. For reference: Python 3.9 environment with torch 1.11 (needs the executable-stack workaround on this kernel),
pytorch-lightning 1.5.10, kornia 0.6.3, SoccerNet 0.1.34 and numpy 1.23.5 (all old pins that conflict with the project's current
stack, so it would have to stay a separate process), 1.3 GB environment, 467 MB weights, a git submodule without a licence file, and the
own lens model would still be needed to make the input views, so `tools/veo_camera.py` could not be removed.

## Decision

BLOCKED: the existing table uses Euclidean medians on spots visible in each candidate view, while class C requires depth and across medians
on matching spots for both the candidate and own camera, separately for both lenses. These results cannot establish the registered
threshold. Re-run the comparison with the same in-view spots and report both components per lens before deciding; the current large errors
and implausible camera positions remain diagnostic evidence, not a class C verdict. The library runs on CPU, so this is a measurement gap,
not an access or hardware blocker.

## Licence

Read from `data/work/eval/tvcalib/src/LICENSE` at the pinned commit: MIT License, Copyright (c) 2022 MM4SPA (use, copy, modify,
distribute, sell allowed with the notice; no warranty). Not covered by it: the submodule `sn_segmentation` has no licence file at the
pinned commit, and the checkpoint `train_59.pt` comes with no licence statement (trained on SoccerNet-Calibration, whose data carries
its own terms). Intended use: offline tool only; if it were ever adopted, the licence of the segmentation code and weights would need
to be clarified with the authors. Not adopted, so no action and no cost.
