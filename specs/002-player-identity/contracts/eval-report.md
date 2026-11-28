# Contract: Measurement Report (extension of feature 001)

> **Superseded by feature 003.** `tools/jersey_eval.py` now measures against the own reference and is called as
> `jersey_eval.py DETECTIONS.json CAMERA.json [--veo VEO_DIR VEO_ALIGN.json START_S] [--report REPORT.json] [--read-seconds S]`;
> its report is described in [specs/003-own-reference/contracts/eval-report.md](../../003-own-reference/contracts/eval-report.md).
> What follows describes the report as this feature built it; `depthOffsetM` no longer exists.

New fields alongside those from `specs/001-shirt-numbers/contracts/eval-report.md`:

```json
{
  "wrongTimeShare": 0.024,
  "switches": 2,
  "depthOffsetM": 0.88
}
```

- `wrongTimeShare`: share of the assigned player frames whose reference is not the player's main person,
  over all players of the scene (SC-002).
- `switches`: switches of the reference person within a player that last at least 1 s.
- `depthOffsetM`: fixed offset of the scene relative to the reference in the viewing direction of the
  camera (median, positive: further away). It is removed before the comparison, because what is measured
  is whether a player follows the same person, not how accurate their position is. Without this
  correction, neighbours in a scrum would count as a swap (705: 10.3 % instead of 6.9 % wrong time).
  Whether the scene or the reference is closer to the true position remains open; that is a separate
  question of position accuracy.
