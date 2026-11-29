# Contract: Command Line

All tools read and write only locally. Reports and references only under `data/work/`
(`jersey_reader.check_private_dir`).

## Generate disputed spots

```text
.venv/bin/python tools/review_spots.py DETECTIONS.json CAMERA.json [--veo VEO_DIR VEO_ALIGN.json START_S] [--control 5]
```

- Reads `{DETECTIONS}.identity.json` (from the last scene run) and writes or extends
  `{DETECTIONS}.reference.json`.
- Existing answers stay; their spots are re-found via the anchors, orphaned ones are reported.
- Output: number of spots per reason, of which open.
- `--veo`: additionally spots "Veo sees differently". Without this option nothing is read from Veo.

## Review tool

```text
.venv/bin/python tools/review_server.py SCENEVIDEO DETECTIONS.json [--port 8766]
```

- Starts the server at `127.0.0.1` and prints the address of the `/review` page (`http://127.0.0.1:8766/review` by default; it serves the build in `web/.output/public`, made with `nix develop --command pnpm -C web generate`).
- Interface see [review-api.md](review-api.md). Quit with Ctrl+C; every answer is already saved by then.

## Measure

```text
.venv/bin/python tools/jersey_eval.py DETECTIONS.json CAMERA.json [--veo VEO_DIR VEO_ALIGN.json START_S] [--report REPORT.json] [--read-seconds S]
```

- **Changed compared with feature 002**:
  - The truth is the own reference `{DETECTIONS}.reference.json` together with `{DETECTIONS}.identity.json`.
  - Veo is optional and appears as a second column.
  - The scene folder is no longer needed; measurement is per detection.
- Report see [eval-report.md](eval-report.md).

## Check position at pitch lines

```text
.venv/bin/python tools/line_check.py SCENEVIDEO DETECTIONS.json CAMERA.json SCENE_DIR [--veo VEO_DIR VEO_ALIGN.json START_S] [--report REPORT.json]
```

Outputs per source (finished scene, box bottom edge, foot point, Veo) the median and spread of the error in depth and
across, plus the number of line spots per scene. Report see [eval-report.md](eval-report.md), section `lines`.

## Own match folder

```text
.venv/bin/python tools/own_match.py MATCH.json CAMERA.json MATCH_DIR
```

Creates `MATCH_DIR/meta.json` without movement data (see [match-description.md](match-description.md)). Afterwards
`veo_ground.py` and `veo_backdrop.py` as before with this folder.

## Evaluate a scene (existing, changed for operation without Veo)

```text
.venv/bin/python tools/veo_scene.py - CAMERA.json - VIDEO START_S DETECTIONS.json MATCH_DIR OUTPUT_MATCH [--squad SQUAD.json]
```

- In operation without Veo, `MATCH_DIR` may be an own match folder; from it only match periods, clock, pitch and
  teams are read.
- Additionally writes `{DETECTIONS}.identity.json` (see [../data-model.md](../data-model.md)).

## Proof "without Veo"

```text
.venv/bin/python tools/no_veo_check.py [--forbid FOLDER …] [--allow FILE …] TOOL.py [ARGUMENTS …]
```

Runs a tool with an audit hook. It aborts with an error as soon as a file under `data/raw/veo/` or in the Veo base
match (`--forbid web/data/veo-2026-11-01`, repeatable) is opened. Individual files of the recording itself
(panorama video, lens data of the camera) can be released with `--allow PATH`. Output folders of the scenes are not
affected, even if their name begins with `veo-`.

## Calibrate the camera (existing, start changed)

```text
.venv/bin/python tools/veo_camera.py VIDEO LANDMARKS.json CAMERA_ALIGNMENT.json CAMERA.json
```

- Starts without Veo's camera position from a grid of possible positions.
- `CAMERA_ALIGNMENT.json` now only supplies the lens data of the camera.
- `-` instead of hand points (start from Veo's corners) is dropped, with a clear message.
