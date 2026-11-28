# Contract: Measurement Report (replaces the Veo truth from features 001 and 002)

```json
{
  "scene": "scene_705",
  "reference": {
    "spots": 42, "decided": 40, "auto": 25, "byHand": 15, "unclear": 3, "open": 2, "orphaned": 0,
    "control": {"spots": 5, "errorsFound": 0, "missedRateEstimate": 0.0}
  },
  "own": {
    "teams": {"own": {"persons": 12, "correct": 3, "wrong": 0, "unknown": 9},
              "opponent": {"persons": 13, "correct": 2, "wrong": 0, "unknown": 11}},
    "identitiesPerPerson": 2.1,
    "wrongTimeShare": 0.05,
    "switches": 6,
    "playersWithNumber": 7,
    "wrongPlayers": []
  },
  "veo": {
    "identitiesPerPerson": 2.2, "wrongTimeShare": 0.07, "switches": 9,
    "disagreements": [{"frame": 412, "player": "own-1002", "reference": "Own C", "veo": ["opponent", 5]}]
  },
  "duplicateFrames": 0,
  "readSeconds": null,
  "lines": {
    "spots": 64,
    "sources": {"scene": {"depthMedian": 0.85, "depthIqr": 0.4, "acrossMedian": 0.05},
                "box": {"depthMedian": 0.02, "depthIqr": 0.3, "acrossMedian": 0.03},
                "feet": {"depthMedian": 0.01, "depthIqr": 0.25, "acrossMedian": 0.02},
                "veo": {"depthMedian": -0.05, "depthIqr": 0.5, "acrossMedian": 0.1}}
  }
}
```

All values above are examples. Counting works like this:

- **`own`**: against the own reference, per detection.
  - `persons`: persons of the reference per team who are visible for at least 1 s.
  - `correct`, `wrong`, `unknown`: number comparison, only for persons with a number entered by the user;
    `unknown` means the player carries no number.
  - `identitiesPerPerson`, `wrongTimeShare`, `switches`: as in feature 002, but against persons of the reference.
- **`veo`**: the same metrics against Veo (matching via the raw ground points, without an offset), plus the spots
  where Veo and the reference see different people. Absent if measured without `--veo`.
- **`reference.auto` and `byHand`**: Of the decided spots, the evaluation answered `auto` by itself (appearance
  unambiguous, `tools/auto_answer.py`), `byHand` the user. Open spots are excluded from the measurement, `open`
  states how many there are.
- **`reference.control.missedRateEstimate`**: share of the check spots with an error, as an estimate for errors
  outside the disputed spots.
- **`lines`**: only from `line_check.py`.
  - Errors in metres: depth positive means farther from the camera than the line.
  - `depthIqr`: distance between the 25th and 75th percentile.
- **Dropped compared with feature 002**: `depthOffsetM`. There is no longer a blanket subtracted offset.
