# Tasks: Natural motion and body feints

**Input**: Design documents from `specs/018-natural-motion/` (spec, plan, research, data-model, contracts, quickstart)
**Tests**: required (project rule: every behaviour change with tests in their own files; image checks with `tools/viewer_shot.py`)
**Paths**: repository-relative; work happens in the worktree `../matchspace.worktrees/018-natural-motion`. Scene data (`web/data`) and
body readings (`data/work/**`) are local and come from the main checkout (`viewer_shot.py --web`); nothing of them is committed.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on unfinished tasks)
- **[Story]**: user story of spec.md (US1 to US5)

---

## Phase 1: Setup

- [x] T001 Refresh the knowledge graph on main after the merge of #41 and query it for the pose chain (`graphify query` on `pose_limits`, `scene_poses`, `body_pose`, `check_motion`, `pose-driver`) before the first new module; note the hits that change the plan in `specs/018-natural-motion/research.md` (graphify-first rule)
- [x] T002 Find the `veo_scene.py` arguments of the runs the two test scenes came from (`nah` run for `veo-szene-nah-ki`, the run of `veo-szene-722`) from README and `data/work/**` logs and record them (without local absolute paths) in `specs/018-natural-motion/checks.md`

---

## Phase 2: Foundational (blocks all stories)

- [x] T003 Shared series in a new `tools/motion_signals.py`: from bone directions (as `pose_limits.directions_of`) and pelvis positions per frame compute, in the body's heading frame, `trunkLean` (sideways and forwards, deg), `trunkTwist` (shoulder yaw − hip yaw, deg), `pelvisTilt` (hip line against horizontal, deg), `shoulderTilt` (deg), `sideShift` (pelvis across the heading after removing the 0.5 s mean, cm); band split with band 0.5–6 Hz and jitter above 6 Hz at 25 fps; `kept` = least-squares gain of shown onto raw in the band, `correlation` = band-limited correlation, `jitter` = RMS of the shown series above the band; NaN-safe over gaps (segments shorter than 1 s skipped)
- [x] T004 [P] Tests for T003 with synthetic series (pure sine at 2 Hz kept 1.0, halved amplitude kept 0.5, delayed copy lower correlation, 10 Hz noise counts as jitter only, gaps) in `tests/test_motion_signals.py`
- [x] T005 Write the raw directions in the pose step: `scene_poses.fit_poses` collects, per pose slot, the body-model bone directions in world axes before any smoothing or limit, `height_px`, `occluded` (share of the box covered by another player, from `overlap`) and `pelvis_offset` (pelvis relative to the mid-point of the feet); `scene_output` writes them as `motion/raw.npz` with keys `ids` (P,) str, `directions` (F, P, B, 3) float32 with NaN for no reading, `bones` (B,) str, `height_px` (F, P), `occluded` (F, P), `pelvis_offset` (F, P, 3), in `tools/scene_poses.py` and `tools/scene_output.py`
- [x] T006 [P] Test that a scene run with body readings writes `motion/raw.npz` with the documented keys, shapes and NaN for frames without reading, in `tests/test_motion_raw.py`
- [x] T007 Pose-only rebuild `tools/motion_update.py SCENE -- <veo_scene.py arguments>` and `--drop-previous` per `contracts/cli.md`: pipeline into a temporary folder, exit 1 naming the difference when entity ids, order or frame count differ, move `poses/` and `tracks.bin` into `motion.previous/` only if it does not exist yet (with `note.json` `{ "date", "version", "reason" }`), copy new `poses/`, `tracks.bin`, `motion/raw.npz`, update `meta.poses` and `meta.motion = { "version", "previous": "motion.previous/" }`, leave looks, faces, kit and events untouched (atomic writes via `tools/atomic_write.py`), print the time of the pose step (SC-007)
- [x] T008 [P] Tests for T007 with a small fake scene and a stubbed pipeline (mismatch → exit 1, previous kept across two updates, `--drop-previous`, untouched files byte-identical) in `tests/test_motion_update.py`

