# Evaluation record: pitch-space-nms

## Candidate

- Source: the idea of suppressing person detections by distance on the ground plane instead of image IoU, as used by the SynLoc submission (rank 3 of the SoccerNet game-state challenge); the research report (`specs/029-library-evaluation/research-report-de.md`) names it, the reference code has no licence file. There is no library to install.
- Pinned: not applicable (no package, no commit). Implemented from the description in one scratch script, `data/work/eval/pitch-space-nms/pitch_nms.py` (about 35 lines, project environment, no new dependency).
- Environment: `data/work/eval/pitch-space-nms/` (scripts, suppressed detection files `scene_*_d*.det.json`, raw outputs `measure_*.txt`). No separate virtual environment is needed. CPU only.

## Question

Own component: `tools/detector_fusion.py` (box merging) and the IoU-based box handling before the tracker. Deciding measure: coverage, purity and identity switches by `tools/detector_bench.py measure` on scenes 705 and 722 with suppression in metres on the ground plane. Class P: coverage and purity at least +3 points on both scenes, or at least 30 % fewer identity switches, and nothing else worse by more than 1 point; noise one to two points; ties are KEEP OWN.

## Method

- Rule implemented: per frame, boxes are taken by falling confidence; a box whose foot point (bottom centre of the box, projected with `tools/veo_camera.py` and the own calibration `camera-eigen.json`) lies closer than D metres to the foot point of an already kept box of the same lens is dropped. Boxes that do not project onto the ground (above the horizon) are kept. D = 0.3, 0.6 and 1.0 m. The suppression is applied to the stored detections of scenes 705 and 722 (`data/work/veo-2026-11-01/scene_*.det.json`), then the own tracker is scored on the result with `detector_bench.py measure ... --thresholds 0.2,0.3,0.4` (camera `camera-eigen.json`, Veo export `data/raw/veo/2026-11-01`, `veo_align.json`, START 705 and 722). Veo is only the second opinion built into the existing scoring.
- Limit of this test: the stored boxes already went through the detector's own IoU suppression, so only a second suppression stage can be tested, not the replacement of the IoU suppression inside the detector (that needs the raw, unsuppressed detector output, that is a detector run, which needs the card for the tiled detectors; not done). With D = 0.3 m only 39 to 106 boxes per scene (0.1 to 0.2 %) are removed, with 0.6 m about 3.6 to 3.8 %, with 1.0 m about 12 % (the counts include boxes off the pitch, which the own tracker discards anyway).
- Commands: `.venv/bin/python data/work/eval/pitch-space-nms/pitch_nms.py data/work/veo-2026-11-01/scene_705.det.json data/work/veo-2026-11-01/camera-eigen.json data/work/eval/pitch-space-nms/scene_705_d0.6.det.json 0.6`, then `.venv/bin/python tools/detector_bench.py measure data/work/eval/pitch-space-nms/scene_705_d0.6.det.json data/work/veo-2026-11-01/camera-eigen.json data/raw/veo/2026-11-01 data/work/veo-2026-11-01/veo_align.json 705 --thresholds 0.2,0.3,0.4`; same for 722 and the other distances.

## Results

Coverage % / purity % / identity switches, own tracker on the same boxes.

| Variant | Scene | conf 0.2 | conf 0.3 | conf 0.4 |
|---|---|---|---|---|
| own, no extra suppression | 705 | 94/93/7 | 94/94/8 | 94/94/8 |
| D = 0.3 m | 705 | 94/93/7 | 94/94/8 | 94/94/8 |
| D = 0.6 m | 705 | 93/93/6 | 93/93/7 | 91/94/6 |
| D = 1.0 m | 705 | 93/92/6 | 93/91/7 | 93/92/6 |
| own, no extra suppression | 722 | 91/90/7 | 90/89/9 | 89/89/10 |
| D = 0.3 m | 722 | 91/90/7 | 90/89/9 | 89/88/11 |
| D = 0.6 m | 722 | 91/89/8 | 90/88/10 | 89/88/10 |
| D = 1.0 m | 722 | 90/90/9 | 89/89/8 | 89/90/9 |

No variant is better than the own handling beyond noise on both scenes: coverage and purity move by at most one to two points and mostly downwards (D = 1.0 m on 705: purity 91 to 92 against 93 to 94), switch counts move by one or two events either way (705: 8 to 6 or 7, 722: 9 to 8 or 10). Two scenes, 18 players each, noise one to two points.

## Migration cost

- If it had won: a new function in `tools/detector_fusion.py` (about 25 lines, needs the camera, so a new dependency of that module on `tools/veo_camera.py` for the ground projection, which `tools/track_players.py` already uses) and one call before `track_players.track()` in `tools/own_scene.py` and `tools/veo_scene.py`; tests in `tests/test_detector_fusion.py`. No new package. Nothing was changed in `tools/detector_fusion.py` for this record.

## Decision

KEEP OWN: suppression in metres on top of the stored (already IoU-suppressed) boxes changes nothing beyond noise on scenes 705 and 722 (0.3 m removes almost nothing, 0.6 m and 1.0 m cost up to 3 points of coverage or purity for at most 1 to 2 fewer switches). The own tracker already removes boxes inside boxes and the same person in both lenses (`track_players.detections()`). The real SynLoc form (replacing the IoU suppression of the tiled detector itself) was not testable on stored detections; it would need a detector run on the card and is a possible follow-up only if tile duplicates become a problem again.

## Licence

No library and no licence file: the idea is described in the SynLoc paper; the reference code has no licence file, so none of it was read or used. The scratch script is written from the description. No cost.
