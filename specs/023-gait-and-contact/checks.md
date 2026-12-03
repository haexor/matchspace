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

2026-12-03, `tools/motion_report.py SCENE --contacts 12`, motion of 018 (afb008f). Measured again during US2 with the final measure
(research R7, correction): a foot stands on its sole, slip is the slower of heel and toe between two standing frames, the bounce is the
pelvis height above the grass, and the cadence runs from mid-stance to mid-stance. Jitter: RMS of the second difference of positions on
the pitch, cm per frame.

The report runs in about 1 s and gives byte-identical `report.json` on two runs.

| Scene median | `veo-szene-nah-ki` | `veo-szene-722` | Target |
|---|---|---|---|
| Planted share walk (1–2 m/s) | 0.517 | 0.465 | 0.60 ± 0.10 (SC-003) |
| Planted share jog (2–4 m/s) | 0.433 | 0.356 | 0.38 ± 0.10 |
| Planted share sprint (> 4 m/s) | 0.327 | 0.283 | 0.27 ± 0.10 |
| Slip in stance | 0.391 m/s | 0.168 m/s | < 0.05 |
| Bounce in range | 0.41 of steps | 0.34 | ≥ 0.8 (SC-002) |
| Bounce phase | 0.50 | 0.58 | middle third |
| Cadence within 15 % | 0.574 | 0.690 | ≥ 0.8 (SC-004) |
| Jitter path / knee / ankle / elbow / hand (cm) | 1.58 / 3.33 / 4.01 / 2.85 / 3.43 | 1.10 / 4.42 / 4.77 / 2.91 / 3.58 | at most half (SC-006) |
| Contact pairs, deepest | 1 pair, 12.4 cm | 6 pairs, 12.3 cm | ≤ 1 cm (SC-005) |
| Balance violations (`check_motion`, sole support) | 0.44 % | 0.45 % | ≤ 0.66 % (SC-008) |