**Checkpoint**: raw readings and a previous motion can be produced for any scene; nothing in the viewer changes.

---

## Phase 3: User Story 1 – Measure how lively the motion is (P1) 🎯 MVP

**Goal**: one command per scene gives kept share, correlation and jitter per player and body part, scene means and feint candidates.
**Independent test**: `motion_report.py web/data/veo-szene-nah-ki` prints the table and ≥ 5 candidates with video time; a second run writes a byte-identical `motion/report.json`.

- [x] T009 [US1] `tools/motion_report.py SCENE [--previous] [--json] [--candidates N]` per `contracts/cli.md`: read `motion/raw.npz` (missing → exit 1 "no raw readings; rebuild the motion with tools/motion_update.py") and the shown poses (`poses/`, `tracks.bin` via `tools/track_file.py`), measure with `motion_signals`; "A player counts as measured when at least 40 % of its frames have a reading", others `{ "measured": false, "reason": "no body readings" }`; write `motion/report.json` in the shape of `data-model.md` with sorted keys and fixed rounding (deterministic)
- [x] T010 [US1] Feint candidates in `tools/motion_report.py`: peaks of the band-passed raw angular speed of trunk, pelvis and shoulders and of the sideways shift's acceleration, ≥ 0.4 s apart, sorted by size, with player, frame, video time (scene start + frame / fps), part, size and unit
- [x] T011 [US1] `--previous`: also measure `motion.previous/` and print before → after per part and for the scene means, in `tools/motion_report.py`
- [x] T012 [P] [US1] Tests for T009–T011 (unmeasured player with reason, candidate spacing and order, byte-identical report on repeat, `--previous` columns, missing raw → exit 1) in `tests/test_motion_report.py`
- [x] T013 [US1] Baseline: rebuild both test scenes with the unchanged chain via `motion_update.py`, run `motion_report.py --candidates 10` and `check_motion.py`; record scene mean kept, jitter per part, violations and the 10 candidates (player, video time) of each scene in `specs/018-natural-motion/checks.md`; if candidates fall between read video frames, note it for FR-010

**Checkpoint**: baseline recorded; every later step is measured against it (SC-001 to SC-003).

---

## Phase 4: User Story 2 – Feints and quick upper-body movement come through (P1)

**Goal**: trunk, pelvis and shoulder motion smoothed by reading quality instead of a fixed 3 Hz; single-frame jumps rejected.
**Independent test**: `motion_report.py --previous` on the demo scene shows the scene mean kept clearly above the baseline, jitter not above it; `check_motion.py` reports no more violations; the five largest candidates move with the video.

