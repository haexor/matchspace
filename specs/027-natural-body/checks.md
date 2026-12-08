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
| wurf-eigen | `- $W/camera.json - $R/wurf_906.mp4 942 $W/wurf/wurf.det.json web/data/veo-2026-11-01 OUT` | reconstructed from local source and detection files | rebuilt with `--match-tracks` |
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

Measured on 2026-12-07 with the code of 676b1dc on candidate copies (`web/data/veo-szene-<scene>-us3`, made from the US2 candidates and
rebuilt with `tools/motion_update.py` from the run arguments above), against the US2 candidates (b008a45). Shares are of player-frames;
crouch counts moving player-frames with both knees beyond the band's limit (walking 30°, faster 55°).

Contact slip is new (`gait_measure.contactSlip`, SC-011): the median speed of a standing foot's lowest point (heel or toe) from one
standing frame to the next while the body moves faster than 1 m/s. It replaces the measures used so far, which counted a swinging toe
near the grass and the speed at which a foot arrives as gliding.

| Scene | Contact slip (m/s) | Joint range beyond | Largest excess | Crouch | Legs crossed | Arm in shirt | SC-003 measures at 90 % | Arms against legs | Step length fits pace |
|---|---|---|---|---|---|---|---|---|---|
| nah-ki (demo) | 0.49 → 0.051 | 0.20 % → 0.70 % | 16° → 22° | 7.7 % → 7.5 % | 0.1 % → 0.4 % | 0.0 % → 0.0 % | 0 → 1 of 21 | 71 % → 73 % | 54 % → 49 % |
| wurf-ki | 0.50 → 0.035 | 0.18 % → 0.54 % | 33° → 27° | 7.2 % → 6.5 % | 0.0 % → 0.0 % | 0.0 % → 0.0 % | 2 → 3 of 21 | 67 % → 77 % | 58 % → 55 % |
| 705 | 0.23 → 0.00 | 0.27 % → 0.55 % | 35° → 49° | 5.8 % → 5.6 % | 0.2 % → 0.2 % | 0.1 % → 0.0 % | 1 → 7 of 28 | 82 % → 90 % | 69 % → 57 % |
| 722 | 0.22 → 0.00 | 0.63 % → 0.72 % | 51° → 68° | 6.0 % → 5.4 % | 0.3 % → 0.3 % | 0.2 % → 0.1 % | 5 → 9 of 28 | 86 % → 89 % | 67 % → 60 % |
| nah2-ki | 0.27 → 0.035 | 0.81 % → 1.29 % | 30° → 37° | 12.7 % → 11.1 % | 0.1 % → 0.3 % | 0.4 % → 0.2 % | 3 → 8 of 28 | 85 % → 92 % | 66 % → 55 % |

Older rules (player-frames, US2 → US3; Speed, Acceleration, Jump and Body turn are the same in both):

| Scene | Knee | Hip | Bone spin | Balance | Body part in body part |
|---|---|---|---|---|---|
| nah-ki | 0 → 0 | 0 → 0 | 0 → 0 | 1 → 7 | 1 → 0 |
| wurf-ki | 0 → 0 | 0 → 0 | 1 → 3 | 38 → 37 | 1 → 2 |
| 705 | 0 → 0 | 3 → 4 | 7 → 21 | 26 → 62 | 25 → 15 |
| 722 | 4 → 3 | 6 → 10 | 2 → 13 | 69 → 88 | 36 → 21 |
| nah2-ki | 0 → 0 | 0 → 0 | 6 → 8 | 39 → 66 | 43 → 52 |

Gait measures on 705 (share of steps inside the published range, US2 → US3, median in brackets): swing knee walking 50 % → 53 %, jogging
43 % → 80 %, running 75 % → 95 %; arms against the legs walking 83 % → 89 %, running 82 % → 95 %; trunk lean jogging 53 % → 69 %,
running 51 % → 74 %; landing angle running 87 % → 97 %; push-off angle stays near 0° in all bands (3–24 % inside, 3–21 % under US2); landing angle walking 81 % → 76 %;
foot along the leg walking 81 % → 67 %.

Build time with `motion_update` (US2 → US3, seconds): nah-ki 274 → 276, wurf-ki 277 → 284, 705 277 → 283, 722 206 → 222, nah2-ki
139 → 137 (SC-010 holds).

