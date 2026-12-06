# Checks: Natural body

Numbers only. Renders and clips of players stay under `data/work/`.

## Graphify (research R1)

The graph of the fork point (9774 nodes, `graphify-out/graph.json`) was queried on 2026-12-06 for ankle, dorsiflexion, plantarflexion,
joint angle, range of motion, gait, cadence, crouch, arm swing, wrist, pronation and hand pose. Found:

- the 023 gait measure (`tools/gait_measure.py`) and its report helper `tools/gait_report.py`, which prints the gait section of
  `tools/motion_report.py`;
- `foot_planting.contacts` (standing feet) and the running cadence of `tools/motion_clips.py`;
- the fixed joint limits of `tools/pose_limits.py` and the rules of `tools/check_motion.py`.

Nothing measures joint angles against ranges, the ankle, or gait against published norms. The new modules extend these: the four speed
bands live in `gait_measure`, the naturalness section of the report goes into a sibling of `gait_report` (`tools/nature_report.py`), and
the rules of `check_motion` call `joint_ranges` and `gait_nature`.

## Run arguments of the real scenes (US2)

T026. The scenes are rebuilt with `tools/motion_update.py SCENE -- <arguments>`. `$W` = `data/work/veo-2026-11-01` and `$R` =
`data/raw/veo/2026-11-01/scenes`; the last argument (`OUT`) is replaced by the tool.

Only the demo scene and 722 have recorded arguments (018 and 023 checks). The build logs hold no command lines, so the others are
reconstructed from the inputs in `$W` and the scene's `meta.source`. `motion_update.py` refuses a rebuild whose entities, order or frame
count differ from the scene, so a wrong reconstruction cannot overwrite a scene; the column "status" records the outcome of the first
rebuild.

The `-ki`, `-foto` and `-eigen` variants of one run share its motion and differ only in looks, so each is rebuilt with the same arguments.

| Scenes | Arguments of `tools/veo_scene.py` | Source | Status |
|---|---|---|---|
| nah-ki, nah-foto, nah-eigen | `- $W/camera.json - $R/nah_1466.mp4 1480 $W/nah/nah.det.json web/data/veo-2026-11-01 OUT` | recorded (018) | |
| nah2-ki, nah2-foto | `- $W/camera.json - $R/nah2_4928.mp4 4928 $W/nah2/nah2.det.json web/data/veo-2026-11-01 OUT` | reconstructed | |
| wurf-ki, wurf-foto | `- $W/camera.json - $R/wurf_906.mp4 906 $W/wurf/wurf.det.json web/data/veo-2026-11-01 OUT` | reconstructed | |
| wurf-eigen | not found: `meta.source` names second 942 and no video or detections of that start exist | | left out |
| 705 | `data/raw/veo/2026-11-01 $W/camera.json $W/veo_align.json $W/scene_705.mp4 705 $W/scene_705.det.json web/data/veo-2026-11-01 OUT` | README | Veo positions as built; only the poses are recomputed (as 722 in 018) |
| 705-eigen | `- $W/camera.json - $W/scene_705.mp4 705 $W/scene_705.det.json web/data/veo-2026-11-01 OUT` | README | |
| 722 | `data/raw/veo/2026-11-01 $W/camera.json $W/veo_align.json $W/scene_722.mp4 722 $W/scene_722.det.json web/data/veo-2026-11-01 OUT` | recorded (018) | as 705 |
| 722-eigen | `- $W/camera.json - $W/scene_722.mp4 722 $W/scene_722.det.json web/data/veo-2026-11-01 OUT` | reconstructed (as 705-eigen) | |
| 4928-eigen, 4928-koerper, 4928-luft | `- $W/camera.json - $R/panorama_4928_45s.mp4 4928 $W/scenes/4928_45s.det.json web/data/veo-2026-11-01 OUT` | reconstructed; the camera may be `$W/camera-eigen.json` | |

