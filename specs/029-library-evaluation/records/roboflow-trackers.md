# Evaluation record: roboflow-trackers

## Candidate

- Source: https://github.com/roboflow/trackers (ByteTrack, BoT-SORT, OC-SORT trackers; also SORT, McByte, CBIoU, not evaluated).
- Pinned: PyPI release `trackers==2.7.1` (installed 2026-12-11), with `supervision==0.33.2`, `numpy==2.5.5`, `scipy==1.18.1`, `opencv-python==5.1.0.95`, Python 3.12.14. No commit hash: installed from the release, not from a checkout.
- Environment: `data/work/eval/roboflow-trackers/venv` (31 packages, 697 MB, no torch; CPU only, `CUDA_VISIBLE_DEVICES` empty). Scratch scripts and raw outputs: `data/work/eval/roboflow-trackers/sweep.py`, `fragments.py`, `out/`.
- Checkpoints: none. These trackers use boxes only; BoT-SORT's optional appearance model (`reid_model`) and camera-motion compensation were not used (the panorama camera is static).

## Question

Own component: `tools/track_players.py`. Deciding measure: coverage, purity, identity switches, run time by `tools/detector_bench.py measure` on scenes 705 and 722 at confidence thresholds 0.2, 0.3, 0.4. Threshold class P: coverage and purity at least +3 points on both scenes, or at least 30 % fewer identity switches, and no other of these measures worse by more than 1 point; noise is 1 to 2 points (README, "Detector comparison", 2026-11-28); a tie is KEEP OWN.

## Method

- Inputs: `data/work/veo-2026-11-01/scene_705.det.json` and `scene_722.det.json` (YOLO11m boxes), camera `data/work/veo-2026-11-01/camera-eigen.json`, Veo export `data/raw/veo/2026-11-01` with `data/work/veo-2026-11-01/veo_align.json`, START 705 and 722 (the scene number is the start second, as in the README commands). Veo is only the second opinion built into the existing scoring (`track_players.compare_veo`); it is not truth and it was not used for anything else here.
- Adapter (T017): `tools/detector_bench.py`, `external_tracker()` and `known_trackers()` register `bytetrack`, `botsort`, `ocsort` (library defaults) and `bytetrack-tuned`, `botsort-tuned`, `ocsort-tuned`. The adapter calls the candidate in its own environment as a subprocess (the runner source is a string in that file; boxes go in and track numbers come out as JSON). Choices:
  - The candidates work in image pixels, one tracker per lens, so they follow boxes in the lens image. They get exactly the boxes the own tracker would track: `track_players.detections()` (pitch filter, boxes inside boxes removed, same person in both lenses once). The foot points of those rows are already projected onto the grass with the same calibration (`tools/veo_camera.py`), so the followed boxes carry ground positions and the same `compare_veo` scores both trackers. Only the association differs, not the detection preparation.
  - Tracks of the two lenses stay separate: the candidates have no hand-over at the lens edge, the own tracker tracks both lenses together on the ground.
  - The candidates know nothing of shirt colour; the track colour is the majority colour of its boxes. Tracks shorter than 1 s are dropped, as in the own result.
  - BoT-SORT with `enable_cmc=False` (static camera), no appearance model. `frame_rate` is the video frame rate; `lost_track_buffer` stays at 30 (1 s at 30 fps, the same as the own `MAX_COAST`).
  - "tuned" variants set the confidence split to 0.3 (`track_activation_threshold=0.3`, `high_conf_det_threshold=0.3`; the defaults 0.7 and 0.6 treat most boxes of this detector as low confidence); OC-SORT-tuned also `lost_track_buffer=90`, `minimum_iou_threshold=0.1`. About ten variants were tried on both scenes at threshold 0.3 (`out/sweep_*`); the chosen ones are not independent of the two scenes (selection in favour of the candidates, so the table is generous to them).
- Commands: `export CUDA_VISIBLE_DEVICES=; .venv/bin/python tools/detector_bench.py measure data/work/veo-2026-11-01/scene_705.det.json data/work/veo-2026-11-01/camera-eigen.json data/raw/veo/2026-11-01 data/work/veo-2026-11-01/veo_align.json 705 --thresholds 0.2,0.3,0.4 [--tracker NAME]`, same with `scene_722` and 722.
- Extra measure (not in the existing tool): tracks per Veo player (players with at least 1 s in a track), and the candidate followed by the own `track_players.stitch()` so that both have the same fragmentation (`fragments.py`). Reason: identity switches are only counted inside a track, so a tracker that cuts a player into more pieces has fewer chances to switch.

## Results

Coverage % / purity % / identity switches (tracks in brackets). Own and candidates on the same boxes, same scoring.

