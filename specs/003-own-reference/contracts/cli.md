# Contract: Command Line

All tools read and write only locally. Reports and references only under `data/work/`
(`jersey_reader.check_private_dir`).

## Generate disputed spots

```text
.venv/bin/python tools/review_spots.py DETEKTIONEN.json KAMERA.json [--veo VEO_ORDNER VEO_ALIGN.json START_S] [--kontrolle 5]
```

- Reads `{DETEKTIONEN}.identity.json` (from the last scene run) and writes or extends
  `{DETEKTIONEN}.reference.json`.
- Existing answers stay; their spots are re-found via the anchors, orphaned ones are reported.
- Output: number of spots per reason, of which open.
- `--veo`: additionally spots "Veo sees differently". Without this option nothing is read from Veo.

## Review tool

```text
.venv/bin/python tools/review_server.py SZENENVIDEO DETEKTIONEN.json [--port 8766]
```

- Starts the server at `127.0.0.1` and prints the address (`http://127.0.0.1:8766/`).
- Interface see [review-api.md](review-api.md). Quit with Ctrl+C; every answer is already saved by then.

## Measure

```text
.venv/bin/python tools/jersey_eval.py DETEKTIONEN.json KAMERA.json [--veo VEO_ORDNER VEO_ALIGN.json START_S] [--bericht B.json] [--lesezeit S]
```

- **Changed compared with feature 002**:
  - The truth is the own reference `{DETEKTIONEN}.reference.json` together with `{DETEKTIONEN}.identity.json`.
  - Veo is optional and appears as a second column.
  - The scene folder is no longer needed; measurement is per detection.
- Report see [eval-report.md](eval-report.md).

## Check position at pitch lines

```text
.venv/bin/python tools/line_check.py SZENENVIDEO DETEKTIONEN.json KAMERA.json SZENE_ORDNER [--veo VEO_ORDNER VEO_ALIGN.json START_S] [--bericht B.json]
```

Outputs per source (finished scene, box bottom edge, foot point, Veo) the median and spread of the error in depth and
across, plus the number of line spots per scene. Report see [eval-report.md](eval-report.md), section `lines`.

## Own match folder

```text
.venv/bin/python tools/own_match.py SPIEL.json KAMERA.json SPIELORDNER
```

Creates `SPIELORDNER/meta.json` without movement data (see [match-description.md](match-description.md)). Afterwards
`veo_ground.py` and `veo_backdrop.py` as before with this folder.

## Evaluate a scene (existing, changed for operation without Veo)

```text
.venv/bin/python tools/veo_scene.py - KAMERA.json - VIDEO START_S DETEKTIONEN.json SPIELORDNER AUSGABE_SPIEL [--kader KADER.json]
```

- In operation without Veo, `SPIELORDNER` may be an own match folder; from it only match periods, clock, pitch and
  teams are read.
- Additionally writes `{DETEKTIONEN}.identity.json` (see [../data-model.md](../data-model.md)).

## Proof "without Veo"

```text
.venv/bin/python tools/no_veo_check.py [--verbiete ORDNER …] [--erlaube DATEI …] WERKZEUG.py [ARGUMENTE …]
```

Runs a tool with an audit hook. It aborts with an error as soon as a file under `data/raw/veo/` or in the Veo base
match (`--verbiete web/data/veo-2026-11-01`, repeatable) is opened. Individual files of the recording itself
(panorama video, lens data of the camera) can be released with `--erlaube PFAD`. Output folders of the scenes are not
affected, even if their name begins with `veo-`.

## Calibrate the camera (existing, start changed)

```text
.venv/bin/python tools/veo_camera.py VIDEO HANDPUNKTE.json LINSEN.json KAMERA.json
```

- Starts without Veo's camera position from a grid of possible positions.
- `LINSEN.json` now only supplies the lens data of the camera.
- `-` instead of hand points (start from Veo's corners) is dropped, with a clear message.
