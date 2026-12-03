# Implementation Plan: Gait and contact

**Branch**: `023-gait-and-contact` | **Date**: 2026-12-03 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/023-gait-and-contact/spec.md`

## Summary

Players glide because their feet are planted far too seldom (2–38 % of the time instead of 35–60 %) and slip when they are. The bounce
exists; it was mismeasured at first (research R1).

The plan works in the existing pose pipeline (`tools/scene_poses.py`):
- **Footfalls**: every moving player gets a schedule of alternating stances with the duty factor and step rate of the pace. It is timed
  by the video wherever a stance is visible. Each stance has a footprint on the measured path.
- **Legs**: they reach the footprints with the existing two-bone solve, and the upper body gets a pace-dependent bounce in the step's
  phase.
- **Contact**: before the feet, capsule body volumes of all players are kept apart by small, smoothed shifts within 0.15 m of the
  measured path.
- **Jitter**: halved where the measurement locates it, without touching the 018 quick moves.

The motion measurement (`tools/motion_report.py`) gets gait and contact sections with before/after. The viewer is unchanged; the motion
is rebuilt with `tools/motion_update.py` and judged on `/compare`.

## Technical Context

**Language/Version**: Python 3.12 (tools, `.venv`). The viewer (Nuxt 4, three.js 0.170) is unchanged.

**Primary Dependencies**: numpy and scipy (already used: `gaussian_filter1d`, signal); the existing pose modules `pose_limits`,
`foot_planting`, `pose_fit`, `motion_clips`, `motion_smoothing`, `motion_signals`, `body_contact`, `pose_selfcontact`, `ground_motion`.

**Storage**:
- Scene files as today: `poses/`, `tracks.bin`, `meta.json`.
- `motion.previous/` for the comparison.
- `motion/report.json` with new sections; `meta.motion.gait` counters.

**Testing**: `unittest` (`.venv/bin/python -m unittest discover -s tests`), one test file per new behaviour, on synthetic paths and
poses. Scene checks: `motion_report`, `check_motion`, `fidelity_report --against baseline`.

**Target Platform**: Linux workstation (the owner's laptop); the scene pipeline runs offline.

**Project Type**: Offline data pipeline (CLI tools) plus a static web viewer.

**Performance Goals**: The pose step of the demo scene takes at most 1.5 × today's time, which `motion_update` prints. Contact is
checked only for pairs closer than 1.5 m.

**Constraints**:
- Path bound: 0.15 m per frame and 0.05 m on average from the measured position.
- Fidelity not worse.
- Physically possible poses; nothing disappears.
- Information from the video only (general gait figures and the existing gait prior allowed).
- Files ≤ 500 lines; English; numbers only in docs.

**Scale/Scope**: 2 test scenes (`veo-szene-nah-ki` 250 frames × 20 players, `veo-szene-722`); other scenes on their next rebuild.

## Constitution Check

*Gate before Phase 0, re-checked after Phase 1.*

| Principle (spaex constitution, project rules in memory) | Status |
|---|---|
| Work in a dedicated worktree on a topic branch, PR to main, rebase merge | ✅ worktree `023-gait-and-contact`, one PR per story |
| Conventional Commits; no agent references in commits or files | ✅ |
| Files ≤ 500 LoC, one reason to change per file | ✅ new modules `footfalls`, `body_volumes`, `gait_measure`, `contact_measure`, `scene_feet`; `scene_poses.py` shrinks |
| Tests in separate files | ✅ `tests/test_footfalls.py`, `test_body_volumes.py`, `test_gait_measure.py`, `test_contact_measure.py`, `test_scene_feet.py` |
| Consult graphify before naming new functions, modules, tools | ✅ done (research R9) |
| Information only from the video; Veo at most a second opinion | ✅ timing and places from the reading and the measured path; gait figures are general knowledge (spec FR-014) |
| Poses must be physically possible (owner rule) | ✅ limits, reach and balance checks stay last in the chain (R3, R8) |
| Nothing may disappear (owner rule) | ✅ `scene_fill` untouched; gap check in the gates |
| Do not over-optimise one camera (owner rule) | ✅ contact keeps players apart without forcing distance; the overlap left at the bound is reported, not forced |
| Minors: footage and clips local, numbers only in docs and PRs | ✅ `data/work/motion/` |
| No local absolute paths, no secrets in commits | ✅ |

No violations, so Complexity Tracking stays empty.

**Re-check after Phase 1**: The design adds no package, page or viewer switch. It adds sections to an existing report, counters in an
existing meta block, and one helper split of `scene_poses.py`. The gates still pass.

## Project Structure

### Documentation (this feature)

```text
specs/023-gait-and-contact/
├── spec.md
├── plan.md              # this file
├── research.md          # R1–R10
├── data-model.md
├── quickstart.md
├── contracts/cli.md
├── checks.md            # numbers per story (created with US1)
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
tools/
├── footfalls.py          # new: step schedule, footprints, swing paths, bounce (R2, R3)
├── body_volumes.py       # new: capsules per player and frame, overlap between two players (R5)
├── scene_feet.py         # new: the contact and feet passes of the pose step (R4)
├── gait_measure.py       # new: gait numbers of a stored motion (R7)
├── contact_measure.py    # new: contact events of a stored motion (R7)
├── scene_poses.py        # split into pose pass + calls into scene_feet (R4)
├── foot_planting.py      # the two-bone leg solve extracted for reuse (R3)
├── body_contact.py       # + keep_bodies_apart (R5)
├── pose_selfcontact.py   # arm turn usable against another player's trunk (R5)
├── motion_report.py      # + gait and contact sections, --contacts (R7)
└── track_limits.py       # path low-pass where the reading did not move it (R6, only if US1 shows it is needed)

tests/
├── test_footfalls.py
├── test_body_volumes.py
├── test_scene_feet.py
├── test_gait_measure.py
├── test_contact_measure.py
└── test_body_contact_volumes.py
```

**Structure Decision**: Everything stays in the offline pipeline under `tools/` with tests under `tests/`, as in 018. The viewer
(`web/`) is untouched.

## Delivery

One PR per story, each judged by the owner on `/compare` before the next. The order is the owner's (no preference, so by visible gain):

1. **US1 measurement**. Its numbers form the baseline in `checks.md`.
2. **US2 steps and bounce**, on the demo scene.
3. **US3 contact**, on the demo and foul scenes.
4. **US4 jitter**, sized by the US1 split.

## Complexity Tracking

None.
