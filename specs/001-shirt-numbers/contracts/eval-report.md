# Contract: Measurement Report

> **Superseded by feature 003.** `tools/jersey_eval.py` now measures against the own reference and is called as
> `jersey_eval.py DETECTIONS.json CAMERA.json [--veo VEO_DIR VEO_ALIGN.json START_S] [--report REPORT.json] [--read-seconds S]`;
> its report is described in [specs/003-own-reference/contracts/eval-report.md](../../003-own-reference/contracts/eval-report.md).
> What follows describes the tool as this feature built it; the command no longer runs as written.

Console and optionally JSON under `data/work/`. Only numbers and IDs, no images, no names.

```json
{
  "scene": "veo-scene-705-own",
  "teams": {
    "own":      { "visible": 9, "correct": 8, "wrong": 0, "unknown": 1 },
    "opponent": { "visible": 10, "correct": 8, "wrong": 1, "unknown": 1 }
  },
  "identitiesPerPlayer": 1.2,
  "duplicateFrames": 0,
  "readSeconds": 74.0,
  "mismatches": [ { "player": "own-15", "reference": 16, "confidence": 0.93 } ]
}
```

- `visible`: reference players with at least one clearly visible back (shoulder to hip ≥ 28 px, back to the camera).
- `correct`: The own player with the most common time wears the reference number.
- `wrong`: wears a different number.
- `unknown`: wears no number.
- `identitiesPerPlayer`: mean over reference players; own players that are matched to him for at least 1 s are
  counted (SC-003).
- `duplicateFrames`: frames in which two players of a team wear the same number (SC-004).
- `mismatches`: for checking against the video.