Fidelity against the video (SC-006, `fidelity_report.py`, US2 → US3, mean over the measured players): nah-ki position 0.514 →
0.508 m (−1.2 %), overlap (IoU) 0.468 → 0.470, colour difference ΔE 17.04 → 17.01; nah-ki holds on all three. 722 position 0.743 →
0.777 m (+4.6 %), IoU 0.513 → 0.498 (−2.8 %), ΔE 15.43 → 15.57 (+0.9 %): position and IoU are worse than the 2 % of SC-006, both
inside the report's own noise tolerance (position 0.048 m, IoU 0.020). The position moves almost only along the camera's viewing ray
(along 0.730 → 0.764 m, across 0.088 → 0.086 m), single players by up to ±0.4 m in both directions: the report reads depth from the
lowest point of the silhouette, and the changed feet and legs move that point. SC-006 holds on nah-ki and is not met strictly on 722.
The other three scenes were not measured (20–28 minutes per scene).

How the gliding was found (705, per stage and stance position):
- The ankle of a standing foot held still in mid-stance, but the foot turned about the ankle at landing and push-off, so heel and toe
  slid; the foot now rolls about the heel at landing and about the toe at push-off, the pivot fixed over the phase, the leg following as
  far as it reaches.
- tracks.bin stores the ground position to 1 cm, the joints were stored relative to the unrounded position: every joint shook by up to
  5 mm from frame to frame, a standing foot seemed to slide about 0.13 m/s. The joints are now stored relative to the rounded position.
- A stance carried on the toes (ankle low, foot going back against the body) was not counted as a stance, so those feet were not held.
- Two side effects were found by building variants (705: A = gait shaping only, B = A with held feet, C = everything): raising the
  swinging foot over the other foot in a running flight bent both knees (crouch 4.9 % → 18 %), and holding a standing foot's heading
  over the whole contact turned feet in by up to 86° when the body turned on it. A swinging foot is now raised only over a foot that
  is down, and a held heading stays within 15° of the leg's.

Reading:
- SC-011: standing feet no longer slide; the median is at or below 0.05 m/s in every scene (nah-ki 0.051, at the target). Legs cross in
  at most 0.4 % and arms are in the shirt in at most 0.2 % of player-frames.
