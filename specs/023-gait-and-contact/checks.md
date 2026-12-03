# Checks: Gait and contact

Numbers only. Scene data, footage and clips stay local (minors).

## Graphify outcome (T001, research R9)

Graph `graphify-out/2026-12-02/graph.json`:

| Planned | Existing candidates | Decision |
|---|---|---|
| `footfalls.py` | `step_plan`, `StepPlanTest` (foot_planting: steps when standing) | new module, distinct name |
| `body_volumes.py` | none (`capsule`: no nodes) | new module |
| `keep_bodies_apart` | `body_contact.keep_apart` (pelvis distance) | extend `body_contact.py` |
| `reach_leg` | the inline leg solve of `foot_planting.plant_feet` (`leg_ik`, `two_bone`: no nodes) | extract from `plant_feet` |
| `gait_measure.py`, `contact_measure.py` | `motion_signals.jitter()`, `motion_report` | new helpers of `motion_report`; `jitter()` reused |
| `scene_feet.py` | `scene_poses.fit_poses` | split out of it |

## Test scenes and their runs (T003)

As in 018 (`specs/018-natural-motion/checks.md`). Both scenes are rebuilt with `tools/motion_update.py SCENE -- <arguments>`; `$W` =
`data/work/veo-2026-11-01`, the last argument (output) is replaced by the tool.

| Scene | Arguments of `tools/veo_scene.py` |
|---|---|
| `veo-szene-nah-ki` | `- $W/camera.json - data/raw/veo/2026-11-01/scenes/nah_1466.mp4 1480 $W/nah/nah.det.json web/data/veo-2026-11-01 OUT` |
| `veo-szene-722` | `data/raw/veo/2026-11-01 $W/camera.json $W/veo_align.json $W/scene_722.mp4 722 $W/scene_722.det.json web/data/veo-2026-11-01 OUT` |

Current motion of the demo scene: `meta.motion.version` afb008f (018).

## Baseline (US1)

_pending_

## US2 steps and bounce

_pending_

## US3 contact

_pending_

## US4 steadiness

_pending_
