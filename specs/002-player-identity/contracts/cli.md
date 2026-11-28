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

```text
.venv/bin/python tools/jersey_eval.py SZENE_ORDNER DETEKTIONEN.json KAMERA.json VEO_ORDNER VEO_ALIGN.json START_S [--bericht B.json] [--lesezeit S]
```

Additionally in the report (see [eval-report.md](eval-report.md)): `wrongTimeShare` and `switches`.
