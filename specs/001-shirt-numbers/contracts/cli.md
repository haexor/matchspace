# Contract: Command Line

All invocations from the root directory of the repo, Python from `.venv`. Paths in the examples are relative.

## Train the recogniser (once, not part of the scene time)

```text
.venv/bin/python tools/jersey_reader.py train [--out models/jersey-digits.pt] [--negatives DETEKTIONEN.json ...] [--seed 0]
```

- Generates synthetic crops (tools/jersey_synth.py) and trains the network.
- `--negatives`: optional scenes from which crops of players who face the camera serve as "no number". They
  are held only in memory.
- At the end, prints the hit rate on a held-out synthetic set. It deliberately contains many barely legible
  examples; the figure serves for comparison between training runs, not as a target.
- Exit 0 on success; exit ≠ 0 with a message if no suitable font is found (`fc-match`).

## Read the numbers of a scene (single check)

```text
.venv/bin/python tools/jersey_reader.py read SZENENVIDEO DETEKTIONEN.json KAMERA.json [--crops ORDNER]
```

- Readings of all own tracks to `{DETEKTIONEN}.numbers.npz` (see [numbers-cache.md](numbers-cache.md)).
- `--crops`: writes crops for checking; the folder MUST lie under `data/work/`, otherwise the call aborts
  (FR-009).
- Prints the best number and confidence per track.

## Evaluate a scene without Veo (existing, extended)

```text
.venv/bin/python tools/veo_scene.py - KAMERA.json - VIDEO START_S DETEKTIONEN.json BASIS_SPIEL AUSGABE_SPIEL [--kader KADER.json]
```

- Reads the numbers itself if the cache is missing or older than video, detections or model.
- `--kader`: optional, see [squad-list.md](squad-list.md).
- Without `models/jersey-digits.pt`: runs as before, all players without a number, notice on the console.
- Writes entities per [viewer-entities.md](viewer-entities.md).

## Measure against a reference (for checking only)

> **Superseded by feature 003.** `tools/jersey_eval.py` now measures against the own reference and is called as
> `jersey_eval.py DETEKTIONEN.json KAMERA.json [--veo VEO_ORDNER VEO_ALIGN.json START_S] [--bericht B.json] [--lesezeit S]`;
> its report is described in [specs/003-own-reference/contracts/eval-report.md](../../003-own-reference/contracts/eval-report.md).
> What follows describes the tool as this feature built it; the command no longer runs as written.

```text
.venv/bin/python tools/jersey_eval.py AUSGABE_SPIEL DETEKTIONEN.json KAMERA.json VEO_ORDNER VEO_ALIGN.json START_S [--bericht BERICHT.json] [--lesezeit S]
```

- Reads the finished scene and Veo data; never writes to `AUSGABE_SPIEL`.
- Output on the console and optionally as JSON (see [eval-report.md](eval-report.md)); the report MUST lie
  under `data/work/`.
