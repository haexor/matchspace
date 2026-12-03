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
| `gait_report.py` | `motion_report` (018) | new helper, so `motion_report.py` stays small |

## Test scenes and their runs (T003)

As in 018 (`specs/018-natural-motion/checks.md`). Both scenes are rebuilt with `tools/motion_update.py SCENE -- <arguments>`; `$W` =
`data/work/veo-2026-11-01`, the last argument (output) is replaced by the tool.

| Scene | Arguments of `tools/veo_scene.py` |
|---|---|
| `veo-szene-nah-ki` | `- $W/camera.json - data/raw/veo/2026-11-01/scenes/nah_1466.mp4 1480 $W/nah/nah.det.json web/data/veo-2026-11-01 OUT` |
| `veo-szene-722` | `data/raw/veo/2026-11-01 $W/camera.json $W/veo_align.json $W/scene_722.mp4 722 $W/scene_722.det.json web/data/veo-2026-11-01 OUT` |

Current motion of the demo scene: `meta.motion.version` afb008f (018).

## Baseline (US1)

2026-12-03, `tools/motion_report.py SCENE --contacts 12`, motion of 018 (afb008f). Baseline definitions:
- planted share: the pipeline's own stance rule, originally reported as the mean of both feet;
- jitter: RMS of the second difference of positions on the pitch, cm per frame.

The planted-share values in the baseline table are the original mean of both feet; later reports retain the left and right values
separately.

The report runs in about 1 s and gives byte-identical `report.json` on two runs.

| Scene median | `veo-szene-nah-ki` | `veo-szene-722` | Target |
|---|---|---|---|
| Planted share walk (1–2 m/s) | 0.255 | 0.466 | 0.60 ± 0.10 (SC-003) |
| Planted share jog (2–4 m/s) | 0.214 | 0.342 | 0.38 ± 0.10 |
| Planted share sprint (> 4 m/s) | – (too few steps) | 0.285 | 0.27 ± 0.10 |
| Slip in stance | 0.126 m/s (per player 0.08–0.70) | 0.138 m/s | < 0.05 |
| Bounce in range | 0.20 of steps | 0.33 | ≥ 0.8 (SC-002) |
| Bounce phase | 0.49 | 0.54 | middle third |
| Cadence within 15 % | 0.655 | 0.622 | ≥ 0.8 (SC-004) |
| Jitter path / knee / ankle / elbow / hand (cm) | 1.58 / 3.33 / 4.01 / 2.85 / 3.43 | 1.10 / 4.42 / 4.77 / 2.91 / 3.58 | at most half (SC-006) |
| Contact pairs, deepest | 1 pair, 12.4 cm | 6 pairs, 12.3 cm | ≤ 1 cm (SC-005) |

- **Gait prior versus reading**: `veo-szene-722` has no body readings: its legs come from the gait prior, and its feet stand far more
  realistically (0.47 / 0.34 / 0.29) than the demo scene's legs read from the video (0.26 / 0.21). The rhythm is not the problem; the
  read legs are (research R1, R2).
- **Jitter split** (input for US4): legs (knee 3.3, ankle 4.0 cm) and arms (elbow 2.8, hand 3.4 cm) shake about twice as much as the path
  (1.6 cm). The legs are rebuilt by US2.
- **SC-001 numbers in the spec** came from a quicker first measurement (mean absolute component instead of RMS): the spec now refers
  to this table.
- **Contact moments for the owner**:

| Scene | Pair | Video time | Parts | Depth | Frames |
|---|---|---|---|---|---|
| demo | opponent-15 / own-6 | 1480.12 s | arm in trunk | 12.4 cm | 14 |
| demo | opponent-15 / own-6 | 1482.80 s | forearm in trunk | 8.8 cm | 10 |
| 722 | opponent-14 / own-19 | 727.04 s | trunk / arm | 12.3 cm | 22 |
| 722 | opponent-11 / own-15 | 723.88 s | thigh in thigh | 11.7 cm | 5 |
| 722 | opponent-11 / own-15 | 723.40 s | trunk / arm | 8.6 cm | 5 |
| 722 | own-9 / referee-2 | 723.56 s | shin in shin | 8.5 cm | 6 |
| 722 | opponent-5 / own-9 | 729.48 s | thigh / shin | 7.1 cm | 4 |

## US2 steps and bounce

_pending_

## US3 contact

_pending_

## US4 steadiness

_pending_
