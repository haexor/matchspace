# Contract: Command Line

## Evaluate a scene without Veo (existing, behaviour extended)

```text
.venv/bin/python tools/veo_scene.py - KAMERA.json - VIDEO START_S DETEKTIONEN.json BASIS_SPIEL AUSGABE_SPIEL [--kader KADER.json]
```

- **Flow**: Splits identity switches and links pieces of the same person before numbers are assigned. The
  console reports contacts, splits and links.
- **Cache**: If `{DETEKTIONEN}.appearance.npz` is missing or outdated, the features are computed once.
  The model lives locally under `models/hf`; if it is missing, splitting and linking run only with path
  and number, with a notice.
- **Output**: unchanged according to `specs/001-shirt-numbers/contracts/viewer-entities.md`.

## Checking individually

```text
.venv/bin/python tools/identity_link.py SZENENVIDEO DETEKTIONEN.json KAMERA.json
```

Outputs contacts with evidence, splits and links with cost and distance to the runner-up. Writes only the
cache.

## Measuring (existing, report extended)

> **Superseded by feature 003.** `tools/jersey_eval.py` now measures against the own reference and is called as
> `jersey_eval.py DETEKTIONEN.json KAMERA.json [--veo VEO_ORDNER VEO_ALIGN.json START_S] [--bericht B.json] [--lesezeit S]`;
> its report is described in [specs/003-own-reference/contracts/eval-report.md](../../003-own-reference/contracts/eval-report.md).
> What follows describes the tool as this feature built it; the command no longer runs as written.

```text
.venv/bin/python tools/jersey_eval.py SZENE_ORDNER DETEKTIONEN.json KAMERA.json VEO_ORDNER VEO_ALIGN.json START_S [--bericht B.json] [--lesezeit S]
```

Additionally in the report (see [eval-report.md](eval-report.md)): `wrongTimeShare` and `switches`.
