# Data model: Natural motion and body feints

## Raw directions (`web/data/<scene>/motion/raw.npz`, local)

Written by the pose step for the measurement; per scene:

| Key | Shape | Meaning |
|---|---|---|
| `ids` | (P,) str | entity ids in the order of the scene's pose slots |
| `directions` | (F, P, B, 3) float32 | bone directions of the body-model reading in world axes before any smoothing or limit (NaN: no reading) |
| `bones` | (B,) str | bone names (as `pose_limits.directions_of`) |
| `height_px` | (F, P) float32 | player height in the image (quality) |
| `occluded` | (F, P) float32 | share of the box covered by another player |
| `pelvis_offset` | (F, P, 3) float32 | pelvis relative to the mid-point of the feet (for the sideways shift) |

## Liveliness report (`web/data/<scene>/motion/report.json`, local; printed as a table)

```json
{
  "scene": "veo-szene-nah-ki", "version": "…", "band": [0.5, 6.0],
  "players": {
    "own-6": {
      "measured": true,
      "parts": { "trunkLean": { "kept": 0.31, "correlation": 0.82, "jitter": 0.9, "unit": "deg" },
                 "trunkTwist": {…}, "pelvisTilt": {…}, "shoulderTilt": {…}, "sideShift": { "kept": …, "jitter": …, "unit": "cm" } }
    },
    "opponent-1011": { "measured": false, "reason": "no body readings" }
  },
  "scene_mean": { "kept": 0.34, "jitter": { "trunkLean": 0.8, … } },
  "candidates": [ { "player": "own-6", "videoTime": 1483.24, "frame": 81, "part": "shoulderTilt", "size": 14.2, "unit": "deg/0.2 s" } ]
}
```

- `kept`: least-squares gain of the shown series onto the raw one in the band; `correlation`: band-limited correlation; `jitter`: RMS of
  the shown series above the band.
- A player counts as measured when at least 40 % of its frames have a reading.

## Pose format v2 (`meta.poses`, `poses/NNN.bin`)

- `meta.poses.version`: 2 (absent = 1). The skeleton gains joints after the 20 of version 1, so version-1 readers that index by name keep
  working: `chest` (middle of the shoulder joints as read, before rebuilding), `lClavicle`, `rClavicle` (acromions). Layout unchanged
  (frame, player, joint, [x, y, z], int16 mm relative to the track).
- Readers without the new joints (version 1 scenes) derive the chest frame as today.

## Previous motion (`web/data/<scene>/motion.previous/`)

- `poses/`, `tracks.bin` of the scene before the update, `note.json` `{ "date", "version", "reason" }`.
- `meta.motion = { "version": "<code version>", "previous": "motion.previous/" }`; `previous` absent when there is none.
- Kept until the owner accepts; `motion_update.py --drop-previous` removes it.

## Quality per reading (internal, smoother input)

`quality = clip((height_px / 120)², 0.05, 1) × (1 − occluded) × agreement`, where `agreement` falls from 1 to 0.2 as the reading departs
from the median of its ±2 neighbours beyond the body-part threshold; measurement noise σ² = σ₀² / quality.
