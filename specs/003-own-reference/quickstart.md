# Quickstart: Checking the Own Reference

**Feature**: [spec.md](spec.md) | **Interfaces**: [contracts/](contracts/)

Prerequisites as in feature 002 (scene video, detections, joint points, camera, number reader, DINOv2). From `$V`
only the panorama video (the recording itself) and the lens data of the camera are read, except with `--veo`.

```sh
W=data/work/veo-2026-11-01
V=data/raw/veo/2026-11-01        # only for the second opinion and the comparison
```

## 0. Unit tests

```sh
.venv/bin/python -m unittest discover -s tests
```

## 1. Own match folder and camera without Veo

```sh
.venv/bin/python tools/veo_camera.py $V/panorama_600_900.mp4 $W/landmarks.json $V/camera_alignment.json $W/camera-own.json
.venv/bin/python tools/own_match.py $W/match.json $W/camera-own.json web/data/match-2026-11-01
.venv/bin/python tools/veo_ground.py $W/camera.json $V/panorama_600_900.mp4 web/data/match-2026-11-01
.venv/bin/python tools/veo_backdrop.py $W/camera.json $W/background.png web/data/match-2026-11-01
```

**Expected**: The camera lies at most 0.1 m and 0.1° from `camera.json`, with the same line error. The match folder
contains `meta.json`, `ground.jpg` and the backdrop images, but no movement data.

## 2. Evaluate scenes without Veo, with proof

```sh
for S in 705 722; do
  .venv/bin/python tools/no_veo_check.py --forbid web/data/veo-2026-11-01 tools/veo_scene.py - $W/camera.json - $W/scene_$S.mp4 $S \
       $W/scene_$S.det.json web/data/match-2026-11-01 web/data/veo-scene-$S-own
done
```

**Expected**:
- No abort by the audit hook, so nothing was read from Veo.
- `tracks.bin` has the same checksum as in the run with the Veo base match.
- The clock in `meta.json` matches.
- `$W/scene_$S.det.json.identity.json` is written.

## 3. Generate and decide disputed spots

```sh
.venv/bin/python tools/review_spots.py $W/scene_705.det.json $W/camera.json --veo $V $W/veo_align.json 705
.venv/bin/python tools/review_server.py $W/scene_705.mp4 $W/scene_705.det.json
# Browser: open the /review URL that the server prints (needs the build: nix develop --command pnpm -C web generate)
```

**Expected**:
- 30–50 spots; each plays as a clip with letters on those involved.
- `Enter` confirms.
- After a restart of the server, all answers are there.
- Stop the time (SC-001: at most 10 minutes).
- Then decide 5 spots a second time (repetition, SC-004).

## 4. Measure

```sh
.venv/bin/python tools/jersey_eval.py $W/scene_705.det.json $W/camera.json --report $W/scene_705.reference-report.json
.venv/bin/python tools/jersey_eval.py $W/scene_705.det.json $W/camera.json --veo $V $W/veo_align.json 705 \
     --report $W/scene_705.reference-report-veo.json
```

**Expected**:
- Both reports have the same values under `own`; only the second has `veo` with a contradiction list.
- `reference.open` is 0, `unclear` at most 15%.

## 5. Position at pitch lines

```sh
.venv/bin/python tools/line_check.py $W/scene_705.mp4 $W/scene_705.det.json $W/camera.json web/data/veo-scene-705-own \
     --veo $V $W/veo_align.json 705 --report $W/scene_705.lines.json
```

**Expected**:
- At least 20 line spots, median and spread of the depth error per source.
- The statement whether the finished scene or Veo carries the offset of 0.9 m.

## 6. Privacy

```sh
git status --short                  # no new files under data/ or web/data/ checked in
.venv/bin/python -c "import json; r=json.load(open('$W/scene_705.det.json.reference.json')); print(sorted(r))"
```

**Expected**: The reference contains only `scene`, `identityStamp`, `spots`, `answers` and `seed`, no image data.
