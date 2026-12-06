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
reconstructed from the inputs in `$W` and the scene's `meta.source`. `motion_update.py` refuses a rebuild when the entity IDs, entity
order, or frame count differ from the scene (the metadata checked by `motion_update.check_match()`); matching metadata does not establish
that the reconstructed motion is correct. The column "status" records the outcome of the first rebuild.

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

Measured on 2026-12-06 with the code of b008a45 on candidate copies (`web/data/veo-szene-<scene>-us2`: meta, poses, tracks and motion
copied, the rest linked, rebuilt with `tools/motion_update.py` from the run arguments above; the scenes in use are unchanged). Each
candidate is compared with a control copy rebuilt from the same arguments with the code of `main` (bbca8ff,
`web/data/veo-szene-<scene>-main`), so the change of US2 is told apart from the drift of the pipeline since the scenes were built.
`veo-szene-4928-luft` could not be rebuilt: the pipeline now gives other entity ids for its arguments (those of `veo-szene-4928-eigen`)
and `motion_update` refuses to overwrite it, with the code of `main` as with US2; its run arguments need checking (open).

Shares are of player-frames; crouch counts moving player-frames with both knees bent beyond 30°.

| Scene | Joint range beyond the table | Largest excess | Legs crossed | Arm in shirt | Gliding | Crouch |
|---|---|---|---|---|---|---|
| nah-ki (demo) | 9.4 % → 0.20 % | 86° → 16° | 0.6 % → 0.1 % | 24.6 % → 0.0 % | 78.2 % → 78.2 % | 299 → 302 |
| wurf-ki | 12.4 % → 0.18 % | 92° → 33° | 1.1 % → 0.0 % | 22.8 % → 0.0 % | 65.2 % → 65.2 % | 234 → 233 |
| 705 | 35.4 % → 0.27 % | 95° → 35° | 3.5 % → 0.2 % | 11.3 % → 0.1 % | 72.8 % → 72.9 % | 515 → 556 |
| 722 | 40.0 % → 0.63 % | 143° → 51° | 3.9 % → 0.2 % | 12.6 % → 0.2 % | 68.1 % → 68.1 % | 450 → 512 |
| nah2-ki | 54.3 % → 0.81 % | 95° → 30° | 3.1 % → 0.1 % | 14.0 % → 0.4 % | 48.6 % → 48.6 % | 391 → 389 |

Older rules (player-frames, control → US2; Speed, Acceleration, Jump and Body turn are the same in both and come from the positions):

| Scene | Knee | Hip | Bone spin | Balance | Body part in body part |
|---|---|---|---|---|---|
| nah-ki | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 1 | 0 → 1 |
| wurf-ki | 0 → 0 | 0 → 0 | 1 → 1 | 17 → 38 | 2 → 1 |
| 705 | 0 → 0 | 0 → 3 | 1 → 7 | 17 → 26 | 49 → 25 |
| 722 | 1 → 4 | 0 → 6 | 2 → 2 | 59 → 69 | 34 → 36 |
| nah2-ki | 0 → 0 | 0 → 0 | 2 → 6 | 16 → 39 | 61 → 43 |

Build time with `motion_update` (control → US2, seconds; the nah-ki control ran beside another GPU job): nah-ki 453 → 274, wurf-ki
317 → 277, 705 267 → 277, 722 213 → 206, nah2-ki 129 → 139; at most 10 s longer (SC-010 holds).

026 overlap ("Body part in body part", SC-007): better on 705 (49 → 25), nah2-ki (61 → 43) and wurf-ki (2 → 1), worse by one or two
frames on nah-ki (0 → 1, a thigh pair 1.0 cm deep, at the tolerance) and 722 (34 → 36); SC-007 is not met strictly on these two.

Fidelity against the video (SC-006, `fidelity_report.py`, nah-ki against the baseline, 722 against its previous motion; control →
US2, mean over the measured players): nah-ki position 0.554 → 0.514 m, overlap (IoU) 0.467 → 0.468, colour difference ΔE 16.93 →
17.04 (+0.6 %); 722 position 0.742 → 0.743 m (+0.1 %), IoU 0.515 → 0.513 (−0.4 %), ΔE 15.16 → 15.43 (+1.7 %). Both reports name no
measure as worse beyond its tolerance; SC-006 holds. The other three scenes were not measured (the report takes about 20 minutes per
scene).

Slip of the touching foot point (heel or toe below 2 cm while moving, median m/s): nah-ki 1.12 → 1.06, wurf-ki 1.50 → 1.39, 705 0.85
→ 0.72, 722 0.52 → 0.48, nah2-ki 0.72 → 0.60.

Reading:
- The table holds nearly everywhere: from 9–54 % of player-frames beyond a range down to 0.2–0.8 %. The target of SC-001 (at most
  0.5 %, at most 5° beyond) is met in share on three of five scenes and nowhere in depth: what is left (16–51°, a few frames per player)
  comes from the 026 correction at the end of the build, which works with differences and can push a pose back out of a range (in the
  demo a foot turned in by 16° for 4 frames, a knee overstretched by 5° for 6 frames).
- Arms no longer disappear in the shirt (the 026 correction keeps forearms and hands the garment's distance from the trunk,
  `body_model.dressed`), legs no longer cross.
- Gliding is unchanged: the foot point on the grass still slides 0.5–1.4 m/s; it is US3. The 023 measure "standing feet slip" watches
  the ankle, which now turns with the foot about heel and toe, and rises (demo 0.15 → 0.88 m/s) without the visible slide changing.
