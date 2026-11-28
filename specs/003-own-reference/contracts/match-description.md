# Contract: Match Description and Own Match Folder

## `spiel.json` (input, local under `data/work/<aufnahme>/`)

```json
{
  "name": "U15, 2026-11-01",
  "teams": {
    "own": {"name": "Wir", "color": "#d7263d"},
    "opponent": {"name": "Gegner", "color": "#1f9d55"},
    "referee": {"name": "Schiedsrichter", "color": "#f2c200"}
  },
  "periods": [
    {"id": 1, "videoStartS": 126, "clockStartS": 0},
    {"id": 2, "videoStartS": 3434, "clockStartS": 2400}
  ]
}
```

- **Rules**:
  - no personal names;
  - colours `#rrggbb`;
  - `periods` ascending, `videoStartS` is the video second of the kick-off;
  - `clockStartS` is the match time at kick-off (2nd half: length of the 1st half).
- **Errors**: Invalid entries are rejected with an understandable message.

## Own match folder (`web/data/<spiel>/meta.json`, output of `own_match.py`)

- Same format `matchspace-track` version 1 as before, with three differences:
  - **Movement data**: none (`frames: 0`, no `entities` except the ball). `tracks` only describes the format of the
    scenes; there is no `tracks.bin` in the match folder.
  - **Pitch**: dimensions from `camera.json`.
  - **Source**: `source.name` from `spiel.json`.
- `periods` additionally receives `videoStartS`, as in the Veo base match.
- `veo_ground.py` and `veo_backdrop.py` add `pitch.texture` and `pitch.backdrop` as before.
- The viewer does not load this folder as a match. It is only the basis for scenes.
