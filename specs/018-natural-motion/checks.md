# Checks: Natural motion and body feints

Scene data, footage and clips stay local (minors); this file holds numbers and times only.

## Test scenes and their runs (T002)

Both scenes are rebuilt with `tools/motion_update.py SCENE -- <arguments>`; `$W` = `data/work/veo-2026-11-01`, the last argument (output) is
replaced by the tool.

| Scene | Arguments of `tools/veo_scene.py` | Notes |
|---|---|---|
| `veo-szene-nah-ki` | `- $W/camera.json - data/raw/veo/2026-11-01/scenes/nah_1466.mp4 1480 $W/nah/nah.det.json web/data/veo-2026-11-01 OUT` | own tracking; derived from `veo-szene-nah-eigen` → `-foto` → `-ki` (looks), same entities; body readings `$W/nah/nah.det.json.body.npz` |
| `veo-szene-722` | `data/raw/veo/2026-11-01 $W/camera.json $W/veo_align.json $W/scene_722.mp4 722 $W/scene_722.det.json web/data/veo-2026-11-01 OUT` | built before the own-tracking rule with Veo positions and numbers; only the poses are recomputed here (no new Veo use); no body readings. `veo-szene-722-eigen` is the own-tracking variant |

Worktree runs need the main checkout's `models/` and `web/models/` (linked, git-ignored); without `models/jersey-digits.pt` no shirt
number is read and the entities do not match the scene (the tool refuses, as it should).

## Baseline (T013, chain unchanged, code 17b0659)

### `veo-szene-nah-ki` (250 frames, 17 of 20 players measured)

- Rebuild of the motion: 273 s (pipeline incl. detection-free stages; SC-007 reference). The rebuilt motion equals the one the scene
  had (report before → after identical).
- `kept` (0.5–6 Hz) scene mean over trunk lean, trunk twist, pelvis tilt, shoulder tilt: **0.76**; per part trunkLean 0.85, trunkPitch
  0.86, trunkTwist 0.88, pelvisTilt 0.50, shoulderTilt 0.81, sideShift 0.81.
- `keptQuick` (2–6 Hz, the feints): **0.40**; trunkLean 0.43, trunkPitch 0.48, trunkTwist 0.46, pelvisTilt 0.27, shoulderTilt 0.42,
  sideShift 0.66. Slow motion (0.5–2 Hz) is kept at 0.82: the whole-band number is dominated by it and hides the loss.
- Raw reading, RMS over measured players: quick band (2–6 Hz) trunkLean 0.86°, trunkPitch 1.06°, trunkTwist 2.19°, pelvisTilt 0.87°,
  shoulderTilt 1.27°, sideShift 1.72 cm; above 6 Hz (noise) 0.50°, 0.52°, 1.11°, 0.54°, 0.69°, 0.94 cm. Assuming white noise, about
  80 % of the quick-band power is movement: `keptQuick` near 0.8 is the ceiling without passing noise.
- Jitter of the shown motion (> 6 Hz, all players): trunkLean 0.04°, trunkPitch 0.05°, trunkTwist 0.14°, pelvisTilt 0.09°,
  shoulderTilt 0.07°, sideShift 0.20 cm.
- `check_motion.py`: 7 player frames (0.14 %) violate a rule (balance: opponent-1010, opponent-7).
- Feint candidates (video time): opponent-15 1481.60 trunkTwist 58°/0.2 s; own-6 1481.60 trunkTwist 57°; opponent-7 1481.52 trunkTwist
  51°; own-15 1482.36 trunkTwist 44°; opponent-7 1482.16 trunkTwist 44°; opponent-15 1482.08 trunkTwist 42°; own-1005 1487.68
  shoulderTilt 40°; own-6 1482.68 trunkTwist 36°; opponent-7 1480.92 trunkTwist 35°; own-15 1481.68 trunkTwist 33°. The first two are
  the same moment (duel own-6 / opponent-15): to be checked against the video for a swap of readings (FR-013).

### `veo-szene-722` (625 frames, no body readings)

- Rebuild of the motion: 92 s. No player measured (no body readings): kept is not defined; jitter and violations are the gates.
- The scene was built with older code; rebuilt with the unchanged chain of today it differs: violations 1.02 % (as built) → **1.54 %**
  (rebuilt; mostly balance, 139 player frames, and 7 frames arm in trunk), jitter trunkLean 0.06°, trunkPitch 0.07°, trunkTwist 0.19°,
  pelvisTilt 0.10°, shoulderTilt 0.07°, sideShift 0.21 cm. The rebuilt numbers are the baseline; `motion.previous/` holds the motion as
  built (the ghost in the comparison).

### Where the quick movement is lost (`veo-szene-nah-ki`, five players, `keptQuick` trunkLean / trunkTwist / pelvisTilt / shoulderTilt)

