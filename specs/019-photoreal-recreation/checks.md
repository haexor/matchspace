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

## Baseline (T029, code ed99fed, 2026-12-01)

`tools/fidelity_report.py veo-szene-nah-ki --set-baseline`, quality `high` (today's fx=1; the quality levels of US3 do not exist yet),
moments 12, 38, 62, 88, 112, 138, 162, 188, 212, 238; renderer llvmpipe (LLVM 21.1.8). Run time 452 s (SC-001: < 600 s).
Camera self-check: pitch lines 1.27 px apart (limit 1.5).

| Measure | Mean | Median | n | Noise floor (video vs twin) | Tolerance of the mean |
|---|---|---|---|---|---|
| position (m) | 0.454 | 0.344 | 88 | 0.074 | 0.022 |
| across the view (m) | 0.066 | | 88 | 0.022 | 0.009 |
| along the view (m) | 0.438 | | 88 | 0.060 | 0.022 |
| outline overlap | 0.472 | 0.490 | 88 | 0.896 | 0.013 |
| ΔE all regions | 19.59 | 17.30 | 314 | 2.02 | 0.49 |
| ΔE shirt / shorts / socks / skin / hair | 19.19 / 19.06 / 20.44 / 22.31 / 15.13 | | 88 / 63 / 59 / 67 / 37 | 1.35 / 1.80 / 5.46 / 2.87 / 2.04 | |
| ball (m) | 0.091 | | 8 | – | – |
| pitch ΔE / contrast ratio / stripe correlation | 4.43 / 1.18 / 0.98 | | 10 | 0.0 | |
| score (0-100) | 26.4 | | | | |

- Not measurable: 21 of 109 player entries (noMask 12, cutOff 8, occluded 1); 68 of the 109 entries are players without a read number.
- The position error is almost all depth (along the view); across the view it is 7 cm.
- Origins: all `default` / `unrecorded` (no tool records origins yet; `provenance.py --derive` is US5).
- Visible on the crops: opponent-1002 is a goalkeeper in black in the video and rendered in the field kit (shirt ΔE 39).

## Runs per phase

### Repeatability and the 1 m shift (T030)

- Second run without changes (417 s): the report equals the baseline except `run` and `comparison`; every change 0, `worse` empty,
  `largestDrop` null (FR-004).
- `--shift 1,0` (every player 1 m along the pitch length, which is mostly across the camera's view): position mean 0.454 → 0.939 m
  (across 0.066 → 0.876 m), outline overlap 0.472 → 0.000, `worse` lists positionM, acrossM, iou (and pitch ΔE +0.03: the free pitch
  pixels move with the players; its twin tolerance is 0.003), largest drop own-15 at frame 162 (across +1.04 m); report, history and
  baseline untouched (SC-002).
- `/fidelity?match=veo-szene-nah-ki` (screenshot under `data/work/fidelity-dev/`): summary with floors, tolerances and changes, moments
  strip, per moment the players worst first with their strips, the not measurable ones with reasons, the circularity note (FR-006).

- Two lenses (T032 note): the Veo's lenses sit 7.8 cm apart with axes 90° apart, so they split the pitch rather than give a second
  view; the comparison uses the lens holding most of the scene (`scene_reference.region`). A scene spanning both lenses needs one
  region per lens (not built yet; the demo scene lies wholly in the left lens).

## Owner decisions (plan "Owner decisions needed")

| # | Question | Answer |
|---|---|---|
| 1 | SC-003 targets after the baseline | 2026-12-01: colour −30 % kept (ΔE ≤ 13.7); overlap lowered to +5 points (≥ 0.52) |
| 2 | Kit colour gap: marked per-team correction, regeneration with measured colours, or accept | open |
| 3 | Video-only face: generic template face (marked default) or featureless | open |
| 4 | Girth in three preset classes | open |
| 5 | Paid regeneration of failing kit sheets and a long-sleeved sheet | open |
| 6 | Moments: 10 evenly spread or the owner's own 10 | 2026-12-01: 10 evenly spread (12, 38, …, 238) |