## Baseline (US1)

Measured on 2026-12-06 with table version 1 (`tools/nature_report.py` and `tools/check_motion.py` of this branch) on the 15 real scenes
of 026 and on the 023 US2 motion set aside (`web/data/veo-szene-nah-ki/motion.023-steps/`, measured in place: it is a complete motion
folder). The demo scene carries the 018 motion plus the 026 correction. Its body-model readings (`motion/raw.npz`) had gone into
`motion.023-steps/` when the scene was set back; they were copied back, so that `tools/motion_report.py` runs there. The readings come
from the same video and body model.

"Beyond a range": player-frames with any joint more than the table tolerance (3°) beyond its range. "Gait measures": the measured
measures with at least 4 steps in a band that have at least 90 % of their steps inside the published range; this baseline tally includes
step rate and length for reference, while SC-003 excludes them because their timing and placement come from the video. Arm swing is
judged separately by SC-005. "Rules before 027": how many of
the 14 older rules of the motion check report anything.

| Scene | Player-frames | Beyond a range | Largest | Most frequent | Crouched (moving) | Gait measures with 90 % inside | Arms opposite | Rules before 027 broken |
|---|---|---|---|---|---|---|---|---|
| nah-ki | 5000 | 8.8% | 32.4° | ankle.footTurnIn.l, ankle.footTurnIn.r | 7.7% | 1 of 21 | 71% of 204 | 0 |
| nah-ki, 023 US2 motion | 5000 | 42.2% | 88.7° | ankle.dorsiflexion.r, ankle.dorsiflexion.l | 18.7% | 3 of 21 | 60% of 334 | 3 |
| nah-foto | 5000 | 9.1% | 37.9° | ankle.footTurnIn.r, ankle.footTurnIn.l | 8.4% | 2 of 21 | 73% of 188 | 0 |
| nah-eigen | 5000 | 9.1% | 37.9° | ankle.footTurnIn.r, ankle.footTurnIn.l | 8.4% | 2 of 21 | 73% of 188 | 0 |
| nah2-ki | 6259 | 53.2% | 94.8° | ankle.dorsiflexion.l, ankle.footTurnIn.r | 12.4% | 5 of 28 | 80% of 257 | 4 |
| nah2-foto | 6279 | 53.1% | 94.8° | ankle.dorsiflexion.l, ankle.footTurnIn.r | 12.2% | 4 of 28 | 79% of 266 | 6 |
| wurf-ki | 4767 | 10.1% | 92.8° | ankle.footTurnIn.r, ankle.footTurnIn.l | 8.2% | 4 of 21 | 73% of 124 | 3 |
| wurf-foto | 4977 | 10.0% | 90.4° | ankle.footTurnIn.r, ankle.footTurnIn.l | 8.0% | 4 of 21 | 72% of 126 | 5 |
| wurf-eigen | 4767 | 10.1% | 90.4° | ankle.footTurnIn.r, ankle.footTurnIn.l | 8.3% | 4 of 21 | 73% of 124 | 3 |
| 705 | 12778 | 41.7% | 136.7° | ankle.dorsiflexion.r, ankle.footTurnIn.l | 5.1% | 4 of 28 | 84% of 894 | 4 |
| 705-eigen | 13470 | 42.3% | 94.8° | ankle.dorsiflexion.r, ankle.footTurnIn.l | 5.3% | 4 of 28 | 86% of 855 | 5 |
| 722 | 12500 | 39.8% | 143.3° | ankle.footTurnIn.l, ankle.dorsiflexion.r | 5.4% | 3 of 28 | 86% of 755 | 8 |
| 722-eigen | 13289 | 42.3% | 108.0° | ankle.footTurnIn.l, ankle.dorsiflexion.r | 5.7% | 3 of 28 | 87% of 720 | 4 |
| 4928-eigen | 24018 | 45.7% | 94.9° | ankle.footTurnIn.r, ankle.footTurnIn.l | 6.4% | 3 of 28 | 82% of 1263 | 5 |
| 4928-koerper | 24037 | 44.5% | 95.0° | ankle.footTurnIn.r, ankle.footTurnIn.l | 6.4% | 3 of 28 | 81% of 1222 | 5 |
| 4928-luft | 24037 | 45.6% | 94.9° | ankle.footTurnIn.r, ankle.dorsiflexion.r | 6.3% | 3 of 28 | 82% of 1263 | 5 |