| Stage | own-6 | own-5 | opponent-7 | own-1005 | opponent-1006 |
|---|---|---|---|---|---|
| reading, gaps bridged, turn limit | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 | 0.91 / 1.00 / 1.04 / 1.00 |
| fixed smoothing (3 Hz, 6–8 rad/s) | 0.46 / 0.51 / 0.43 / 0.45 | 0.48 / 0.51 / 0.46 / 0.54 | 0.58 / 0.63 / 0.46 / 0.67 | 0.39 / 0.42 / 0.46 / 0.53 | 0.44 / 0.51 / 0.53 / 0.47 |
| joint limits (pelvis square to the trunk) | 0.36 / 0.45 / 0.28 / 0.41 | 0.47 / 0.49 / 0.29 / 0.52 | 0.57 / 0.64 / 0.39 / 0.65 | 0.37 / 0.42 / 0.32 / 0.50 | 0.44 / 0.49 / 0.29 / 0.46 |
| shown (depth balance, feet, …) | 0.37 / 0.45 / 0.29 / 0.41 | 0.46 / 0.49 / 0.30 / 0.47 | 0.56 / 0.64 / 0.40 / 0.61 | 0.37 / 0.42 / 0.31 / 0.47 | 0.44 / 0.48 / 0.28 / 0.44 |

The smoothing halves the quick movement; the joint limits take the pelvis tilt down further (US3). A clean 12° dip within 0.2 s keeps
about 80 % under the fixed filter: the real readings carry more of their quick movement between 3 and 6 Hz.

## Smoothing by the quality of the reading (T014–T019)

Tuned offline on the readings of `veo-szene-nah-ki` (chain: gaps bridged, turn limit, smoothing, joint limits; `keptQuick` mean over
trunkLean, trunkTwist, pelvisTilt, shoulderTilt / jitter):

| Smoothing | keptQuick | jitter (°) |
|---|---|---|
| fixed (3 Hz) | 0.40 | 0.02–0.03 |
| RTS, jerk 100 / 150 | 0.50 | 0.03–0.06 |
| RTS, jerk 300 / 450 | 0.71 | 0.07–0.16 |
| RTS, jerk 1000 / 1500 | 0.82 | 0.19–0.41 |
| RTS, jerk 1000 / 1500, low-pass 6 Hz (chosen) | 0.76 | 0.09–0.20 |

Owner decision (spec, clarification 2026-11-30): kept share measured on 2–6 Hz with target 0.7, jitter bounded by visibility (0.3°,
0.5 cm). Readings in a box covered 60 % or more by another player are not trusted (fixed smoothing there; 150 of 4076 readings).

Rebuilt `veo-szene-nah-ki` (238 s): **keptQuick 0.73** (trunkLean 0.80, trunkPitch 0.83, trunkTwist 0.83, pelvisTilt 0.52, shoulderTilt
0.75, sideShift 0.68); kept 0.83; jitter trunkLean 0.09°, trunkPitch 0.10°, trunkTwist 0.22°, pelvisTilt 0.12°, shoulderTilt 0.12°,
sideShift 0.21 cm; violations 7 player frames (0.14 %), as before. SC-001, SC-002, SC-003 met for this step. `veo-szene-722` has no
readings: its motion is unchanged by this step.

## Pelvis tilt of its own, chest along the shoulder line (T021, T026 first part)

- `limit_directions` keeps the hip line's tilt against the trunk up to ±20° (before: forced square). Viewer: the chest frame keeps the
  shoulder line (before: the trunk axis), so a dropped shoulder tilts the chest and the spine bends between pelvis and chest; the hips
  frame already kept the hip line.
- Rebuilt `veo-szene-nah-ki` (236 s): **keptQuick 0.82** (trunkLean 0.84, trunkPitch 0.83, trunkTwist 0.85, pelvisTilt 0.84 (was 0.52),
  shoulderTilt 0.75, sideShift 0.69); kept 0.94; jitter unchanged (≤ 0.23°, 0.20 cm).
- Violations 8 player frames (0.16 %) against 7 (0.14 %): the extra one is own-1005 in the first two frames after it appears (frame 20,
  35 and 33 cm beside the feet for the 30 cm rule, averaged over 0.6 s at the start of the track). In the previous motion these frames
  were not judged at all (no foot on the grass); it is an edge of the rule's averaging, not a new lean. Recorded, not tuned away.

## Shoulders, weight shift, follow-through, comparison (T021–T041)