- SC-001 is not met: 0.5–1.3 % of player-frames beyond a range, 22–68° deep, nearly all `ankle.footTurnIn` (the foot turned in
  against the knee's bending plane). The plane is poorly defined while the knee is nearly straight; the gait shaping alone (variant A)
  already had such feet 32° deep. A held heading closer to the leg's than 15° lets the foot follow a knee plane the video reads
  unsteadily (8° still turned it). Open.
- SC-004 is not met: crouch 5.4–11.1 % against at most 5 %, about as under US2 (5.8–12.7 %); walking players crouch more than running
  ones. Open.
- SC-003 is not met: 1–9 measures of 21–28 reach 90 % (US2 0–5). Push-off stays near 0° in every band: the heel does not rise at
  toe-off as far as the published range (10–25°); the foot rolls only as far as the leg reaches. Open.
- SC-005: the arms swing against the legs in 73–92 % of strides (US2 67–86 %); 90 % on 705 and nah2-ki.
- SC-006 holds on nah-ki (all three measures equal or better) and is not met strictly on 722 (position +4.6 %, IoU −2.8 %, inside
  the report's noise tolerance, along the viewing ray).
- Step length fits the pace less often (49–60 % against 54–69 %): the footprints are now held over the whole contact, so the measure
  sees the held places. FR-009 keeps step timing and placement as the video shows; this is reported, not part of SC-003.
- Balance rose: it counts a foot as standing only while its ankle is below 13 cm, and a foot rolling over its toes lifts the ankle
  higher (as noted under US2).
- Bone spin rose (705: 7 → 21, 722: 2 → 13 frames): mostly the left shin, which turns in one frame from pointing forward at the end of
  a swing to bent back at landing (705: 9 frames, 722: 6), and the right forearm on 705 (2 → 7). The left shin's turn is already there
  with the gait shaping alone (variant A: 6 frames), only on the left side; open.
- SC-007 (026 overlap): better on 705 (25 → 15), 722 (36 → 21) and nah-ki (1 → 0), worse on wurf-ki (1 → 2) and nah2-ki (43 → 52).

### Seen from above (T045a)

The owner, looking at PR #83: the legs move unnaturally seen from above. The shaping above set only how far a knee bends; the plane it
bends in, the thigh's sideways angle and the foot's direction still came from keypoints read at 60–200 px body height. Found and
changed (code a458abd; 705 and nah-ki were built from the same code before its commit):

- A moving thigh stays within 10° of the hips' forward plane and the knee bends in that plane (step width 0.05–0.15 m), weighted by
  the missing detail like the other shaping (`gait_shape.leg_plane`).
- A jogging or faster body faces within 20° of its path (`gait_shape.face_travel`). Walking stays as read: walking sideways or
  backwards to watch the ball is normal.
- The foot pointed along the thigh's part normal to the shank. With a running shank level behind the thigh that part turns vertical,
  and beyond about 120° of knee bend it points backwards: on 705 the swinging foot turned faster than 500°/s in 42–45 % of frames with
  the knee bent beyond 90°. It now points across the knee's hinge axis (1.6 % on the same frames).
- The swinging foot was set square to the shank along the heading's part normal to the shank, which vanishes for the same reason;
  it now stands square to the shank across the heading's level side axis.
- Re-solving a leg (rolling a standing foot) took the knee's sideways turn from the pose as soon as the knee stood 1 cm off the line
  hip–ankle. For a nearly straight knee that turn is noise (nah-ki: more than 30° in 37 % of legs 1–3 cm off the line, 2–4 % from
  6 cm on); it now fades in between 1 and 6 cm.

New rule `Leg sideways` (`tools/visible_faults.py`, nature report): a moving thigh more than 20° out from the hips, or a bent knee
(over 25°) whose hinge turns more than 30° off the trunk's forward plane. Shares of moving player-frames, US2 → US3:

| Scene | Leg sideways | Jogging, facing > 45° off the path | Swinging foot > 45° against the hips (left / right) | Swinging foot turning > 500°/s (left / right) |
|---|---|---|---|---|
| nah-ki (demo) | 5.6 % → 7.3 % | 8.6 % → 8.4 % | 4.3 / 10.4 % → 0.6 / 0.0 % | 2.7 / 5.0 % → 1.9 / 1.8 % |
| wurf-ki | 7.8 % → 5.9 % | 4.1 % → 3.1 % | 9.2 / 12.8 % → 0.0 / 0.3 % | 7.1 / 3.9 % → 2.5 / 1.8 % |
| 705 | 13.5 % → 4.3 % | 9.3 % → 4.8 % | 16.3 / 11.3 % → 0.2 / 0.2 % | 9.7 / 8.6 % → 3.0 / 2.1 % |
| 722 | 15.7 % → 5.5 % | 2.6 % → 1.5 % | 15.0 / 11.4 % → 0.4 / 0.6 % | 8.6 / 10.6 % → 2.1 / 1.5 % |
| nah2-ki | 20.0 % → 8.6 % | 5.0 % → 5.3 % | 21.5 / 28.1 % → 0.2 / 0.2 % | 15.6 / 20.8 % → 3.6 / 2.8 % |

The measures above against the US3 state of 676b1dc (US2 → 676b1dc → a458abd):

| Scene | Contact slip (m/s) | Joint range beyond | Largest excess | Crouch | Legs crossed | SC-003 measures at 90 % | Arms against legs |
|---|---|---|---|---|---|---|---|
| nah-ki (demo) | 0.49 → 0.051 → 0.019 | 0.20 → 0.70 → 0.84 % | 16° → 22° → 14° | 7.7 → 7.5 → 7.7 % | 0.1 → 0.4 → 0.4 % | 0 → 1 → 3 of 21 | 71 → 73 → 75 % |
| wurf-ki | 0.50 → 0.035 → 0.00 | 0.18 → 0.54 → 0.10 % | 33° → 27° → 24° | 7.2 → 6.5 → 6.4 % | 0.0 → 0.0 → 0.0 % | 2 → 3 → 4 of 21 | 67 → 77 → 78 % |
| 705 | 0.23 → 0.00 → 0.00 | 0.27 → 0.55 → 0.19 % | 35° → 49° → 20° | 5.8 → 5.6 → 5.3 % | 0.2 → 0.2 → 0.2 % | 1 → 7 → 10 of 28 | 82 → 90 → 89 % |
| 722 | 0.22 → 0.00 → 0.00 | 0.63 → 0.72 → 0.43 % | 51° → 68° → 69° | 6.0 → 5.4 → 5.0 % | 0.3 → 0.3 → 0.4 % | 5 → 9 → 10 of 28 | 86 → 89 → 88 % |
| nah2-ki | 0.27 → 0.035 → 0.00 | 0.81 → 1.29 → 0.68 % | 30° → 37° → 34° | 12.7 → 11.1 → 11.3 % | 0.1 → 0.3 → 0.2 % | 3 → 8 → 7 of 28 | 85 → 92 → 89 % |

Older rules (player-frames, US2 → 676b1dc → a458abd):

| Scene | Knee | Hip | Bone spin | Balance | Body part in body part |
|---|---|---|---|---|---|
| nah-ki | 0 → 0 → 0 | 0 → 0 → 0 | 0 → 0 → 0 | 1 → 7 → 8 | 1 → 0 → 1 |
| wurf-ki | 0 → 0 → 0 | 0 → 0 → 0 | 1 → 3 → 3 | 38 → 37 → 28 | 1 → 2 → 2 |
| 705 | 0 → 0 → 0 | 3 → 4 → 0 | 7 → 21 → 21 | 26 → 62 → 26 | 25 → 15 → 4 |
| 722 | 4 → 3 → 3 | 6 → 10 → 9 | 2 → 13 → 15 | 69 → 88 → 87 | 36 → 21 → 15 |
| nah2-ki | 0 → 0 → 0 | 0 → 0 → 0 | 6 → 8 → 7 | 39 → 66 → 59 | 43 → 52 → 27 |

Reading:
- Legs stand sideways about a third as often as under US2 on 705, 722 and nah2-ki (the scenes with small players). On nah-ki, where
  the players are large and the shaping weight is low, it rose from 5.6 % to 7.3 %: mostly the right thigh standing out (1.5 → 2.7 %),
  where a held standing foot keeps its place while the body moves on. Open.
- The swinging foot no longer turns crosswise: more than 45° against the hips in at most 0.6 % of swinging frames (US2 4–28 %).
- Running bodies face their path more often on 705, 722 and wurf-ki; nah-ki and nah2-ki hardly change (high detail, so low weight).
- SC-007 (026 overlap) is now better than US2 on 705 (25 → 4), 722 (36 → 15) and nah2-ki (43 → 27), equal on nah-ki (1 → 1) and one
  frame worse on wurf-ki (1 → 2). Balance is back at the US2 level on 705 and wurf-ki.
- SC-006 (fidelity, US2 → 676b1dc → a458abd): nah-ki position 0.514 → 0.508 → 0.506 m, IoU 0.468 → 0.470 → 0.471, ΔE 17.04 →
  17.01 → 16.87: holds. 722 position 0.743 → 0.777 → 0.809 m (+8.8 % against US2, beyond the report's noise tolerance of 0.048 m),
  IoU 0.513 → 0.498 → 0.493 (−3.9 %), ΔE 15.43 → 15.57 → 15.11: not met. The shift is along the viewing ray (along 0.730 → 0.790 m,
  across 0.088 → 0.102 m) and one-sided: 15 of the 47 measured players are more than 0.1 m farther away, 2 nearer. The bodies are not
  lifted (722 jogging: pelvis median 0.739 → 0.737 m): the report reads depth from the silhouette's lowest pixel, and the feet now
  sit differently in the silhouette than in the video. The owner accepted 722 as it is (2026-12-07, "722 ist ok soweit").
- Not changed: bone spin (705: 21, mostly the left shin at landing, see above) and crouch (SC-004). SC-001 is still not met: 0.10–0.84 %
  of player-frames beyond a range; on nah-ki 26 frames of an overstretched right knee (mostly one player, up to 7°) and 14 of a foot
  turned in (up to 14°).

### Owner clips (T044)

Under `data/work/natural-body/us3/` (local, they show minors), comparison page at quarter speed, ghost = US2 motion, the same players and
ranges as the US2 clips:

| Clip | Scene | Player | Range (s) | What it shows |
|---|---|---|---|---|
| 02-demo-own-5 | nah-ki | own-5 | 2.8–5.2 | walking, trotting |
| 03-demo-opponent-7 | nah-ki | opponent-7 | 0–2.4 | running |
| 04-demo-own-6 | nah-ki | own-6 | 1.3–3.7 | running |
| 05-demo-opponent-15 | nah-ki | opponent-15 | 0–1.6 | turning and sprinting off |
| 06-demo-opponent-1011 | nah-ki | opponent-1011 | 5.7–8.1 | arm swing |
| 08-nah2-opponent-66 | nah2-ki | opponent-66 | 9.2–11.6 | foot turned in under US1 |
| 09-nah2-own-1009 | nah2-ki | own-1009 | 0.7–3.4 | arm turn under US1 |
| 10-705-own-12 | 705 | own-12 | 9.3–11.8 | foot turned in under US1 |
| 11-705-opponent-42 | 705 | opponent-42 | 13.9–16.3 | the test case: "ein Zombie" under US2 |
| 12-722-opponent-11 | 722 | opponent-11 | 21.6–24.3 | standing bent over, hands on the knees |

Own look (legs and feet cropped, 3 frames per second of the clip):
- Clip 11: the legs jog now. The swinging leg folds up behind and comes through with the knee bent, the standing foot lands flat on
  the grass and pushes off over the ball of the foot; the ghost (US2) runs on nearly straight legs. The trunk leans a little forward
  (the ghost leans back), the head is lowered a little. Elbows are bent about 90° and swing against the legs, but both forearms are
  often in front of the belly with the hands open and the palms up; the hand is US4 (`hand-pose.ts`, palm towards the thigh).
- Clip 02: knees bend in the swing, the standing feet are flat or on the ball and point along the walk, the arms swing little.
- Clip 05: the turn and the sprint off with the trunk far forward and the rear leg long behind, close to a lunge.
- Clip 12: no gait; the feet stand side by side, the knees close together.
- No folded toes and no legs through each other in these clips; the slide does not show in stills, it is in the numbers above.

## Viewer (US4)

Measured on the five US3 scenes with the figure check (`tools/viewer_shot.py --penetration --step 2`), the same scene data in both
columns: "before" is main with only the two new measures added (`arm-trunk.ts`, `joint-range-check.ts`), "after" is US4. A figure-frame
counts when a forearm or hand vertex lies more than 5 mm inside the rest-pose profile of shirt, shorts and trunk skin (arm in the
trunk), or when one joint is more than 3° beyond the table (joint range).

| Scene | Figure frames | Arm in the trunk before → after | Deepest before → after | Joint range before → after |
|---|---|---|---|---|
| 705 | 6573 | 68.3 % → 2.0 % | 10.1 → 5.2 cm | 0.2 % → 0.2 % |
| 722 | 6260 | 69.6 % → 3.0 % | 15.6 → 4.3 cm | 0.5 % → 0.4 % |
| nah-ki | 2500 | 54.5 % → 5.9 % | 11.5 → 4.3 cm | 0.8 % → 0.8 % |
| nah2-ki | 3150 | 54.5 % → 10.0 % | 13.6 → 4.3 cm | 0.9 % → 0.6 % |
| wurf-ki | 2499 | 52.1 % → 4.8 % | 8.6 → 5.5 cm | 0.1 % → 0.1 % |

- Cause of the arms in the trunk: the 026 body model's trunk is a capsule fitted to the skin; the shirt is wider. The scene data keeps
  the arms out of the capsule, the drawn forearm still lies in the shirt. The pose driver now turns the whole arm about the shoulder
  toward a 2 mm gap between forearm and hand surfaces and the drawn trunk (`trunk-clearance.ts`), with at most five turns per arm and frame
  and 0.8 rad total; it also drops a forearm bend behind the upper arm's line (`straightElbow`).
- What stays: mostly hands, 2–5 cm deep, at the hip or the belly. The largest case is nah2-ki own-1003 (75 % of its frames), standing
  with the hands on the hips: a real touch, the drawn fingers press into the shorts.
- A first run put frame 0 among the deepest frames of 12 of the 20 figures on nah-ki (opponent-7: 9.8 cm, not inside before). The
  clearance read the body's `bindMatrixInverse`, which three refreshes in `updateMatrixWorld` but not in `updateWorldMatrix` (what the
  pose driver calls): it measured the trunk where the figure was last drawn, on frame 0 where it stood before it was placed. `restMaps`
  now takes it as the renderer will. With the fix (the table above) frame 0 is among the deepest of 3 figures and no deeper than others;
  without it the shares were 2.2, 3.0, 6.2, 10.3 and 5.4 %.
- SC-008 (the viewer figure's own angles within range): before, the figure's forearm turn went beyond the table on four scenes (up to
  85° supination on nah2-ki, 59° pronation on 722) and the elbow bent behind the upper arm by up to 4°; after, none of the figure's own
  angles (elbow extension, forearm turn, wrist) is among the five largest violations of any figure. The remaining violations come from
  the scene data and are the same before and after: feet turned in (up to 34° on nah2-ki), a foot turned out (69° on 722, one frame),
  an overstretched knee (up to 16°) and hip rotation (one frame on 722); that is SC-001, still open from US2 and US3. The share 0 of
  SC-008 is therefore not met by the figure check as a whole.
- Frame time (`--frame-time --headed --prime --no-vsync --windows 5`, outside the devShell, NVIDIA RTX A2000 Laptop, two runs each,
  main against US4): 722 11.0 / 11.8 ms against 10.9 / 11.2 ms; nah-ki 11.5 / 12.4 ms against 11.9 / 13.2 ms. The difference lies
  within the spread of two runs of the same build (up to 0.9 ms); the clearance costs at most about 0.6 ms on nah-ki. These runs used
  the US4 build before the `bindMatrixInverse` fix (one more matrix inverse per figure and frame). After the fix, three runs each at
  load average 3.5–4.6 (5 of 12 runs ended without a reading): 722 10.9 ms (main) against 10.8 / 10.8 ms; nah-ki 11.8 / 11.8 /
  12.4 ms against 11.3 ms. These post-fix runs are too noisy to establish a reliable comparison.
- Frame time under load (T052, 08.12.; the owner: the machine will not get quieter): the build before US4 (9218100) against main
  after the merges (with the review fixes), same flags, the same rebuilt scene data, six pairs per scene, alternating ABBA so that the
  changing load (average 4.4–13.9 during the runs) falls on both; every run gave a reading.

  | Scene | Before US4, median | Main, median | Main − before, per pair | Median of the differences |
  |---|---|---|---|---|
  | 722 | 10.9 ms | 11.5 ms | +0.1, +0.3, +1.7, +6.7, 0.0, 0.0 | +0.2 ms |
  | nah-ki | 11.9 ms | 12.4 ms | +0.2, +2.0, +4.9, +0.7, +0.4, +0.6 | +0.65 ms |

  The large differences come from the two pairs at the highest load (pairs 2 and 3, load 8–14); in the four calmer pairs US4 costs
  0–0.3 ms on 722 and 0.2–0.7 ms on nah-ki, as before the bindMatrixInverse fix. The medians of main stay above 80 fps (87 and 81 fps).
- Tests: `vitest run` 551 passed, `vue-tsc` and `eslint` clean, Python 1704 passed, code checks pass.

### Owner clips (T053)

Under `data/work/natural-body/us4/` (local, they show minors). `clips/`: the comparison page at quarter speed without the ghost, the
main build on the left, US4 on the right (`clips/parts/` holds both halves). `stills/`: the match viewer's follow camera at the frame
where an arm was deepest in the trunk before, main on the left, US4 on the right.

| Clip | Scene | Player | Range (s) | What it shows |
|---|---|---|---|---|
| 01-705-opponent-42 | 705 | opponent-42 | 13.9–16.3 | jogging, the "Zombie" test case of US2 (forearm 84 % of frames in the trunk before) |
| 02-demo-opponent-1011 | nah-ki | opponent-1011 | 5.7–8.1 | walking, arm swing |
| 03-nah2-own-1009 | nah2-ki | own-1009 | 0.7–3.4 | walking, arm turn |
| 04-nah2-own-1003 | nah2-ki | own-1003 | 0.6–3.0 | standing with the hands on the hips (what stays in the measure) |
| 05-722-opponent-11 | 722 | opponent-11 | 21.6–24.3 | standing bent over, hands on the knees |

Stills: 705 opponent-15 frame 438 and opponent-42 frame 540, 722 opponent-1 frame 442, nah-ki opponent-1008 frame 98, nah2-ki
opponent-1009 frame 104 and opponent-66 frame 136, wurf-ki own-1006 frame 172.

Own look:
- The stills show the change best. On main the near forearm of 705 opponent-15 and opponent-42 and the right hand of 722 opponent-1
  go into the shirt, the near arm of nah2-ki opponent-66 is not seen at all, the forearm of nah2-ki opponent-1009 runs across into the
  chest; on US4 each arm lies outside the shirt and the hand is seen. In the black kit of nah-ki opponent-1008 and from behind (wurf-ki
  own-1006) no difference shows.
- The comparison page looks from the side, where an arm in the trunk hardly shows: in clips 01 and 02 the two sides look nearly alike.
  In clip 03 the far hand of main is open with the palm forwards and up; on US4 it faces the thigh, and the near arm keeps a little gap
  to the shirt.
- Clip 04: the hands rest on the hips with bent fingers on both sides; no hand goes visibly into the shirt.
- Clip 05: on main both hands hold the knees; on US4 one hand at times hangs beside the knee. The relaxed palm (to the body's middle)
  replaces the forearm's turn that main copied, which here happened to put the palm on the knee: the data has no hand points, and a
  hand that holds or leans on something has no pose of its own yet.

## Rebuild of the real scenes (T054)

On 2026-12-08 every real scene in the run argument table got the merged motion. The first 16 scenes were rebuilt one run at a time (code
of main b2710c4 plus the pairing below, motion version 6301938): nah-ki, nah-foto, nah-eigen, nah-ki-body, nah2-ki, nah2-foto,
wurf-ki, wurf-foto, 705, 705-eigen, 722, 722-eigen, 4928-eigen, 4928-koerper and 4928-luft. `wurf-eigen` was rebuilt separately
from its local source and detection files at second 942 with `--match-tracks` (motion version 4a438b5-dirty). Each rebuilt scene's motion before 027 is in its `motion.previous/`
(nah-ki: the 018 motion; nah-ki-body: the 023-steps motion it carried, now replaced as T054 asks). The demo scene shows only merged
motion (FR-015). One pipeline run took 163–894 s while other work loaded the machine (load average 6–13), so SC-010 is not measured here.

Two gaps from US2 resolved:
- The "players without poses" of wurf-ki (opponent-1011, -1012) and nah2-ki (own-1011, -1012) were not a fault. The gap closing
  (`tools/scene_fill.py`) joins fragments of one person, which the older builds of these scenes did not: opponent-1011 and -1012 ran
  1.6–1.7 m beside opponent-1010 (one player detected twice), own-1011 filled a gap of own-1001 (0.8 m apart) and own-1012 one of
  own-1002 (0.3 m). The absorbed entities keep no positions and the viewer hides them; before, these players flickered between two ids.
- 4928-eigen, -koerper and -luft were built before the pipeline read the shirt numbers it reads now, so a rebuild gives other ids
  (`opponent-66` for `opponent-1003`, `opponent-24` for `opponent-1002`, …) and `motion_update` refused it. `--match-tracks`
  (`tools/entity_align.py`) pairs player tracks by position (median distance at most 5 cm over at least 90 % of the scene player's
  frames); the ball is paired with the first rebuilt ball track having any overlapping frame, regardless of distance. It writes the
  motion under the scene's ids and order, so looks and kits stay with their players. Where the
  rebuild joined fragments the scene kept apart (4928: own-1003 into own-1013, opponent-1001 into opponent-1011, …) the track takes the
  id of the longest fragment and the others stay empty; scene tracks shorter than the gap closing keeps (20 % of the scene) may have no
  partner (removed as noise). Any other unpaired track refuses the rebuild. For the scenes with unchanged ids the same ids are the same
  players: no track moved more than 0.37 m against its previous one, apart from the joined fragments.

Motion report (`tools/motion_report.py --previous`), before 027 → merged. nah-foto, nah-eigen, nah2-foto, wurf-foto, 4928-eigen and
4928-koerper share their run's motion with a scene of the table and give the same numbers after, within 0.02 points (their previous
motions differ slightly); 705-eigen and 722-eigen are runs of their own.

| Scene | Beyond a range | Largest excess | Arm in shirt | Legs crossed | Leg sideways | Contact slip (m/s) | Crouch | SC-003 measures at 90 % | Arms against legs |
|---|---|---|---|---|---|---|---|---|---|
| nah-ki (demo, before = 018) | 8.96 % → 0.48 % | 32° → 10° | 20.7 % → 0.0 % | 0.7 % → 0.4 % | 4.6 % → 6.9 % | 0.43 → 0.03 | 7.9 % | 2 of 18 | 75 % |
| nah-ki-body (before = 023-steps) | 36.8 % → 0.48 % | 89° → 10° | 20.8 % → 0.0 % | 12.2 % → 0.4 % | 16.4 % → 6.9 % | 0.025 → 0.03 | 7.9 % | 2 of 18 | 75 % |
| nah2-ki | 53.2 % → 1.04 % | 95° → 35° | 7.8 % → 0.2 % | 3.4 % → 0.3 % | 9.5 % → 7.2 % | 0.18 → 0.013 | 12.4 % | 4 of 23 | 86 % |
| wurf-ki | 10.1 % → 0.30 % | 93° → 65° | 16.2 % → 0.0 % | 0.8 % → 0.1 % | 4.8 % → 5.8 % | 0.45 → 0.00 | 6.5 % | 2 of 18 | 76 % |
| 705 | 41.7 % → 0.21 % | 137° → 32° | 5.7 % → 0.0 % | 4.3 % → 0.2 % | 11.5 % → 4.8 % | 0.21 → 0.00 | 5.3 % | 6 of 24 | 89 % |
| 705-eigen | 42.3 % → 0.22 % | 95° → 29° | 5.8 % → 0.1 % | 3.6 % → 0.3 % | 10.9 % → 4.3 % | 0.21 → 0.00 | 5.6 % | 7 of 24 | 88 % |
| 722 | 39.8 % → 0.45 % | 143° → 34° | 5.2 % → 0.1 % | 3.9 % → 0.4 % | 10.1 % → 4.9 % | 0.21 → 0.00 | 5.1 % | 8 of 24 | 88 % |
| 722-eigen | 42.3 % → 0.47 % | 108° → 47° | 5.3 % → 0.1 % | 3.8 % → 0.4 % | 10.8 % → 4.1 % | 0.23 → 0.00 | 5.6 % | 6 of 24 | 90 % |
| 4928-luft | 45.6 % → 0.69 % | 95° → 46° | 7.7 % → 0.1 % | 4.1 % → 0.3 % | 9.8 % → 6.5 % | 0.20 → 0.00 | 7.6 % | 4 of 24 | 85 % |
| wurf-eigen | 10.1 % → 0.30 % | 90° → 65° | 15.3 % → 0.0 % | 0.9 % → 0.1 % | 5.0 % → 5.8 % | 0.45 → 0.00 | 6.5 % | 2 of 18 | 76 % |

- nah2-ki has 65 frames beyond a range now against 43 on its US3 candidate (code a458abd). The review fixes merged with US3 after the
  candidate was built (012c32b: the leg plane's hinge, the swinging foot's fallback, the travel direction) change the legs; the extra
  frames are almost all feet turned in (footTurnIn 35 → 54 frames).
- Still open as after US3: SC-001 holds by share (at most 0.5 %) on all scenes but nah2-ki and 4928, and no scene keeps the largest
  excess within 5°; SC-004 (crouch 5–12 %); SC-003 and SC-005 as before.

Viewer figure check on the rebuilt scenes (`tools/viewer_shot.py --penetration`, viewer built from this branch, default sampling):

| Scene | Arm in trunk | Joint range | Body parts in each other |
|---|---|---|---|
| nah-ki | 2.2 % | 0.7 % | 0.0 % |
| 705 | 0.7 % | 0.3 % | 0.0 % |
| 722 | 1.3 % | 0.6 % | 0.2 % |
| nah2-ki | 5.0 % | 1.0 % | 0.4 % |
| wurf-ki | 1.8 % | 0.1 % | 0.0 % |
| 4928-luft | 4.1 % | 0.8 % | 0.4 % |

Own look at 4928-luft after the renaming (follow camera, 20 s): own-1005 (shirt number 9 in the rebuild) and opponent-1003 (66) stand
in their team's kit, with their scene labels, among complete figures; no figure is missing or doubled.

Tests: Python `unittest discover` passes (with `tests/test_entity_align.py`), code checks pass.

## Camera angles of the compare page (T024a)

The compare page takes `view=front|left|right|back|top` (bar: "Camera"): the camera stands around the figure relative to its direction
of travel from the first to the last frame of the range (at least 1 m), else to where its head looks in the first frame; `free` keeps
the old camera. Clips record each angle with `viewer_shot.py SCENE OUT.mp4 --page compare --query "player=…&from=…&to=…&view=…" --clip`.
Recorded on the NVIDIA GPU (`--headed --prime`, outside the devShell): about 55 s per clip, against 10–15 min with the devShell's software
rendering at load 12–15 (whose clips also carry the "view runs slowly" hint).

Owner clips: four cases × four angles (front, left, back, top), the merged 027 motion solid, the motion before 027 (`motion.previous/`)
as the ghost, quarter speed, local under `data/work/natural-body/angles/` (they show minors; `sheet-*.png` four frames per angle).

| Clip | Scene | Player, seconds | Case | Own look |
|---|---|---|---|---|
| 01 | nah-ki | own-6, 1.3–3.7 | a typical running step (US1 clip 03) | front shows face and chest, back the number 6; accelerating with a forward lean; around 3.3 s the body stands turned against the direction of travel for a moment (below) |
| 02 | 705 | opponent-42, 13.9–16.3 | the owner's "zombie" (US2 clip 11) | a natural jog seen from the left: elbows near 90° swinging in front of the body, heel of the swing leg high behind, stance leg slightly bent, trunk upright; the ghost holds its arms behind the body |
| 03 | nah2-ki | opponent-66, 9.2–11.6 | feet turned in (US1 clip 07) | the angles fit; the player turns in place, so the side views show front and back in turn |
| 04 | 4928-luft | own-1009, 31.0–33.4 | the longest crouch (US1 clip 12) | turning with a deep lunge (one knee near the ground), then bent over with crossing legs |

Body turned against the direction of travel (found with clip 01; local script): in the demo scene, running players (above 2 m/s over
0.4 s) face against their travel (hips' forward direction more than 120° from the travel) in 6 of 1113 player-frames (0.5 %), all
own-6 around 3.3 s; before 027 in 2 of 1112 (0.2 %). Rare, but clearly visible; a case for the follow-up feature.
