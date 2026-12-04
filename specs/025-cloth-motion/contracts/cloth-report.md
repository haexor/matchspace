# Contract: the cloth report

## Command

```text
tools/viewer_shot.py SCENE OUT.png --cloth-report RESULT.json [--step 5] [--seeks] [--web DIR] [--build DIR]
```

- It runs `window.__clothReport` twice in the match viewer, with `cloth=0` and `cloth=1`.
- It writes both into `RESULT.json` and prints a side-by-side table: per player and region, then the scene totals.
- The cloth report samples every frame. `--step` applies only to the garment check and defaults to 5.
- `--seeks` adds the scripted sequence of US4: seeks forward and back, pause, frame steps, scene change, switching off and on. Every shown
  frame is then checked against the limits.
- Run it in the devShell, like `--penetration`. The exit code is 0 when the report is complete, the limits hold (SC-004), and no shorts
  come through the shirt (SC-001); it is 1 on a limit failure and 3 when a pose chunk or checked frame is missing.

## RESULT.json

```json
{
  "runs": {
    "off": { "...": "same shape as on" },
    "on": {
      "frames": 250,
      "failedChunks": [],
      "players": [
        {
          "id": "own-1008", "preset": "youth-14-male-broad", "simulated": 0.92, "frames": 250, "incomplete": false,
          "regions": {
            "hem":        { "swing": { "p50": 0.018, "p95": 0.034 }, "settle": { "p50": 0.41 }, "distance": { "p95": 0.021, "max": 0.040 }, "stretch": { "p95": 0.01, "max": 0.03 } },
            "sleeves":    { "...": "..." },
            "shortsLegs": { "...": "..." },
            "held":       { "...": "..." }
          }
        }
      ],
      "checks": {
        "own-1008": {
          "frames": 50, "incomplete": false,
          "shortsInShirt": { "frames": 0, "deepest": 0 },
          "bodyThrough": { "frames": 1, "deepest": 0.004, "garments": { "Garment_boots": 1 } }
        }
      },
      "limits": { "beyondMaxDistance": 0, "stretchOverLimit": 0, "missingGarments": 0 },
      "cost": { "stepMs": { "p50": 3.1, "p95": 4.2 }, "perPlayerMs": 0.26 }
    }
  }
}
```

Units:
- distances in metres;
- times in seconds, except the cost (milliseconds);
- `stretch` as the difference of edge length over rest length from the bound kit's, in the same frame.

`simulated` is the share of the player's frames simulated rather than bound (level of detail). `players[].frames` is the number of frames
measured by the cloth report; `incomplete` flags missing pose data or no measured frame. The body and layer numbers in `runs.on.checks`,
keyed by player id, come from the garment check at its own step (`--step`, default 5). The frame time is measured separately with
`--frame-time` (US3).
