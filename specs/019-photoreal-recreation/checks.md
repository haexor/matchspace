# Checks: feature 019 (numbers only; images and reports stay in the git-ignored scene data or `data/work/`)

## Test scene and inputs

`W=data/work/veo-2026-11-01`

| Scene | Camera | Clip | Detections |
|---|---|---|---|
| `veo-szene-nah-ki` | `$W/camera.json` | `data/raw/veo/2026-11-01/scenes/nah_1466.mp4` (scene frame f ↔ clip frame round(f · 29.97 / 25)) | `$W/nah/nah.det.json` |

Comparison region (`scene_reference.region`, margin 90): left lens, 1283 × 721 px at (764, 111). Render camera (`fidelity_camera`):
1804 × 1072 px.

## Foundational checks

- Render camera on the demo scene (frame 62, `data/work/fidelity-dev/smoke_62.jpg`): pitch lines, the figures' `ids` outlines and the
  ball lie on the video by eye; the quantitative line check comes with the report (T023).
- `ids` pass (T011): 11 figures and the ball decode to their entities; regions other, skin, hair, shirt, shorts, socks and boots all
  present. Hair cards keep their cut-out (alpha test); blended hair edges and eyebrows are left out of the pass by design.
- Timing on llvmpipe at 1804 × 1072 with post-processing: page ready 3.4 s, `setFrame` 7.4 s, canvas screenshot 13.1 s, `ids` 7.5 s.

## Baseline

(T029)

## Runs per phase

(T030 onwards)

## Owner decisions (plan "Owner decisions needed")

| # | Question | Answer |
|---|---|---|
| 1 | SC-003 targets after the baseline | open |
| 2 | Kit colour gap: marked per-team correction, regeneration with measured colours, or accept | open |
| 3 | Video-only face: generic template face (marked default) or featureless | open |
| 4 | Girth in three preset classes | open |
| 5 | Paid regeneration of failing kit sheets and a long-sleeved sheet | open |
| 6 | Moments: 10 evenly spread or the owner's own 10 | open |