No scene meets SC-001 (at most 0.5 % of player-frames beyond a range), SC-003, SC-004 (at most 5 % crouched) or SC-005 (arms opposite in
90 % of strides).

Per joint, in the scenes built before 018 (nah2, 705, 722, 4928):
- the foot turned in against the knee in 21–30 % of the frames with a bent knee;
- toes pulled up beyond the ankle's range in 9–14 % of the frames per foot;
- the upper arm turned in beyond its range in 4–12 % of the frames per arm.

The upper arm's turn is read from the forearm's direction with the elbow bent at least 20°. Whether the large values (up to 95° beyond)
are real poses or a weakness of the reading on nearly straight elbows is checked in the clips before US2 acts on them.

**SC-002**: on the demo scene, the motion check sees the difference between the 018 motion and the 023 US2 motion:
- player-frames beyond a range: 8.8 % → 42.2 %;
- toes pulled up too far: 1.0–1.5 % → 16.1–16.5 % per foot;
- crouched: 7.7 % → 18.7 % of moving frames.

The 14 older rules report nothing on the 018 motion. On this copy of the 023 US2 motion they report three rules: bone spin, balance, and
body part in body part.

Gait, all real scenes pooled (023 US2 motion excluded): share of steps inside the published range.

| Band | Steps | stanceKnee | landing | pushOff | swingKnee | armSwing | trunkLean | stepRate | stepLength |
|---|---|---|---|---|---|---|---|---|---|
| walk | 4110 | 77% | 8% | 14% | 44% | 82% | 53% | 56% | 39% |
| jog | 2577 | 61% | 99% | 12% | 49% | 80% | 51% | 48% | 42% |
| run | 1738 | 67% | 100% | 2% | 81% | 83% | 59% | 60% | 39% |
| sprint | 345 | 54% | 100% | 0% | 64% | 95% | 83% | 65% | 61% |

What this shows:
- **The feet** fail most:
  - walkers almost never land on the heel (8 %);
  - nobody pushes off over the toe (0–14 %);
  - the foot turns in against the knee, and the toes are pulled up too far.
  The ranges for landing while jogging and running include a flat landing (midfoot strikers), which is why landing passes there.
- **Crouching**: 5–12 % of moving frames have both knees bent beyond the band's limit; the stance knee is in range in 54–77 % of steps.
- **Arms**: opposite to the legs in 71–87 % of strides.
- **Trunk**: leaning as published in about half of the steps.
- **Step rate and length**: in range in 39–65 %. They come from the video's path and the detected touch-downs; FR-009 keeps them.
  Part of the spread is the touch-down detection on one camera.

Measuring a scene takes 1.6–7.9 s (motion check and report section together).

### Faults the owner saw in the clips (T025b)

Looking at the clips on 2026-12-06, the owner saw three faults that no rule caught:
- the legs passing through each other under the 023 US2 motion;
- under the 018 motion, a forearm vanishing in the belly (own-5 at 3.1 s);
- players that seem to float.

The three new rules (FR-017, `tools/visible_faults.py`) give these shares of player-frames:

