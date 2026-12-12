# Evaluation record: synloc-keypoint

## Candidate

- Source: the two-keypoint form of the Spiideo SoccerNet SynLoc task (a model that predicts a `pelvis` and a `pelvis_ground` keypoint per player; the ground point is ray-cast through the camera onto the pitch plane). Reference baseline: https://github.com/Spiideo/mmpose (branch `spiideo_scenes`, YOLOX-pose in mmpose, configs `configs/body_bev_position/spiideo_soccernet/`, keypoints defined in `configs/_base_/datasets/spiideo_soccernet_synloc.py`) and the dev kit https://github.com/Spiideo/sskit.
- Pinned: nothing was installed. Looked at the default branches as of 2026-12-11 through the public GitHub API only.
- Checkpoints: **none obtainable.** The README of the baseline links the trained models (YOLOX-tiny, -s, -m at 640 and 960) to `https://research.spiideo.com/login/index.html`, and the training data (Spiideo SynLoc images, needed to train an own model) is distributed from `research.spiideo.com` after registering. No weights or data are on GitHub, Hugging Face (search for `synloc`: no model, no dataset) or PyPI. Registering an account with the data provider was not done (it is the owner's decision, and the model would still be trained on synthetic stadium renderings from another camera, not on a panorama).
- Environment: `data/work/eval/synloc-keypoint/` (scripts `pelvis_eval.py`, outputs `pelvis_705.json`, `pelvis_722.json`). Project interpreter read-only, CPU only, no new dependency.

## Question

Own component: the foot point of a player. Today there are three own foot points, all scored by `tools/line_check.py`: `box` (middle of the bottom edge of the detector box, as in `tools/track_players.py`), `feet` (ground point under the pelvis from the keypoints, `scene_positions.feet_on_ground`: hip height 0.51 of body height along the hip ray, distance from the standing ankle) and `scene` (the finished scene position, smoothed). Deciding measure: ground-position error (depth along the viewing direction and across it) against line spots, scenes 705 and 722. Threshold class C: median ground-position error at least 20 % lower than the own value on both lenses.

## Method

1. The real candidate (a trained pelvis and ground-point model) cannot be run, see Candidate. What can be measured is what its idea contributes on our inputs: a pelvis keypoint with a height prior, ray-cast to the ground, without the box and without the ankles. `data/work/eval/synloc-keypoint/pelvis_eval.py` reuses `tools/line_check.py` unchanged (same line spots, same `depth_across`, same `box`, `feet` and `scene` sources) and adds one source `pelvis`: the middle of the two hip keypoints of the own ViTPose output (`scene_*.det.json.keypoints.npz`, confidence at least 0.5) ray-cast to the plane at hip height (0.51 of 1.70 m) with `veo_camera.to_ground`; the point on the ground under it is the answer. This is the SynLoc output form with our keypoints as a stand-in for the learned `pelvis` point; it is a **surrogate, not the SynLoc model**. A learned `pelvis_ground` point would remove the height prior, which the surrogate cannot show.
2. Commands: `.venv/bin/python data/work/eval/synloc-keypoint/pelvis_eval.py data/work/veo-2026-11-01/scene_705.mp4 data/work/veo-2026-11-01/scene_705.det.json data/work/veo-2026-11-01/camera-eigen.json <scene folder veo-szene-705-eigen> data/work/eval/synloc-keypoint/pelvis_705.json`, same for 722. The scene folders live in the main checkout's `web/data/`. As cross-check, the unchanged `tools/line_check.py` gives for 705: scene 208 spots depth +0.80 m across 0.12 m, box 218 spots -0.81 m / 0.12 m, feet 216 spots +0.54 m / 0.13 m (identical to the script's numbers).
3. Truth: the standing ankle on a pitch line (line spots, 218 in 705, 176 in 722, as `line_check.py` finds them). Body centre and standing foot are up to 0.3 m apart (documented in `line_check.py`), which is the same for all sources. Veo was not used at all.
4. Pitch-space NMS in its real SynLoc form (replace the IoU suppression inside the tiled detector): needs the raw, unsuppressed detector output, which means a tiled detector run; `records/pitch-space-nms.md` already measured the part that works on stored boxes (nothing beyond noise). Not cheap here (the stored files only hold suppressed boxes), so not done.

