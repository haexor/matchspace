# Contract: viewer routes and URL parameters

## New route `/squad`

| Parameter | Values | Default | Meaning |
|---|---|---|---|
| `match` | scene folder under `web/data/` | as `/` | scene |
| `turn` | `0`, `1` | `1` | turntables on |
| `side` | `front`, `back` | `front` | which side faces the camera when `turn=0` |
| `figure` | `template`, `legacy` | `template` | template figure or the previous figure |
| `fx` | `0`, `1` | `1` | ambient occlusion, anti-aliasing, skin and fabric shading |

- Shows every entity with poses or a track (players, goalkeepers, referee) in the T-pose, rows: own team, opponent,
  others; sorted by number, unknown numbers last by id. Label: number, otherwise id.
- Click on a figure: `/player?match=<scene>&player=<id>&tpose=1&figure=<figure>`.
- Ready signal: `<html data-viewer-state>` as on the other pages (for `tools/viewer_shot.py`).
- Errors (scene missing, figure file missing) appear as toasts; the page falls back to the legacy figure when the
  template file cannot be loaded.

## Existing routes

`/`, `/player`, `/play` accept `figure` and `fx` with the same meaning. `/player` gets a link back to `/squad`.

## Removal after acceptance (SC-007)

When the owner accepts the template, `figure=legacy`, `player.glb`, `avatar-body.js` reshaping and the run-time
garment cutting in `garments.js` are removed in a follow-up commit of this feature.