- Crouch: the push-off first lifted the heel about the toe, the ankle rose and the knee, under a hip whose height comes from the video,
  bent (705: 515 → 1025). The landing foot now turns about the ankle, and a push-off in single support too, with the body set back on the
  ground; crouch is near the control (−2 to +62 frames). A hip that rises with the push-off belongs to the gait (US3).
- Bone spin: the upper arm's turn went to the nearer border of its range, which switched from inward to outward where the read turn
  passed 180° (a forearm read as bent backwards), and the forearm flipped in one frame (705: 13 frames up to 4200°/s). The border is now
  the nearer one along the circle and the elbow straightens deep in the unreachable arc, so both borders meet. Left over against the
  control: 5 forearm frames and 4 foot frames (where a read foot takes over) on all scenes together, about 0.01 % of player-frames.
- Balance rose (109 → 173 frames over the five scenes) because the rule counts a foot as standing only while its ankle is below 13 cm,
  and a foot pushing off over its toes has the ankle higher. Counting the touching heel or toe as the support instead gives 190 frames for
  the control and 182 for US2. The rule is left as it is.
- Hip (0 → 9) and Knee (1 → 4) are single players in 705 and 722: the hip at most 4.6° beyond the old rule (opponent-11), the knee of
  own-15 bent forward by 22° (the old rule allows 15°) for 4 frames.

Own look at the clip (own-5, 2.8–5.2 s, quarter speed, ghost = demo, `data/work/natural-body/us2/02-demo-own-5.mp4`): no folded toes;
feet along the walking direction; the standing foot flat, the swinging foot hangs with the toes a little down, at push-off the rear heel
rises with the toes on the ground; forearms beside the trunk, none in the shirt; no crossing. The gait still looks stiff, legs mostly
near straight, and in stills the slide does not show, but it is in the numbers above.

Players without poses after a rebuild: in wurf-ki (opponent-1011, 13 frames; opponent-1012, 105 frames) and nah2-ki (own-1011, 29
frames; own-1012, 82 frames) the rebuild from the recorded run gives these short tracks no pose at all, with main as well; the viewer
then shows them without a figure. Before rebuilt scenes replace the current ones this has to be found and fixed (like the 4928-luft
run, it is a gap of the recorded run arguments, not of US2).

### Owner clips (T038)

The cases of the US1 clips again, now on the US2 candidates with the previous motion of each scene as the ghost (for the demo: the
current demo), quarter speed, one angle (the page has no camera choice yet), local under `data/work/natural-body/us2/`. Clip 07 of
US1 (nah2-ki own-1012) cannot be shown: the player has no pose after the rebuild (above). 4928-luft is not rebuilt.

| Clip | Scene | Player, seconds | US1 finding | Own look at US2 |
|---|---|---|---|---|
| 02 | demo | own-5, 2.8–5.2 | toes up 57° beyond | feet along the walk, no folded toes; gait stiff |
| 03 | demo | opponent-7, 0–2.4 | toes up 18–19° in 73–88 frames | starts crouched on both knees (as the ghost), then a running stride with the rear foot on its toes |
| 04 | demo | own-6, 1.3–3.7 | a typical running step | push-off over the toes, swing foot toes down, arms swing |
| 05 | demo | opponent-15, 0–1.6 | toes up 21–26° | feet flat or on the toes, one arm raised beside the head while turning |
| 06 | demo | opponent-1011, 5.7–8.1 | upper arm turned in 28° | walking, arms hang and swing a little; legs near straight |
| 08 | nah2-ki | opponent-66, 9.2–11.6 | foot turned in 18°, toes up 13° | feet along the run; ghost shows the turned foot in the first frames |
| 09 | nah2-ki | own-1009, 0.7–3.4 | forearm pointing back (88–95°) | arms beside the trunk, at times held out from the body; head tilted up |
| 10 | 705 | own-12, 9.3–11.8 | foot turned in 137°, toes up 46–53° | feet along the run; very low crouched run, near kneeling, in both motions; the ghost stands a little apart |
| 11 | 705 | opponent-42, 13.9–16.3 | upper arm turned in 49° | arms beside the trunk (ghost: hand behind the back); head tilted up |
| 12 | 722 | opponent-11, 21.6–24.3 | foot turned in 76–143° | bent far forward with the hands at the shins, feet close together along the body |

Owner verdict (06.12.): clip 02 is fine, clip 11 (705 opponent-42) "is a zombie". Measured in its first second (13.9–14.9 s, the
previous motion the same): the player moves at 2.0–2.5 m/s (jogging) while the body faces 55–75° away from the travel, the head is
tilted back 20–35° against the trunk with the ball on the ground 16 m away, the knees bend only 12–45° (a jogging swing knee bends
about 70–90°), and the upper arms stand up to 73° out from the body. From 15.3 s the same player faces the travel, leans 13–18°
forward, the head is level and the swing knee reaches 60–76°: that looks natural. All signs are within the joint ranges; they are the
gait (US3).

How often (moving player-frames at 1.5 m/s or more, US2 candidates): head back more than 20° against the trunk 0.0–3.0 %; stiff legs
(no knee bent more than 45° within 0.3 s either side) 2.8–5.7 %; upper arm more than 60° from hanging 3.6–27.5 % (most in the older
scenes 705, 722, nah2-ki); head back and stiff legs together 0.0–0.6 %, most in 705 opponent-42 and nah2-ki own-1009.

## Gait (US3)

## Viewer (US4)