## Results

Median error against the line spots in metres (depth is signed, positive means further from the camera than the truth; "across" is the median absolute error across the viewing direction; "euclid" is the median distance). Lens 0 and lens 1 are the two halves of the panorama.

| Scene, lens | spots | scene (own, smoothed) euclid | box euclid | feet (own keypoints) euclid | pelvis surrogate euclid | pelvis depth / across |
|---|---|---|---|---|---|---|
| 705, lens 0 | 85 | 0.86 | 0.49 | 0.55 | 0.38 | -0.35 / 0.10 |
| 705, lens 1 | 133 | 0.78 | 0.96 | 0.56 | 0.42 | -0.37 / 0.15 |
| 705, both | 218 | 0.84 | 0.83 | 0.56 | 0.39 | -0.36 / 0.13 |
| 722, lens 0 | 62 | 0.88 | 0.67 | 0.65 | 0.41 | -0.37 / 0.12 |
| 722, lens 1 | 114 | 0.58 | 1.16 | 0.35 | **1.41** | -1.39 / 0.15 |
| 722, both | 176 | 0.68 | 0.93 | 0.42 | 0.82 | -0.81 / 0.14 |

Against the own value in the sense of class C ("at least 20 % lower on both lenses", all four cases): against `box` the surrogate wins in three of four cases (-23 %, -56 %, -39 %) and loses on 722 lens 1 (+21 %). Against `feet`, the own keypoint foot point, it wins in three cases (-31 %, -26 %, -37 %) and loses on 722 lens 1 by a factor of four (1.41 m against 0.35 m). Against `scene` it loses on 722 lens 1 (1.41 m against 0.58 m). Across-viewing error is the same for all sources (0.10 to 0.16 m); everything is decided by depth. The depth bias of the surrogate changes from -0.37 m to -1.39 m between two lenses of the same camera, so it is a calibration or hip-height problem on that lens, not something a learned point would obviously fix.

Noise: 62 to 133 spots per lens, spread between 0.6 and 0.7 m (interquartile depth) in the unchanged tool; differences of 0.1 m in medians are within it. The 722 lens 1 loss (0.9 to 1.0 m) is far outside it.

## Migration cost

- If the real model had been obtainable: a second detector family (mmpose with YOLOX-pose, PyTorch 1.x era), a training or download step behind a registration, a model trained on synthetic Spiideo renderings of other stadiums with perspective cameras (not on a 4K panorama of two stitched fisheye lenses, where our players are 25 by 55 px), and a ground-point ray-cast we already have (`veo_camera.to_ground`). Roughly a new `tools/synloc_points.py` of 100 lines plus an extra environment of several hundred MB; no dependency could be reduced.
- For the surrogate: nothing; it adds nothing the own `feet` source does not already have, and it is worse on one lens.
- Nothing was changed in `tools/`.

## Decision

NOT RUNNABLE: the trained SynLoc keypoint models and the SynLoc training data are only available after registering at `research.spiideo.com` (no weights or data on GitHub or Hugging Face), so the real candidate could not be tested; training an own model without that data is not possible. The surrogate that carries only the idea (hip keypoint with a height prior, ray-cast to the plane) beats the box foot point in three of four scene-and-lens cases but is 1.41 m against 0.35 m (feet) and 0.58 m (scene) on scene 722 lens 1, so even as an idea it does not meet class C on both lenses and both scenes, and the own `feet` source already is a pelvis-and-ankle ground point from keypoints. If the owner decides to register with Spiideo, the follow-up is a single run of the downloaded YOLOX-m 960 model on tile crops, scored with this same script; until then the answer is KEEP OWN in practice.

## Licence

- Reference code `Spiideo/mmpose` (branch `spiideo_scenes`): Apache-2.0 (licence file in the repository, GitHub reports `apache-2.0`).
- `Spiideo/sskit` (dev kit, metric and coordinate tools): no licence file (GitHub reports none), so not read and not used.
- Model weights and the SynLoc data: terms are those of the registration at `research.spiideo.com`; not read, because registering was not done. Action to get them: the owner registers an account with the provider and reads the data licence; unknown whether commercial use is allowed. Cost: none known. No code or weights were downloaded.