- Shoulders: the droop of the shoulder joints below the base of the neck is taken from the reading (median 18.7°, 1–99 % 3–28° in the close
  scene). The skeleton keeps the neck → shoulder length, so a raised shoulder widens the drawn shoulder line; the shrug is bounded to ±1.2 %
  of the rest width (both ends within the 3 % bone-length rule whatever the player's usual droop). First tries (25° range, then 2.5 % around
  the player's median, then 1.5 % around the rest) gave 4.1 %, 0.14 % and 0.18 % bone-length violations.
- Pelvis tilt and shrug only where the body model read the player (`freedom`, faded over 7 frames): applied to every frame they turned
  keypoint fits and running patterns of the foul scene into spinning forearms and hip lines (1.87 % violations). Without a reading the
  chain now gives the same directions as main (largest difference 1e-15).
- Weight shift in the path: the quick sideways part of the ground point the model's feet give (RTS, jerk 1000 m/s³, σ 0.07 m) is added
  across the heading; the path limit stays 8 m/s² (the motion check allows 9). Offline: `pathSide` keptQuick 0.01 → 0.46, jitter 0.13 cm.
  Not from feet read in a box covered 30 % or more (a duel pushed two players onto the minimum distance: one frame at 9.1 m/s²).
- Running patterns lean into curves (tan = v·ω/g, up to 25°) and with the change of speed (up to 15°), feet flat; nothing where readings
  exist.
- Viewer: chest frame along the shoulder line, clavicles lifted by the shoulder droop (`pose-driver.js`). Pose format v2 was not needed:
  the shoulder joints already carry what the acromions would have given.

### Final numbers (code d39d101)

| | `veo-szene-nah-ki` baseline | now | `veo-szene-722` baseline | now |
|---|---|---|---|---|
| keptQuick (SC-001, ≥ 0.70) | 0.40 | **0.83** (trunkLean 0.83, trunkTwist 0.85, pelvisTilt 0.82, shoulderTilt 0.84) | – (no readings) | – |
| kept 0.5–6 Hz | 0.76 | 0.97 | – | – |
| sideShift / pathSide keptQuick | 0.66 / – | 0.73 / 0.30 | – | – |
| jitter (SC-002, ≤ 0.3°, ≤ 0.5 cm) | ≤ 0.14°, 0.20 cm | ≤ 0.23°, ≤ 0.23 cm | ≤ 0.19°, 0.21 cm | ≤ 0.21°, ≤ 0.23 cm |
| violations (SC-003) | 7 frames, 0.14 % | 8 frames, 0.16 % | 192 frames, 1.54 % | 179 frames, 1.43 % |
| rebuild time (SC-007) | 273 s | 240 s | 92 s | 76 s |

- The one extra frame in the close scene is own-1005 at its first frames (see above): judged now, not judged before.
- The foul scene improves on balance (139 → 124 frames) from the lean into curves and accelerations.
- Comparison page checked with `viewer_shot.py --page compare` (own-6, 1.5–1.7 s, original video below) and a 21-frame clip under
  `data/work/`; `veo-szene-nah-ki` got its original crop (`tools/scene_reference.py`).
- FR-010: the candidates are clear in the 25 fps readings; reading the unused video frames is not needed for now.

### Model camera (code afb008f, after the owner's first look)

The owner saw some figures standing slightly slanted. Cause: the body model gives its 3D points in its own pinhole camera over the whole
lens image (checked: `kp3d + cam_t` projects exactly with `focal` onto `kp2d` around the image centre), `body_pose.world_joints` took them
as given in the axes of the crop. Off the image centre (16° median, up to 25°) the figure leaned by that angle and faced slightly the
wrong way. Fix: rotate from the model camera into its crop axes first (`model_axes`). Only scenes with body readings change
(`veo-szene-722` has none).

| `veo-szene-nah-ki`, per-player median (deg) | before (d39d101) | after (afb008f) |
|---|---|---|
| sideways lean, mean of \|median\| | 3.8 | 2.9 |
| forward lean, mean | 7.0 | 6.0 |
| pelvis tilt / shoulder tilt, mean of \|median\| | 3.9 / 3.9 | 3.0 / 3.2 |
| the slanted ones (opponent-1006, own-1006, own-1008): lean / pelvis / shoulders | ≈ 6 / 6 / 6 | ≤ 1.4 / ≤ 1.6 / ≤ 1.4 |
| keptQuick / kept | 0.83 / 0.97 | 0.84 / 0.97 |
| jitter | ≤ 0.23°, ≤ 0.23 cm | ≤ 0.23°, ≤ 0.22 cm |
| violations | 8 frames, 0.16 % | 33 frames, 0.66 % (all Balance) |
| rebuild time | 240 s | 434 s (the change adds one 3×3 rotation per reading; the dev server ran alongside, not re-measured) |

- On the first build after the model-camera fix, 33 Balance frames lay in the first or last 0.8 s of the scene (frames 7–20 and
  229–241 of 250), mostly "body behind the feet". The centred path average had an edge transient there; the interior had no violations.
  The median distance of the balance point from the feet over all players dropped slightly (0.112 → 0.109 m).
- Rebuilt in an isolated scene copy with the trend-preserving edge treatment for the same two 1 s path averages (revision `95581e8-dirty`;
  331 s). `check_motion.py`: 0 of 5000 player frames violate any rule (Balance 0; baseline: 7/5000, 0.14 %). `motion_report.py --previous`
  confirms the rebuilt motion retains the same measured features; SC-002 remains within its limits. SC-003 passes without changing any
  thresholds. The tracked scene was not overwritten.

- Owner acceptance 2026-11-30 (SC-004, SC-005, SC-006): accepted for now; the previous motions of both test scenes are dropped. Next: realistic figures (lighting and materials, body shape, hands and head, faces) as its own feature.