| Scene | Legs crossed | Arm in shirt | Gliding |
|---|---|---|---|
| nah-ki | 0.6% | 17.8% | 78.3% |
| nah-ki, 023 US2 motion | 9.2% | 15.6% | 78.2% |
| nah-foto | 0.9% | 18.6% | 77.7% |
| nah-eigen | 0.9% | 18.6% | 77.7% |
| nah2-ki | 3.4% | 7.8% | 47.4% |
| nah2-foto | 3.3% | 7.4% | 47.9% |
| wurf-ki | 0.8% | 16.2% | 68.0% |
| wurf-foto | 0.8% | 16.2% | 64.7% |
| wurf-eigen | 0.9% | 15.2% | 68.0% |
| 705 | 4.3% | 5.7% | 74.4% |
| 705-eigen | 3.6% | 5.8% | 71.5% |
| 722 | 3.9% | 5.2% | 68.0% |
| 722-eigen | 3.8% | 5.3% | 66.5% |
| 4928-eigen | 4.0% | 7.5% | 60.2% |
| 4928-koerper | 4.1% | 8.4% | 60.2% |
| 4928-luft | 4.1% | 7.7% | 60.2% |

What the rules find:
- **Legs crossed** separates the two demo motions: 0.6 % under 018 and 9.2 % under 023 US2.
- **Arm in shirt** finds own-5 at 3.0–3.3 s, the frames the owner saw, and opponent-1007 at 0.4 s, whose forearms go into the shirt at the
  sides; both were checked in the viewer. The 026 rule measures against the bare body with 1 cm tolerance, and the arms there touch the
  body by 0.4 cm. The shirt lies 2.3 cm over the skin, so the arms disappear in it. Most findings are forearm against waist (726 of 888
  on the demo), 1.5–2.8 cm deep.
- **Gliding** is the largest fault. The standing feet slip 0.3–0.7 m/s against the 023 target of 0.05 m/s, and walkers' feet stand far
  less often than the 60 % people do (own-5: 25 %). The feet slide over the grass instead of carrying the body; this is the floating the
  owner sees. US2 (feet by step phase) and US3 (standing feet hold their place) address it.

### Owner clips (T024a)

Thirteen clips of the compare page (current motion solid, the previous motion as a ghost, slow motion at 0.25×, one 3D view with the
original video below; the page has no camera choice yet), local under `data/work/natural-body/us1/` (they show minors). The cases come from the measurement: per scene, the worst frame
and the most typical frame (the player with the most frames beyond the range, at the median excess) of each frequent finding.

| Clip | Scene and motion | Player, seconds | What the measurement says |
|---|---|---|---|
| 01 | demo, 023 US2 (ghost: 018) | own-5, 2.8–5.2 | toes pulled up 57° beyond the range (right foot, the worst of the motion) |
| 02 | demo, 023 US2 (ghost: 018) | opponent-7, 0–2.4 | toes up 18–19° beyond in 73–88 frames per foot; arms in step with the legs |
| 03 | demo, 023 US2 (ghost: 018) | own-6, 1.3–3.7 | a typical running step |
| 04 | demo, 018 (current) | opponent-15, 0–1.6 | toes up 21–26° beyond, the worst of the current motion |
| 05 | demo, 018 (current) | opponent-1011, 5.7–8.1 | upper arm turned in 28° beyond |
| 06 | nah2-ki | own-1012, 8.7–11.0 | foot turned in 78° beyond against the knee, in the first frame the player appears |
| 07 | nah2-ki | opponent-66, 9.2–11.6 | foot turned in 18° and toes up 13° beyond (typical: 94 and 134 frames) |
| 08 | nah2-ki | own-1009, 0.7–3.4 | upper arm turned in 88–95° beyond (forearm pointing back) |
| 09 | 705 | own-12, 9.3–11.8 | foot turned in 137° and toes up 46–53° beyond |
| 10 | 705 | opponent-42, 13.9–16.3 | upper arm turned in 49° beyond (typical: 63 frames) |
| 11 | 722 | opponent-11, 21.6–24.3 | foot turned in 76–143° beyond |
| 12 | 4928-luft | own-1009, 31.0–33.4 | crouched for 32 frames while moving, the longest run |
| 13 | 4928-luft | own-1005, 2.5–4.9 | upper arm turned in 63° beyond (typical: 172 frames) |

