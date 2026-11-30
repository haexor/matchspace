# Implementation Plan: Natural motion and body feints

**Branch**: `018-natural-motion` | **Date**: 2026-11-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/018-natural-motion/spec.md`

## Summary

Make the players' motion lively without making it impossible. First a measurement (`tools/motion_report.py`) compares the shown
motion with the raw body-model reading per player and body part (kept share in the band of human movement, jitter above it) and lists
feint candidates; it fixes today's baseline. Then the pose chain is changed step by step, each step measured against that baseline:
(1) the fixed per-bone smoothing of trunk, pelvis and shoulders becomes a smoother that trusts a reading according to its quality
(single-frame jumps rejected, then a zero-lag smoother whose measurement noise follows the player's size in the image, occlusion and the
agreement of neighbouring frames; rate caps at physical limits); (2) the trunk gets separate pelvis and chest frames (pelvis tilt no
longer forced square to the trunk, lower/upper back between them, shoulder lift from the shoulder joints of the reading), derived in the
chain and in the viewer from the existing 20 joints; (3) the body path keeps measured sideways weight shifts; (4) running patterns (no
readings) get speed- and curve-dependent follow-through. A pose-only rebuild (`tools/motion_update.py`) recomputes the motion of an
existing scene and keeps the previous one next to it; the viewer gets a comparison page that overlays the previous motion as a ghost, in
sync with the video, and can export a short clip. Details and alternatives in [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12 (`.venv`; the body model keeps its own `.venv-sam`), TypeScript/JavaScript in the Nuxt 4 viewer (`web/`)

**Primary Dependencies**: numpy, scipy (existing); the existing pose chain (`tools/pose_limits.py`, `body_pose.py`, `scene_poses.py`,
`foot_planting.py`, `track_limits.py`, `scene_positions.py`, `pose_fit.py`, `motion_clips.py`); three.js r170, @nuxtjs/i18n, haex-ui;
Playwright via `tools/viewer_shot.py`; ffmpeg (clip export). No new dependency.

**Storage**: scene folders `web/data/<scene>/` (local, git-ignored): `meta.json`, `tracks.bin`, `poses/NNN.bin`; new: `motion/raw.npz`,
`motion/report.json`, `motion.previous/` ([data-model.md](data-model.md)); body readings in `data/work/**/*.det.json.body.npz`

**Testing**: `unittest` (Python, `tests/test_*.py`), Vitest (web); behaviour changes with tests in their own files

**Target Platform**: Linux workstation (RTX A2000 for the body model); viewer in current browsers

**Project Type**: CLI tools (Python) + static web viewer (Nuxt)

**Performance Goals**: pose-only rebuild within twice today's pose step (SC-007); measurement under 30 s per scene; comparison page at
normal frame rate for one player

**Constraints**: one camera, video information only; every pose physically possible (`tools/check_motion.py` must not report more
violations, SC-003); no invented feints (FR-013a); footage and clips show minors and stay local

**Scale/Scope**: two test scenes — `veo-szene-nah-ki` (250 frames, body readings from the `nah` run) and `veo-szene-722` (625 frames,
no body readings: motion from the keypoint fit with running patterns, falls); about 20 players each

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

The Speckit constitution (`.specify/memory/constitution.md`) is the unfilled template; the operative rules are the spaex project
constitution (`.spaex/constitution.md`) and the owner's standing decisions.

| Rule | Plan |
|---|---|
| Changes only in a linked worktree on a topic branch, PR to main, no squash merge | worktree `../matchspace.worktrees/018-natural-motion`, branch `018-natural-motion` |
| No agent attribution in commits, PRs, files | observed |
| Conventional Commits; tests for behaviour changes in their own files | per task |
| English code, docs, file names, data values; UI texts via i18n (de/en) | comparison page texts in `web/i18n/locales/{de,en}.json` |
| graphify-first authoring before new named modules | `graphify query` on main's graph before each new tool or module; extend `pose_limits`, `check_motion`, `scene_poses` where they fit |
| Poses physically possible; falls shown as falls | gates: `check_motion.py` violations, foul scene (SC-003, SC-006) |
| Only video information; Veo at most a second opinion | no external data |
| Do not over-optimise one camera | stop at the success criteria; no per-scene tuning |
| Minors: footage, AI views, clips stay local | clips under `data/work/`, never committed |

Gate: PASS. Post-design re-check: PASS (the design adds local files and one page; no rule touched).

## Project Structure

### Documentation (this feature)

```text
specs/018-natural-motion/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── cli.md          # motion_report.py, motion_update.py, viewer_shot.py --clip
│   └── viewer.md       # pose format (20 joints), /compare page and its query, page hook
└── tasks.md            # /speckit-tasks
```

### Source Code (repository root)

```text
tools/
├── motion_signals.py       # new: body-part angle series, band split, gain/correlation/jitter (shared by report and tests)
├── motion_report.py        # new: liveliness report and feint candidates (US1)
├── motion_smoothing.py     # new: single-frame jump rejection + quality-weighted zero-lag smoother (US2)
├── motion_update.py        # new: pose-only rebuild of an existing scene, keeps motion.previous/ (FR-011)
├── pose_limits.py          # changed: pelvis tilt, shoulder droop against the chest's up, physical rate caps
├── body_pose.py            # changed: readings in world axes through the model's own camera
├── scene_poses.py          # changed: new smoother, writes motion/raw.npz, sideways path component
├── scene_positions.py, track_limits.py    # changed: sideways component keeps measured weight shifts (US4)
├── pose_fit.py, motion_clips.py           # changed: follow-through of running patterns (FR-013a)
├── synth_poses.py          # unchanged: the 20-joint skeleton stays
├── check_motion.py         # unchanged: pelvis tilt and shoulder droop are bounded in pose_limits within the existing rules
└── viewer_shot.py          # changed: --clip for the comparison page

web/app/
├── pages/compare.vue, components/compare/   # new: comparison page (US5)
├── lib/scene/track.ts                       # unchanged 20-joint format, previous motion
├── lib/scene/pose-driver.ts (and avatar.js)   # spine from pelvis and chest frames, clavicle lift from the shoulder joints
└── lib/query.ts                             # parseCompareQuery

tests/   test_motion_signals.py, test_motion_report.py, test_motion_smoothing.py, test_motion_update.py,
         test_pose_limits_trunk.py, test_follow_through.py, test_weight_shift.py, test_viewer_shot_clip.py
```

**Structure Decision**: existing layout; new modules for new concerns (measurement, smoother, rebuild, comparison), changes in place
where the chain already has the step.

## Phases (order set by the owner)

1. Measurement and baseline (US1): `motion_signals`, `motion_report`, raw directions written by the chain, `motion_update` (pose-only
   rebuild, previous motion kept); baseline of both test scenes in `checks.md`.
2. Adaptive filtering (US2): `motion_smoothing` for trunk, pelvis and shoulders; measured against the baseline; `check_motion` gate.
3. Articulated trunk and pelvis (US3): chest frame, pelvis tilt, shoulder droop against the chest's up, viewer spine and clavicles.
4. Weight shift in the path (US4).
5. Running-pattern follow-through (FR-013a), checked on the foul scene.
6. Comparison page and clip export (US5).
7. Reading the unused video frames only if the measurement shows lost feints (FR-010).

## Complexity Tracking

None.
