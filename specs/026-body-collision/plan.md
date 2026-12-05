# Implementation Plan: Body collision

**Branch**: `026-body-collision` | **Date**: 2026-12-05 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/026-body-collision/spec.md`

## Summary

One body model per preset, one measurement over all pairs of body parts that may not touch, and one correction that removes their
overlaps over a player's whole motion. It replaces the arm-only corrections of today.

**Body model** (research R2, R3): built with each template. Per preset:
- a chain of tapered capsules per limb part (upper arm, forearm, hand, thigh, shin, foot), with stations fitted at the adopted 70th percentile
  (60th for the head);
- three capsules across the trunk (pelvis, waist, chest);
- an upright capsule chain around the head, anchored at the neck.

All of them are fitted to the template's body mesh. They are stored with the preset and placed on a player exactly as the viewer fits the
figure (scale from the leg, limb parts between the player's own joints). The contact table allows only parts that meet at a joint to
touch (R10).

**Measurement** (R9): per player and forbidden pair, the frames with an overlap above 1 cm and the deepest overlap. It runs in the scene
build's final check (`check_motion`, rule "Body part in body part"), as a tool on any built scene, and in the viewer's figure check, with
shared formulas and a shared fixture.

**Correction** (R4–R7): a tool on a built scene. It solves a sparse least-squares problem per player and window of overlapping frames:
- what it changes: corrections of the joint positions;
- what it penalises: overlap, bone length, distance from the original pose, jumps and jerk over time;
- standing feet move only as a whole for their whole stand.

Afterwards the poses go through the existing bone-length and joint-limit functions. The scene build and the girth step call it; it replaces
`pose_selfcontact` (US2) and, in the viewer, the skull check of the arms (US3).

## Technical Context

**Language/Version**:
- **Build and tools**: Python 3.12, with Blender's Python inside the template build.
- **Viewer**: TypeScript, Nuxt 4, three.js.

**Primary Dependencies**: numpy and scipy (`scipy.optimize.least_squares`, `scipy.sparse`; both already used, e.g. `body_contact.py`),
the template build (`template_build.py`, `template_blender.py`), the pose chain (`pose_limits.py`, `foot_planting.py`). No new packages.

**Storage**: files.
- **Body model**: in the template glb (`asset.extras.bodyModel`) and in `web/models/player/presets.json`. Both are git-ignored and built
  locally.
- **Corrected poses**: in the scene's pose chunks.
- **Reports**: in the scene's `meta.json` and the build output.

**Testing**: Python `unittest` (`tests/`), Vitest (`web/`), a shared JSON fixture for the Python and TypeScript formulas; the scene build's
check and the viewer's figure check on the demo scene; clips for the owner.

**Target Platform**: Linux build machine (devShell; templates outside it); the browser viewer only reads the model.

**Project Type**: data pipeline (CLI tools) and a web viewer.

**Performance Goals**: the correction adds under 1 minute to building the demo scene (SC-010); no cost in the browser (the viewer only
measures in its figure check, which runs on demand).

**Constraints**:
- overlaps up to 1 cm are touching;
- the correction changes by at most 1 cm per frame (99 %) and 3 cm anywhere;
- no extra foot slip;
- bone lengths stay within 1 mm;
- joint limits hold;
- fidelity to the video worse by at most 2 %.

**Scale/Scope**: 5 presets; scenes of about 20 players and 250–750 frames; about 11 % of player-frames overlap today.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Rule | How this plan holds it |
|---|---|
| Changes only in worktrees | worktree `matchspace.worktrees/026-body-collision`, branch from `origin/main` |
| graphify first before new functions | research R1 lists the existing artifacts; reused: `segment_distance`, `foot_planting.contacts`, `pose_limits`, `check_motion`, the figure check; replaced, not duplicated: `pose_selfcontact`, `head-clearance` |
| Files about 500 lines at most | new modules split by job (model, measure, solver, tool); touched files are below 400 lines today (`penetration.ts` 385, `figure-check.ts` 364): the viewer measure goes into a module of its own |
| Tests in their own files | every new module gets a test file |
| English code, docs, data; UI texts through i18n | no new UI text planned; if the figure check shows the new numbers, through i18n |
| No local absolute paths, no secrets | paths relative; the model is data from the build |
| Conventional Commits, no squash merge, no agent attribution | as in every feature |
| Errors as toasts, settings apply on selection | no new settings or actions in the UI |
| Footage of minors stays local | clips and renders under `data/work/`; docs and PRs carry numbers |

**Result**: passes; no exceptions to justify.

## Project Structure

### Documentation (this feature)

```text
specs/026-body-collision/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── body-model.md          # body model in the glb and presets.json
│   ├── self-collision.md      # measurement: report fields, build check rule, viewer figure check
│   └── body-collision-cli.md  # the tool on a built scene
└── tasks.md                   # /speckit-tasks
```

### Source Code (repository root)

```text
tools/
├── template_body.py          # NEW (US1): fit of the body model in Blender, called by template_blender.py
├── template_blender.py       # US1: calls template_body before the covered faces are removed; writes the model next to the glb
├── template_build.py         # US1: stamps the model into the glb (asset.extras.bodyModel) and lists it in presets.json
├── template_preset.py        # US1: template_body.py in FINGERPRINT_TOOLS
├── body_model.py             # NEW (US1): load a preset's model, place it on a player's joints, contact table, pair depths
├── self_collision.py         # NEW (US1): measurement per player and pair; CLI --measure on a scene
├── check_motion.py           # US1: rule "Arm in trunk" → "Body part in body part" (self_collision)
├── collision_solver.py       # NEW (US2): windows, residuals, sparse Jacobian, least squares, limits and lengths afterwards
├── body_collision.py         # NEW (US2): the tool on a built scene (correct or measure), report into meta.json
├── scene_poses.py            # US2: keep_arms_out removed from the pose chain
├── veo_scene.py, motion_update.py  # US2: call body_collision at the end
├── body_girth.py             # US2: calls body_collision for players whose figure changed
└── pose_selfcontact.py       # US2: removed (with tests/test_pose_selfcontact.py); its users adapted

