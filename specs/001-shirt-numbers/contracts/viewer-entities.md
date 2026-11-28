# Contract: Player Entities in `meta.json` (Viewer)

Applies to scenes without Veo (`veo_scene.py` with `-`). Scenes with Veo stay unchanged.

```json
{ "id": "own-15",   "kind": "player", "team": "own",      "number": 15 }
{ "id": "own-1004", "kind": "player", "team": "own",      "label": "S4" }
{ "id": "own-1001", "kind": "player", "team": "own",      "label": "TW" }
{ "id": "referee-1001", "kind": "player", "team": "referee", "label": "S1" }
```

- **Number known**: `number` (1–99), no `label`. ID `{team}-{number}`.
- **Number unknown**: no `number`, `label` is the track name (`S…`, goalkeeper `TW`). ID `{team}-{1000+k}`.
  The ranges do not overlap.
- **No image data**: There are no fields with image data or crops (FR-009, SC-006).

## Display in the viewer (FR-007)

| Place | Number known | Number unknown |
|--------|----------------|------------------|
| Shirt (back) | number | no number |
| Sign above the head | number | `?` |
| Player selection | `Wir 15` | `Wir ? (S4)` |

(`Wir` is German UI text meaning "we", i.e. the own team.)

The field `poses`, the sidecars and `looks` use the same IDs. `looks.png` is regenerated after the evaluation
(tools/veo_looks.py), so that the IDs match.
