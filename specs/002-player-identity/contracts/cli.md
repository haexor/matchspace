# Contract: Command Line

## Evaluate a scene without Veo (existing, behaviour extended)

```text
.venv/bin/python tools/veo_scene.py - CAMERA.json - VIDEO START_S DETECTIONS.json BASE_MATCH OUTPUT_MATCH [--squad SQUAD.json]
```

- **Flow**: Splits identity switches and links pieces of the same person before numbers are assigned. The
  console reports contacts, splits and links.
- **Cache**: If `{DETECTIONS}.appearance.npz` is missing or outdated, the features are computed once.
  The model lives locally under `models/hf`; if it is missing, splitting and linking run only with path
  and number, with a notice.
- **Output**: unchanged according to `specs/001-shirt-numbers/contracts/viewer-entities.md`.

## Checking individually

```text
.venv/bin/python tools/identity_link.py SCENEVIDEO DETECTIONS.json CAMERA.json
```

Outputs contacts with evidence, splits and links with cost and distance to the runner-up. Writes only the
cache.

## Measuring (existing, report extended)

> **Superseded by feature 003.** `tools/jersey_eval.py` now measures against the own reference and is called as
> `jersey_eval.py DETECTIONS.json CAMERA.json [--veo VEO_DIR VEO_ALIGN.json START_S] [--report REPORT.json] [--read-seconds S]`;
> its report is described in [specs/003-own-reference/contracts/eval-report.md](../../003-own-reference/contracts/eval-report.md).
> What follows describes the tool as this feature built it; the command no longer runs as written.

```text
.venv/bin/python tools/jersey_eval.py SCENE_DIR DETECTIONS.json CAMERA.json VEO_DIR VEO_ALIGN.json START_S [--report REPORT.json] [--read-seconds S]
```

Additionally in the report (see [eval-report.md](eval-report.md)): `wrongTimeShare` and `switches`.