- [x] T014 [US2] `tools/motion_smoothing.py`: `reject_jumps(series, threshold)` replaces a reading that departs from the median of its ±2 neighbours by more than the body-part threshold while the neighbours agree with each other by the interpolation of the neighbours; `quality(height_px, occluded, agreement)` = `clip((height_px / 120)², 0.05, 1) × (1 − occluded) × agreement`, agreement falling from 1 to 0.2 beyond the threshold; `rts_smooth(series, quality, fps, accel_limit, sigma0)` constant-acceleration Rauch-Tung-Striebel smoother (forward Kalman + backward pass) with measurement noise σ² = σ₀² / quality and process noise from the body part's angular-acceleration limit; works on unit-vector directions per bone (smoothing in a local tangent frame, renormalised)
- [x] T015 [P] [US2] Tests for T014 (single-frame jump removed, three-frame genuine move kept, 0.2 s shoulder drop at 4 Hz keeps ≥ 0.7 of its amplitude at quality 1, noise at quality 0.05 smoothed harder than at 1, zero phase: peak time unchanged, lying frames passed through) in `tests/test_motion_smoothing.py`
- [x] T016 [US2] Use the new smoother for trunk (neck), pelvis (Hip) and shoulders in `pose_limits.smooth_directions` when quality is given (limbs and head keep today's Butterworth), rate caps trunk and pelvis 15 rad/s, shoulders 20 rad/s; pass quality per frame from `fit_poses` (from the raw `height_px`, `occluded`) in `tools/pose_limits.py` and `tools/scene_poses.py`; scenes without readings keep today's path
- [x] T017 [P] [US2] Tests that `smooth_directions` with quality keeps a measured hip dip and without quality behaves exactly as before (same output as the old function on a fixed input) in `tests/test_pose_limits_smoothing.py`
- [x] T018 [US2] Duel guard: where `overlap` marks two players overlapping and their readings swap (body_pose assignment moved the row), quality 0 for those frames so no feint appears from a swap (FR-013), in `tools/scene_poses.py`, test in `tests/test_motion_swap.py`
- [x] T019 [US2] Rebuild the demo scene with `motion_update.py`, measure with `--previous` and `check_motion.py`; record kept, jitter, violations in `specs/018-natural-motion/checks.md`; if SC-002 or SC-003 fail, tune `sigma0` and thresholds once (no per-scene values) and record why

**Checkpoint**: feints of trunk and shoulders visible where measured; measured gain recorded.

---

## Phase 5: User Story 3 – A more articulated trunk and pelvis (P2)

**Goal**: pelvis tilts on its own, lower and upper back bend separately, shoulders lift — from pose format v2.
**Independent test**: for a player on one leg the figure's pelvis line tilts like the measured one; for a player leaning into a turn chest and pelvis lean by different amounts; version-1 scenes render as before.

- [x] T020 [US3] Read `chest` (mid-shoulders as read) and the acromions (MHR 67, 68) with the neck (69) from the body readings in `tools/body_pose.py`; carry them through `fit_poses` as extra directions (`chest`, `lClavicle`, `rClavicle`), NaN where not read (not needed: the shoulder joints of the reading carry the lift; see checks.md)
- [x] T021 [US3] In `pose_limits.limit_directions`: pelvis frame from the hip line with the pelvis→neck up made orthogonal to it (pelvis tilt against the trunk kept up to ±20° instead of forcing the hip line square); bend between pelvis and chest frame limited to lateral flexion ±30°, flexion 45° / extension 25°, rotation ±45°; clavicle lift from acromion height above the shoulder joint limited to 0–30°, no fixed 18° droop when acromions are read; without readings today's behaviour, in `tools/pose_limits.py`
- [x] T022 [P] [US3] Tests for T021 (hip drop of 12° kept, 30° capped at 20°, spine bend limits, clavicle 0–30°, no reading → unchanged output) in `tests/test_pose_limits_trunk.py`
- [x] T023 [US3] Pose format v2: `meta.poses.version` 2, joints 0–19 as version 1 then `chest` (20), `lClavicle` (21), `rClavicle` (22); missing value as version 1; layout unchanged (frame, player, joint, [x, y, z], int16 mm relative to the track), in `tools/scene_output.py` and `tools/synth_poses.py`, test in `tests/test_pose_format_v2.py` (not needed, see T020)
- [x] T024 [US3] `check_motion.py` rules `Pelvis tilt` (pelvis line against the trunk beyond ±20°), `Spine bend` (between pelvis and chest frame beyond the human range of T021), `Clavicle` (lift outside 0–30°); existing output format, totals include the new rules; version-1 scenes skip them, in `tools/check_motion.py`, tests in `tests/test_check_motion_trunk.py` (not needed: pelvis tilt and shrug are bounded in pose_limits within the existing rules)
- [x] T025 [P] [US3] `track.ts` reads `meta.poses.version` and exposes the extra joints when present (version 1 unchanged), tests in `web/app/lib/scene/track.test.ts` (not needed, see T020)
- [x] T026 [US3] Pose driver: hips frame from the hip line with its own up (pelvis tilt kept), chest frame from the shoulder line with its own up (mid-shoulders → neck), Spine, Spine1, Spine2 slerped between the two frames at 1/3, 2/3, 1, clavicles lifted towards `lClavicle`/`rClavicle`; version-1 data as today; for both the template figure and the legacy model in `web/app/lib/scene/pose-driver.js` and `web/app/lib/scene/avatar-body.js`
- [x] T027 [P] [US3] Tests for T026 with a fixture skeleton (tilted pelvis gives a tilted hips bone, chest/pelvis lean difference spread over the spine bones, clavicle lift, version 1 unchanged) in `web/app/lib/scene/pose-driver.test.ts`
- [x] T028 [US3] Rebuild the demo scene, measure (`pelvisTilt`, `trunkLean` kept), `check_motion.py`, screenshots of a one-leg stance and a turn with `viewer_shot.py` (local); record in `specs/018-natural-motion/checks.md`

**Checkpoint**: pelvis, back and shoulders move separately where read; violations not above baseline.

---

## Phase 6: User Story 4 – Weight shifts in the body path (P2)

**Goal**: measured sideways shifts of the body centre reach the path; straight runs stay calm.
**Independent test**: for the feint candidates the sideways path follows the measured shift (direction, timing); `sideShift` jitter of straight runs not above baseline.

- [x] T029 [US4] Split the path into along and across the heading; the across component takes the smoothed `pelvis_offset` (T014 smoother, quality from image size) where readings exist; across-heading acceleration limit about 12 m/s² over 0.2 s, along heading unchanged 8 m/s² over 0.4 s, in `tools/track_limits.py` and `tools/scene_positions.py` (`smooth_track`), applied in `fit_poses`
- [x] T030 [P] [US4] Tests (a 15 cm shift within 0.5 s kept in direction and timing; straight run at constant speed with noisy offsets gives no more sideways jitter than today; feet stay planted — `foot_planting` no slide) in `tests/test_weight_shift.py`
- [x] T031 [US4] Rebuild the demo scene, measure `sideShift` kept and jitter, `check_motion.py` (foot sliding), record in `specs/018-natural-motion/checks.md`

**Checkpoint**: weight shifts visible; path jitter not above baseline.

---

## Phase 7: Running-pattern follow-through (FR-013a, part of US2's "no longer stiff")

**Goal**: players and moments without readings get speed- and curve-dependent follow-through, never feints.
**Independent test**: foul scene: running players show arm swing, bounce and lean into curves; falls unchanged.

- [x] T032 [US2] Follow-through from the path in `tools/pose_fit.py` / `tools/motion_clips.py`: counter-rotation of shoulders against pelvis proportional to cadence, vertical trunk bounce with step phase, lean into curves tan θ = v²/(g r) capped at 25°, forward lean with acceleration, pelvis shift over the stance foot 2–4 cm at a jog; only for frames without readings, blended over 0.3 s at the borders to measured motion; lying and falling frames untouched
- [x] T033 [P] [US2] Tests (curve lean from v and r, cap 25°, no follow-through where readings exist, smooth border, standing player unchanged, lying unchanged) in `tests/test_follow_through.py`
- [x] T034 [US2] Rebuild the foul scene with `motion_update.py`, `check_motion.py` against the baseline, screenshots of its falls (local), record in `specs/018-natural-motion/checks.md` (SC-006 prepared for the owner)

---

## Phase 8: User Story 5 – Compare old and new motion (P3)

**Goal**: `/compare` shows the current motion with the previous one as a ghost on the same figure, next to the video; a clip can be exported.
**Independent test**: `/compare?match=veo-szene-nah-ki&player=own-6&from=3.2&to=4.4&speed=0.25` plays both in sync; `viewer_shot.py --page compare --clip` writes an MP4.

- [x] T035 [P] [US5] `parseCompareQuery` in `web/app/lib/query.ts` (`match` default `game1`, `player` default first player with a reading, `from`/`to` default whole scene, `speed` one of 0.25, 0.5, 1 default 0.25, `ghost` `0`/`1` default `1`, `figure`, `fx` as the other pages), tests in `web/app/lib/query.test.ts`
- [x] T036 [P] [US5] `meta.ts`: `motion?: { version: string; previous?: string }`; `loadTrack(..., { previous: true })` loads `motion.previous/` as a second track sharing entities and frames, in `web/app/lib/scene/meta.ts` and `web/app/lib/scene/track.ts`, tests in `web/app/lib/scene/track.test.ts`
- [x] T037 [P] [US5] i18n namespace `compare` (title, player, range, speed, ghost, noPrevious, export hint) in `web/i18n/locales/de.json` and `web/i18n/locales/en.json` (key parity test passes)
- [x] T038 [US5] Ghost figure: second instance of the same figure with shared geometry and cloned materials at opacity 0.35, `depthWrite: false`, drawn after the main figure, in `web/app/lib/scene/ghost.ts`, tests in `web/app/lib/scene/ghost.test.ts`
- [x] T039 [US5] Page `web/app/pages/compare.vue` with `web/app/components/compare/CompareStage.vue` and `CompareBar.vue` (haex-ui controls): chosen player, current motion, ghost of the previous one, `ReferenceVideo` of the same time beside it, loop over the range at `speed`; no previous motion → note `compare.noPrevious` and the current motion alone; page hook `window.__compare = { frames: [first, last], setFrame(f) }` and `<html data-viewer-state>`
- [x] T040 [US5] `viewer_shot.py --clip`: step the compare page frame by frame through the range via `window.__compare.setFrame`, encode with ffmpeg at 25 fps of playback time × speed, print the path; refuse output outside `data/work/` with a note (minors), in `tools/viewer_shot.py`, tests in `tests/test_viewer_shot_clip.py`
- [x] T041 [US5] Check the page with `viewer_shot.py --page compare` for one candidate and export one clip (local); record in `specs/018-natural-motion/checks.md`

**Checkpoint**: the owner can judge each candidate (SC-004) and the foul scene's falls (SC-006).

---

## Phase 9: Polish & cross-cutting

- [x] T042 FR-010 decision: from the baseline and the latest report, check whether the largest candidates are lost between read video frames; only then read the missing frames for the two test scenes and report the time; otherwise record "not needed" in `specs/018-natural-motion/checks.md`
- [x] T043 [P] Docs: README (motion measurement, pose-only rebuild, comparison page, clip export, where clips go) and `web/README.md` (`/compare`, pose format v2)
- [x] T044 [P] Run all tests (`.venv/bin/python -m unittest discover tests`, `nix develop --command pnpm -C web test`, `pnpm -C web typecheck`) and fix failures
- [x] T045 SC-007: time of the pose step before and after, recorded in `specs/018-natural-motion/checks.md`
- [x] T046 Owner acceptance: SC-004 (five largest candidates), SC-005 (scene at normal speed), SC-006 (falls); after acceptance `motion_update.py --drop-previous` on the test scenes
- [x] T047 PR to main (haexor token, rebase merge, no attribution)

---

## Dependencies & execution order

- Setup (T001–T002) → Foundational (T003–T008) → US1 (T009–T013, baseline) → US2 (T014–T019) → US3 (T020–T028) → US4 (T029–T031) → follow-through (T032–T034) → US5 (T035–T041) → Polish.
- The order of US2 → US3 → US4 → follow-through is the owner's; each step is measured against the baseline before the next.
- US5's web parts (T035–T038) depend only on Foundational (`meta.motion`) and can be built in parallel with US2–US4; the page check (T041) needs a previous motion (T019 or later).
- US3's viewer work (T025–T027) can start once the format (T023) is fixed.

## Parallel examples

- Foundational: T004, T006, T008 (tests in separate files) beside their implementations.
- US2: T015 and T017 beside T014/T016.
- US3: T022, T025, T027 in parallel once T021 and T023 are fixed.
- US5: T035, T036, T037 together; T038 next.

## Implementation strategy

- MVP: Phases 1–3 (measurement and baseline). It already answers "how much do we lose" and lists the feints to look at.
- Then one chain step at a time, each rebuilt, measured with `--previous` and gated by `check_motion.py`; stop at the success criteria, no per-scene tuning (one camera).
- Commits per task or small group (Conventional Commits, no attribution); clips, footage and scene data never committed.
