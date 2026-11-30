# Viewer contracts: Natural motion

## Pose format v2

- `meta.poses.version` 2; joints 0-19 as in version 1, then `chest` (20), `lClavicle` (21), `rClavicle` (22). Missing value as version 1.
- `track.ts` exposes the extra joints when present; `avatar.js` and the template's pose driver build:
  - hips frame from the hip line with its own up (pelvis tilt kept),
  - chest frame from the shoulder line with its own up (mid-shoulders → neck),
  - Spine, Spine1, Spine2 between the two frames (slerp 1/3, 2/3, 1),
  - clavicles lifted towards `lClavicle`/`rClavicle`.
- Version-1 scenes render as today.

## Previous motion

- `meta.motion.previous` names a folder with `poses/` and `tracks.bin` of the same scene; `loadTrack(..., { previous: true })` loads it
  as a second track sharing entities and frames.

## `/compare`

Query (parsed by `parseCompareQuery` in `~/lib/query`):

| Parameter | Meaning | Default |
|---|---|---|
| `match` | scene folder | `game1` |
| `player` | entity id | first player with a reading |
| `from`, `to` | range in scene seconds | whole scene |
| `speed` | playback speed (0.25, 0.5, 1) | 0.25 |
| `ghost` | `0` hides the previous motion | `1` |
| `figure`, `fx` | as on the other pages | `template`, `1` |

- The stage shows the chosen player with the current motion, the previous motion as the same figure at opacity 0.35 (no depth write,
  drawn after), and the original video of the same time beside it; plays the range in a loop at `speed`.
- No previous motion: an i18n note `compare.noPrevious`, the current motion alone.
- Page hook for clips: `window.__compare = { frames: [first, last], setFrame(f) }` and `<html data-viewer-state>` as on the other pages.
- Texts: namespace `compare` in `web/i18n/locales/{de,en}.json` (title, player, range, speed, ghost, noPrevious, export hint).