The upper arm's inward turn (open point before US2): in nah2-ki and 705, 0.6–1.8 % of the readable arm frames show a turn of more than
150° (the forearm points backwards with the elbow bent), which no arm can do; a further 6–19 % turn in more than the typical 70° (the
range ends at 85°), mostly with the forearm across the body. Clips 05, 08, 10 and 13 show both kinds; the owner's verdict decides whether the second kind stays
a violation or the range is wrong for arms in front of the body.

## Joint ranges (US2)

Measured on 2026-12-06 on the demo scene only, as a candidate copy (`web/data/veo-szene-nah-ki-us2`, motion and meta copied, the
rest linked; the demo itself is unchanged). To tell the change of US2 from the drift of the pipeline since the demo was built (its motion
is afb008f), a control copy was rebuilt with the code of `main` (bbca8ff) from the same arguments (`web/data/veo-szene-nah-ki-main`).

| Measure | Demo (afb008f) | Control (main) | US2 |
|---|---|---|---|
| Joint range: player-frames beyond the table | 8.8 % | 9.4 % | 0.4 % |
| Joint range: largest excess | 32° | 86° | 16° |
| Legs crossed | 0.6 % | 0.6 % | 0.1 % |
| Arm in shirt | 17.8 % | 24.6 % | 0.0 % |
| Gliding (player-frames) | 78.3 % | 78.2 % | 78.2 % |
| Crouch (player-frames) | 300 | 299 | 373 |
| Gait range (player-frames) | 3088 | 3108 | 3506 |
| Older 14 rules broken | none | none | Balance 1 frame (0.30, at the limit), Body part in body part 1 frame (1.0 cm, at the tolerance) |
| Standing feet slip, ankle (023 measure) | – | 0.15 m/s | 0.88 m/s |
| Slip of the touching foot point (heel or toe below 2 cm, moving): median, share above 0.3 m/s | 1.12 m/s, 80 % | 1.12 m/s, 79 % | 1.13 m/s, 76 % |

Reading:
- The table holds: what is left beyond it (20 player-frames) comes from the 026 correction at the end of the build, which works with
  differences and can push a pose back out (a foot turned in by 16° for 4 frames of opponent-1008, a knee overstretched by 5° for 6
  frames of opponent-1002).
- Arms no longer disappear in the shirt: the 026 correction keeps forearms and hands the garment's distance from the trunk
  (`body_model.dressed`).
- Gliding is unchanged: the foot point on the grass slides about 1.1 m/s in all three motions. The 023 measure watches the ankle, which
  barely moved in the old motion while heel and toe turned under it; now the foot turns about heel and toe, the ankle moves with it and
  the measure rises sixfold without the visible slide changing. The slide itself is US3.
- Crouching rose by a quarter: the push-off lifts the heel about the toe, the ankle rises by up to 10 cm, and the hip, whose height
  comes from the video, does not rise with it, so the knee bends (isolated on the control motion: 654 → 770 frames with both knees
  beyond 30°, of them about 80 from the push-off; turning the landing foot about the heel instead of the ankle gave 794). A hip that
  rises with the push-off belongs to the gait (US3).
- Bone spin, neck: the first build broke them (a foot turning 85° in one frame where the reading switched; a head tilted 62°); the foot
  now turns at most 1000°/s and the switch to a read foot is spread over ±3 frames; the head's whole tilt stays below 58°.

Own look at the clip (own-5, 2.8–5.2 s, `data/work/natural-body/us2/01-demo-own-5.mp4`): no folded toes, feet along the running
direction, the rear heel rises a little at push-off; forearms beside or slightly in front of the trunk, none in the shirt; no crossing;
the gait still looks stiff (legs often nearly straight), and the slide does not show in stills but is in the numbers above.

## Gait (US3)

## Viewer (US4)