- **First measure** (ankle rule, PR #58): planted share 0.255 / 0.214, slip 0.126 m/s, bounce in range 0.20, cadence 0.655 on the demo
  scene. The ankle rule counted a foot sliding on the grass with the heel up as lifted: on the sole the demo scene's feet are down about
  half the time and slide at 0.39 m/s. That is the gliding the owner sees.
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

2026-12-03, demo scene rebuilt with `tools/motion_update.py` (arguments of T003), 237–269 s per build (018: 236–331 s; the feet pass adds
about 6 ms per player). Before = motion of 018 in `motion.previous/`. Fidelity: `fidelity_report --against baseline`, with the viewer of
this branch; the 018 motion measured with the same viewer (local copy of the scene with the old motion) gives `worse: none`.

State of the branch (round 5):

| Scene median | before (018) | after | Target | |
|---|---|---|---|---|
| Planted share walk / jog / sprint | 0.517 / 0.433 / 0.327 | 0.631 / 0.382 / 0.357 | 0.60 / 0.38 / 0.27 ± 0.10 | SC-003: 1 player off |
| Slip in stance | 0.391 m/s | 0.025 m/s | < 0.05 | ok |
| Bounce in range, phase | 0.41, 0.50 | 0.44, 0.60 | ≥ 0.8, middle third | SC-002 miss (round 3: 0.92 ok) |
| Cadence within 15 % | 0.574 | 0.809 | ≥ 0.8 | SC-004 ok |
| Jitter path / knee / ankle / elbow / hand (cm) | 1.58 / 3.33 / 4.01 / 2.85 / 3.43 | 1.58 / 4.50 / 4.40 / 2.47 / 3.10 | US4 | knee up |
| `check_motion`, all rules (balance) | 0.44 % (0.44 %) | 0.32 % (0.26 %) | ≤ 0.66 % | ok |
| Path bound (to the path after the pose pass) | | 0.00 m | 0.15 / 0.05 m | ok |
| Players or ball missing in a frame of their appearance | 0 | 0 | 0 | ok |
| Walkers with both soles above 2 cm | 0.0 % | 1.4 % | | |
| Fidelity positionM / alongM / acrossM | 0.551 / 0.537 / 0.069 | 0.607 / 0.577 / 0.105 | tolerance 0.016 / 0.016 / 0.007 | **worse** |
| Fidelity IoU | 0.467 | 0.426 | tolerance 0.010 | **worse** |

Fidelity across the rounds (change against the baseline; the 018 motion: positionM −0.001, IoU +0.005):

| Round | Change | positionM | alongM | IoU | SC-002 / SC-004 |
|---|---|---|---|---|---|
| 1 | first build: flat foot, pelvis lowered up to 20 cm over whole steps | +0.012 | −0.008 | −0.044 | miss / miss |
| 2 | heel rise 45–55°, footprint at 40 % of the stance, foot rolls up to 60° | +0.084 | +0.070 | −0.024 | miss / ok |
| 3 | footprint at 50 %, roll by stance half, toe-up at most 25° | +0.087 | +0.074 | −0.029 | ok / ok |
| 4 | ankle 11 % of the leg above the grass (joints 2 cm up) | +0.127 | +0.116 | −0.029 | ok / ok |
| 5 | joints on the grass again; pelvis may sink up to 15 cm where needed | +0.054 | +0.040 | −0.035 | miss / ok |

Findings:
- **Figure height**: lowering whole steps (round 1) made the figures up to 15 cm smaller: IoU fell. The read height is what the video
  shows; the foot rolls first now (heel up about the toe, toe up about the heel) and the pelvis yields only where needed.
- **Feet in the viewer**: the figure's sole lies at the heel and toe joints. Raising them 2 cm (round 4) set the silhouettes' base 12 cm
  farther along the view: through the low camera a centimetre of height is several along the ground. The base point (`alongM`) follows
  the sole height (correlation +0.43 over the 186 measured players).
- **What remains**: the legs are no longer the legs read from the video. Their silhouettes and their lowest point differ from the
  video's, and the position and IoU measures react to that beyond their tolerance (1.6 cm along, 0.01 IoU).

What it took for the gait numbers (each measured on a rebuild):
- **Heel rise and landing** (research R3): with a flat foot the leg could not span one stance.
- **Sole measure**: see the baseline.
- **Track rounding**: `tracks.bin` stores the ground position to 1 cm and the joints relative to it to 1 mm, so every joint jumped with
  the rounding by up to 5 mm from frame to frame. A standing foot trembled at 0.13 m/s. `scene_output.snap_to_track` stores the joints
  relative to the rounded position: slip 0.135 -> 0.025 m/s.
- **Step rate between anchors** 0.6–1.6 → 0.8–1.25 of the pace's: noisy readings had made uneven, limping steps.
- **Footfalls from 0.7 m/s** (was 1.0): the change-over to held feet fell into slow walking.
- **`body_pace` starts at the first speed** (was 0): a player entering the scene running counted as standing for a few frames.
- **Leg length**: the players are youths (median hip to ankle 0.72 m against 0.84 m for the 1.75 m figure). The gait figures are scaled
  by the Froude rule (leg_size): cadence 0.68 -> 0.77.
- **Read footprint reach**: 0.25 / 0.12 / 0.05 m gave cadence 0.685 / 0.682 / 0.689: no effect, the spec's 0.25 m stays.
- **Balance check on the sole** (`check_motion.SOLE_SUPPORT`): with the ankle rule a foot on its toe with the heel up did not count as
  support (1.18 % of the new motion out of balance, 0.50 % with the sole rule). `pose_limits.balance_depth` keeps the ankle rule.
- **Path bound reference**: against the path before the pose step it was 0.93 m largest, 0.29 m mean: the 018 pose step's own
  correction from the video, not 023. The bound refers to the path at the end of the pose pass.

Open:
- Fidelity worse beyond tolerance (above): owner decision.
- Knee jitter rose (3.33 -> 4.50 cm): the knees swing through real steps. US4.
- Contact: the opponent-15 / own-6 duel. US3.
- Owner verdict on `/compare`: _pending_.

## US3 contact

_pending_

## US4 steadiness

_pending_