tests/
├── test_template_body.py     # fit on synthetic meshes (cylinders, a sphere)
├── test_body_model.py        # placement and scaling as the viewer fits; contact table; depths
├── test_self_collision.py    # counts and depths on synthetic poses
├── test_collision_solver.py  # crossing legs, arm in the belly, hand at the head, standing feet, smoothness, no-overlap unchanged
├── test_body_collision.py    # the tool on a small synthetic scene
└── fixtures/body-model.json  # shared with the viewer: joints, model, expected depths

web/app/lib/scene/
├── body-model.ts             # NEW (US1): the same placement and depths as body_model.py
├── self-collision.ts         # NEW (US1): measurement in the figure check
├── figure-check.ts           # US1: adds the self-collision numbers per figure
├── presets.ts                # US1: the bodyModel field of a built preset
├── pose-driver.ts, template.ts  # US3: no skull check for template figures
└── head-clearance.ts         # US3: kept for avatar.js only (the fallback figure has no body model)
```

**Structure Decision**: the repository's two parts as they are: Python tools under `tools/` with tests under `tests/`, the viewer under
`web/`. The body model is data of the template build; the measurement exists once per language, kept equal by a shared fixture.

## Delivery

Each story is its own pull request. The owner looks at each before the next.

1. **US1, measurement**:
   - body model fit and storage;
   - measurement in the build check, the tool and the viewer's figure check;
   - baseline numbers on the demo scene;
   - the fit report per preset.
2. **US2, correction**:
   - solver and tool, wired into the scene build and the girth step, with `pose_selfcontact` removed;
   - the demo scene corrected;
   - numbers before and after (SC-001–SC-006, SC-010);
   - clips for the owner (SC-009).
3. **US3, viewer**:
   - no skull check for template figures;
   - the figure check without it (SC-008);
   - frame time before and after.

## Open points for the tasks

- **The old figure** (settled): `avatar.js` is the fallback while no template is built (`useSceneAssets.ts`). It keeps
  `head-clearance.ts`, because it has no body model; US3 drops the skull check for template figures only.
- **Hand and foot points**: the template's rest joints for hand and foot ends (hand length, heel, toe). Map them from the rig bones to the
  20-joint skeleton in `template_body.py`, and check them against `pose-driver.ts`.
- **Contact between players**: `tests/test_body_volumes.py` and `tests/test_contact_measure.py` use `pose_selfcontact`. When it is
  removed, give them what they need from `body_model.py`, or a constant of their own.

## Complexity Tracking

No constitution violations to justify.
