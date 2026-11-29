# Quickstart: Checking Shirt Numbers

**Feature**: [spec.md](spec.md) | **Interfaces**: [contracts/](contracts/)

Checks the feature end to end on the two reference scenes. The prerequisites are the intermediate results from
the README (step 5): scene video, detections with colours, joint keypoints, camera. Everything lies locally
under `data/work/` and `data/raw/` and is not checked in.

```sh
V=data/raw/veo/2026-11-01   # Veo raw data, only for the measurement
W=data/work/veo-2026-11-01
```

## 0. Unit tests

```sh
.venv/bin/python -m unittest discover -s tests
```

**Expected**: All tests green. What is checked:
- voting and assignment without duplicate numbers, merging, squad filter;
- referees without a number;
- back detection from joint keypoints;
- synthetic crops;
- counting in the measurement.

## 1. Train the recogniser (once)

```sh
.venv/bin/python tools/jersey_reader.py train --negatives $W/scene_705.det.json $W/scene_722.det.json
```

**Expected**:
- `models/jersey-digits.pt` is created.
- The hit rate on the held-out synthetic set is printed (for comparison between runs; the set deliberately
  contains many barely legible examples).
- During training, no connection goes outside. To verify this, optionally run it without network, for example
  with `unshare -n`.

## 2. Evaluate scenes without Veo

```sh
for S in 705 722; do
  time .venv/bin/python tools/veo_scene.py - $W/camera.json - $W/scene_$S.mp4 $S $W/scene_$S.det.json \
       web/data/veo-2026-11-01 web/data/veo-scene-$S-own
  .venv/bin/python tools/veo_looks.py $W/scene_$S.mp4 $W/scene_$S.det.json $W/camera.json $W/background.png \
       web/data/veo-scene-$S-own
done
```

**Expected**:
- **Compute time**: At most 5 minutes more per scene than before the feature. The comparison value is the
  `real` time of `git stash`/main; the console reports the time for reading separately (SC-005).
- **Cache**: `$W/scene_$S.det.json.numbers.npz` is created.
- **No images in the viewer data** (SC-006, FR-009):
  - `grep -c '"number"' web/data/veo-scene-$S-own/meta.json` shows players with a number.
  - In `web/data/veo-scene-$S-own/` there are no new image files besides the known ones (`looks.png`,
    backdrop, ground).

## 3. Measure against Veo (reference, changes nothing)

> **Superseded by feature 003.** `tools/jersey_eval.py` now measures against the own reference and is called as
> `jersey_eval.py DETECTIONS.json CAMERA.json [--veo VEO_DIR VEO_ALIGN.json START_S] [--report REPORT.json] [--read-seconds S]`;
> its report is described in [specs/003-own-reference/contracts/eval-report.md](../003-own-reference/contracts/eval-report.md).
> Steps 3 and 4 describe the tool as this feature built it; the command no longer runs as written.

```sh
for S in 705 722; do
  .venv/bin/python tools/jersey_eval.py web/data/veo-scene-$S-own $W/scene_$S.det.json $W/camera.json $V $W/veo_align.json $S \
       --report $W/scene_$S.numbers-report.json
done
```

**Expected** per scene (see [contracts/eval-report.md](contracts/eval-report.md)):

| Target | Value |
|------|------|
| SC-001 correct | `correct / visible` ≥ 0.80 per scene, both teams together |
| SC-002 wrong | `wrong / players` ≤ 0.05 |
| SC-003 | `identitiesPerPlayer` ≤ 1.3 |
| SC-004 | `duplicateFrames` = 0 |

Check deviations from `mismatches` against the video. If Veo is wrong, this is noted in the report, not
calculated away.

## 4. The reference influences nothing (FR-008)

```sh
sha256sum web/data/veo-scene-705-own/meta.json   # same before and after step 3
```

## 5. Viewer

```sh
nix develop --command pnpm -C web dev   # serves web/data and web/models too
# http://127.0.0.1:8765/?match=veo-scene-705-own
```

**Expected** (see [contracts/viewer-entities.md](contracts/viewer-entities.md)):
- **Player with a number**: A player with a number, for example `Own 15` (own team, number 15),
  shows the 15 on the back, in the sign and in the selection.
- **Player without a number**: He appears as `Own ? (T4)` in the selection, with `?` in the sign and without a
  number on the shirt.
- **Following**: Follow a player with a number across the whole scene. The figure stays the same, even after
  occlusion.

## 6. Squad (optional)

```sh
echo '{"own": [1, 4, 5, 7, 11, 15, 66]}' > $W/squad.json
.venv/bin/python tools/veo_scene.py - $W/camera.json - $W/scene_705.mp4 705 $W/scene_705.det.json \
     web/data/veo-2026-11-01 web/data/veo-scene-705-own --squad $W/squad.json
```

**Expected**:
- No own number outside the list.
- A faulty file, for example `{"own": [100]}` or with a name, aborts before the evaluation with a message.
