# Quickstart: Checking Identity per Player

**Feature**: [spec.md](spec.md) | **Interfaces**: [contracts/](contracts/)

Prerequisites as in `specs/001-shirt-numbers/quickstart.md`: scene video, detections, joint points,
camera, number reader. In addition DINOv2-small locally under `models/hf`; the model is downloaded once,
no images are transmitted in the process.

```sh
V=data/raw/veo/2026-11-01   # only for the measurement
W=data/work/veo-2026-11-01
```

## 0. Unit tests

```sh
.venv/bin/python -m unittest discover -s tests
```

## 1. Inspect switches and links of a scene

```sh
.venv/bin/python tools/identity_link.py $W/scene_705.mp4 $W/scene_705.det.json $W/camera.json
```

**Expected**: The output lists contacts with evidence (motion, number, appearance), splits and links
with cost and distance to the runner-up. For unclear cases it says "left separate".

## 2. Evaluate and measure scenes

> **Superseded by feature 003.** `tools/jersey_eval.py` now measures against the own reference and is called as
> `jersey_eval.py DETECTIONS.json CAMERA.json [--veo VEO_DIR VEO_ALIGN.json START_S] [--report REPORT.json] [--read-seconds S]`;
> its report is described in [specs/003-own-reference/contracts/eval-report.md](../003-own-reference/contracts/eval-report.md).
> The `jersey_eval.py` line below no longer runs as written, and the values in the table come from the tool as this feature built it.

```sh
for S in 705 722; do
  time .venv/bin/python tools/veo_scene.py - $W/camera.json - $W/scene_$S.mp4 $S $W/scene_$S.det.json \
       web/data/veo-2026-11-01 web/data/veo-scene-$S-own
  .venv/bin/python tools/veo_looks.py $W/scene_$S.mp4 $W/scene_$S.det.json $W/camera.json $W/background.png \
       web/data/veo-scene-$S-own
  .venv/bin/python tools/jersey_eval.py web/data/veo-scene-$S-own $W/scene_$S.det.json $W/camera.json $V \
       $W/veo_align.json $S --report $W/scene_$S.identity-report.json
done
```

**Expected** per scene:

| Target | Value | before the feature (705 / 722) | after |
|------|------|-------|-------|
| SC-001 identities per player | ≤ 1.5 | 2.22 / 2.11 | 2.22 / 2.22 |
| SC-002 wrongly assigned time | ≤ 3 % | 6.9 % / 5.7 % | 5.8 % / 2.9 % |
| SC-003 players with correct number | ≥ 7, wrong ≤ 5 % | 7, 0 wrong | 7, 0 wrong |
| SC-005 extra time | ≤ 5 min | | about 30 s, on the first run plus 55 s |

The measurement removes a fixed depth offset of the scene relative to Veo (`depthOffsetM`, about 0.9 m).

In addition, `meta.json` must have the same checksum before and after the measurement.

## 3. Viewer spot checks (SC-004)

Per scene, choose 10 former break points from the output of step 1 and follow the player:

```sh
nix develop --command pnpm -C web dev   # serves web/data and web/models too
# http://127.0.0.1:8765/?match=veo-scene-705-own&player=own-15&mode=follow&t=…
```

**Expected**: In at least 8 of 10 cases the camera stays with the correct player. Cross-checking is done
against the video, not against Veo alone.

## 4. No new image data (SC-006)

```sh
git status --short web/   # no new files
ls web/data/veo-scene-705-own/   # as before: meta.json, tracks.bin, poses/, looks.png, backdrop
```