| Tracker | Scene | conf 0.2 | conf 0.3 | conf 0.4 |
|---|---|---|---|---|
| own | 705 | 94/93/7 (53) | 94/94/8 (52) | 94/94/8 (50) |
| own | 722 | 91/90/7 (65) | 90/89/9 (63) | 89/89/10 (57) |
| ByteTrack | 705 | 93/94/10 (78) | 93/94/9 (80) | 92/96/5 (81) |
| ByteTrack | 722 | 89/91/9 (68) | 88/91/11 (71) | 88/94/6 (71) |
| BoT-SORT | 705 | 91/96/7 (79) | 92/96/6 (80) | 91/96/5 (81) |
| BoT-SORT | 722 | 87/93/5 (81) | 87/92/5 (84) | 87/93/4 (81) |
| OC-SORT | 705 | 82/94/5 (72) | 82/94/5 (72) | 82/94/5 (72) |
| OC-SORT | 722 | 77/95/3 (78) | 77/95/3 (78) | 77/95/3 (77) |
| ByteTrack tuned | 705 | 93/94/7 (81) | 93/95/7 (82) | 93/95/4 (85) |
| ByteTrack tuned | 722 | 90/91/9 (76) | 89/92/10 (78) | 88/93/9 (77) |
| BoT-SORT tuned | 705 | 93/95/6 (84) | 93/95/6 (84) | 93/96/4 (83) |
| BoT-SORT tuned | 722 | 89/94/3 (91) | 89/94/3 (92) | 89/94/3 (92) |
| OC-SORT tuned | 705 | 88/96/4 (60) | 88/95/6 (60) | 88/95/4 (59) |
| OC-SORT tuned | 722 | 86/92/9 (56) | 86/92/9 (55) | 85/90/8 (56) |

The own numbers at 0.2 reproduce the README values (94/93/7 and 91/90/7). Noise: one to two points on two scenes with 18 players each; switch counts are 3 to 11 events, so one event moves a count by 10 to 30 %.

Fragmentation (`fragments.py`, same boxes), confidence 0.4:

| Tracker | Scene | tracks per Veo player | coverage/purity/switches |
|---|---|---|---|
| own | 705 | 2.17 | 94/94/8 |
| BoT-SORT tuned | 705 | 3.33 | 93/96/4 |
| BoT-SORT tuned + own stitch | 705 | 2.39 | 93/93/8 |
| ByteTrack tuned + own stitch | 705 | 2.50 | 93/90/11 |
| own | 722 | 2.06 | 89/89/10 |
| BoT-SORT tuned | 722 | 3.33 | 89/94/3 |
| BoT-SORT tuned + own stitch | 722 | 2.33 | 89/91/7 |
| ByteTrack tuned + own stitch | 722 | 2.50 | 88/90/9 |

Run time: the own tracker takes about 50 s per threshold on one CPU core; the adapter run (subprocess, box preparation, the candidate) takes 4 to 15 s per threshold wall time, the candidate's association itself is a few seconds. Speed is not a deciding reason: the own tracker is not on a deadline.

Reading against class P:
- Library defaults: ByteTrack and BoT-SORT lose 1 to 3 points of coverage (BoT-SORT at 0.4: 91 and 87 against 94 and 89), OC-SORT loses 12 to 14 points. No default variant clears P.
- Only BoT-SORT tuned at confidence 0.4 formally meets the switch branch on both scenes (8 to 4 and 10 to 3, that is 50 % and 70 % fewer, coverage -1 and 0, purity +2 and +5). At 0.2 (7 to 6, 14 %) and 0.3 (8 to 6, 25 %) scene 705 does not reach 30 %.
- That gain comes with 3.3 tracks per player instead of 2.1 to 2.2 (83 and 92 tracks against 50 and 57). When the own `stitch()` brings the candidate to the same fragmentation (2.4 tracks per player), its switches are 8 and 7 against 8 and 10 for own, purity 93 and 91 against 94 and 89: a tie within noise. The earlier comparison treated more tracks per player as a disadvantage too (README, RF-DETR).

## Migration cost

- Adding it to the project would replace the association step of `tools/track_players.py` (`track()`, about 90 lines) by per-lens pixel tracking, and would then have to redo what the own tracker does on the ground: lens hand-over, the depth/across measurement noise, the shirt-colour cost, duplicate removal, `stitch()`. `tools/own_scene.py`, `tools/identity_link.py` and `tests/test_own_scene.py` read the own result form (there is no test file for `tools/track_players.py` itself) (`frames` rows with ground position, lens, box number); an adapter like the one in `tools/detector_bench.py` could keep that form.
- Dependencies added: `trackers`, `supervision` plus about 29 transitive packages in the evaluation environment (the project already has numpy, scipy, opencv); no torch, no model file.
- Left in the repository (measurement only, T017): `external_tracker()`, `tracks_from_rows()`, the runner string and six registered names in `tools/detector_bench.py`, two tests in `tests/test_detector_bench_tracker.py`. The adapter needs `data/work/eval/roboflow-trackers/venv`; without it `measure --tracker bytetrack` stops with a clear message.

## Decision

KEEP OWN: no candidate beats the own tracker on both scenes. The library defaults lose coverage (BoT-SORT 91 and 87 against 94 and 89 at 0.4, OC-SORT about 12 points). The only variant that meets the letter of class P (BoT-SORT with the confidence split at 0.3, confidence 0.4: switches 8 to 4 and 10 to 3, coverage -1 and 0) does so by cutting each player into 3.3 pieces instead of 2.1; with equal fragmentation it ties with own (switches 8 and 7 against 8 and 10, purity 93 and 91 against 94 and 89), and the candidate parameters were chosen on these same two scenes. Two scenes and 3 to 11 switch events cannot support more. The coordinator may want to look at this borderline reading before the summary.

## Licence

Apache License 2.0 (read from `LICENSE` in the `trackers-2.7.1` distribution: "Apache License, Version 2.0, January 2004"). Nothing forbidden for the intended use; patent grant and notice duties apply when redistributed. `supervision` (dependency) was not checked. No cost.
