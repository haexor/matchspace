# Research: Natural body

Every decision below gives the choice, the reason and the alternatives considered. Literature values carry a mark:
- **[R]**: read in the source itself;
- **[S]**: only seen in a secondary summary of the source;
- **[D]**: derived here from sourced values, with the steps named;
- **[U]**: a common textbook value that could not be traced to a source.

The tasks replace [S] and [U] values with traced ones where they can. Until then a [U] value is never the only reason for a correction: R2
widens such ranges.

## R1: Existing pieces

**Decision**: extend these; build nothing that duplicates them.

| Piece | What it does today | What 027 does with it |
|---|---|---|
| `tools/pose_limits.py` `limit_directions` | hip −30..120° forward and −20..50° out in the trunk's frame, knee ≤ 150° with its plane turned ±35°, upper arm not across the body or high behind the back, elbow cone 150°, shoulder line ±45° turn and ±20° tilt against the hip line, head cone 45° | the hard-coded values are replaced by the table (R2); the foot no longer turns along with the shank as a rigid copy (R6) |
| `pose_limits.directions_from_h36m` | sets the foot level and forward in the world when the body is upright | the foot comes from the step phase instead (R6) |
| `tools/pose_fit.py` `follow_through` | keeps the feet flat | the same rule as R6 for the frames it covers |
| `tools/foot_fit.py` | heel and toe from the video's foot points where no body-model reading exists | kept; a range pass follows it (R7) |
| `tools/foot_planting.py` `contacts` | standing feet per frame | gives the stance for the step phase (R6) |
| `tools/check_motion.py` | 14 rules, 0 broken on the demo scene | a 15th rule "Joint range" (R4) |
| `tools/gait_measure.py`, `motion_report.py` (023 US1) | touch-downs, step length and rate, gait bands walk, jog, sprint | the speed bands of R5; a "Natural gait" section (R5) |
| `tools/collision_solver.py`, `body_collision.py` (026) | overlap correction; its limit step calls `limit_directions` | unchanged code; it gets the table through `limit_directions` |
| `web/app/lib/scene/pose-driver.ts` | feet from heel→toe, hands copy the forearm's turn, head from neck, head and nose | hands from `hand-pose.ts` (R9) |
| `web/app/lib/scene/figure-check.ts` | per-figure rules for the viewer check | a rule `jointRange` (R9) |
| `tools/motion_clips.py` | running patterns from a motion library as the fill-in where the video shows nothing | kept; a point for the owner (R10) |

## R2: Joint range table

**Decision**: one JSON file, `web/app/lib/scene/joint-ranges.json`. Each entry has `max`, the limit the build keeps, and `typical`, the
usual active range, which is reported but not enforced.

How `max` is chosen:
- The published means are passive goniometer values of the general population ([1], [2]). Athletes, kicks, slide tackles and falls go
  beyond them. So `max` is about the mean plus two standard deviations where a deviation is known, and otherwise the youth mean plus about
  10 %.
- The tolerance is 3° for reading noise. An angle counts as a violation only beyond `max` + 3°.
- Where only [U] values exist, `max` is set wider still, and the US1 baseline shows where real players sit.

Youth values (9–19 years, [2]) come first: the players are youths, and their ranges are larger than adults'.

| Joint.direction | typical | max | Basis |
|---|---|---|---|
| ankle.dorsiflexion | 17 | 30 | youth 17.3 / 16.3 [R,2]; running peak about 26 [R,3]; the max covers the running peak and a deep lunge |
| ankle.plantarflexion | 55 | 65 | youth 57.3 / 52.8, age 2–8 up to 67 [R,2] |
| ankle.inversion | 30 | 40 | about 35 [U, AAOS]; widened |
| ankle.eversion | 15 | 25 | about 15 [U, AAOS]; running peak 5–8 [R,3]; widened |
| ankle.footTurnOut | by knee | by knee: 0° → 25, 90° → 45 | tibial torsion about 15 [U], plus the shank's outward turn, which grows with the knee bend: total turn 11 at 5° bend, 20 at 15°, 32 at 90° [S,6]; 35–44 at 70–110° [S,5]; outward about two thirds of the total [S,5] [D] |
| ankle.footTurnIn | by knee | by knee: 0° → 10, 90° → 25 | inward about one third of the total turn, less the torsion [D]; floored at 10 for reading noise |
| knee.flexion | 140 | 155 | youth 142 [R,2], age 2–8 up to 153 [R,2] |
| knee.extension (hyperextension) | 2 | 5 | youth 2.4 / 1.8, age 2–8 up to 5.4 [R,2] |
| hip.flexion (thigh against trunk) | 120 | by knee: 0° → 120, 90° → 150 | hip 135 youth [R,2], pooled mean 132, SD 8.6 [S,2]; the trunk line includes the lower back (R3), lumbar flexion adds about 14 per level [S,9]; a straight leg is held back by the hamstrings, about 80–90 [U], kicks reach about 120 [D] |
| hip.extension (thigh against trunk) | 20 | 35 | youth 20.5 / 18.2 [R,2] plus lumbar extension (R3) [D] |
| hip.abduction | 45 | 65 | footballers 50 ± 7 [S,8] → mean + 2 SD |
| hip.adduction | 20 | 30 | [U]; widened |
| hip.internalRotation | 35 | 50 | footballers 32 ± 8 (hip bent), 38 ± 8 (prone) [S,8] → mean + 2 SD |
| hip.externalRotation | 40 | 55 | footballers 38 ± 8 [S,8] → mean + 2 SD |
| spine.rotation (shoulder line against hip line) | 30 | 45 | thoracic about 45 total [S,10,11], lumbar about 10 [S,10] [D]; the same as today's ±45 |
| spine.lateralBend | 15 | 25 | lumbar about 10 at each upper level [S,9]; today's ±20 tilt widened |
| shoulder.flexion | 170 | 185 | youth 171.8 / 170.9 [R,2]; age 2–8 up to 179 [R,2] |
| shoulder.extension | 60 | 75 | 62 [S,14]; 60 [S,13] |
| shoulder.abduction | 175 | 190 | 184 [S,14]; 180 [S,13] |
| shoulder.horizontalAdduction | 120 | 140 | about 130 [U]; widened |
| shoulder.internalRotation | 70 | 85 | 69 [S,14]; 70 [S,13] |
| shoulder.externalRotation | 90 | 110 | 104 [S,14]; 90 [S,13] |
| elbow.flexion | 148 | 155 | youth 149.7 / 148.3 [R,2] |
| elbow.extension (hyperextension) | 5 | 12 | youth 6.4 / 5.3 [R,2]; pooled mean 3.9, SD 4.7 [S,2] → mean + 2 SD |
| forearm.pronation | 80 | 90 | youth 81.2 / 79.8 [R,2] |
| forearm.supination | 88 | 95 | youth 90.0 / 87.8 [R,2] |
| wrist.flexion | 75 | 85 | 76 [S,14] |
| wrist.extension | 75 | 85 | 75 [S,14] |
| wrist.radialDeviation | 20 | 25 | 22 [S,14] |
| wrist.ulnarDeviation | 35 | 40 | 36 [S,14] |
| neck.flexion | 50 | 65 | 45 [S,13]; 54–69 [U, attributed to 17] |
| neck.extension | 60 | 85 | 45 [S,13]; 73–93 [U, attributed to 17] |
| neck.lateralBend | 40 | 50 | 45 [S,13] |
| neck.rotation | 70 | 85 | 60 [S,13]; young people turn further [S,17] |

Rationale:
- One file for both languages: the viewer imports JSON directly, Python reads it by its path. There are no copies of values in code
  (contract [joint-ranges.md](contracts/joint-ranges.md)).
- `by` makes two ranges depend on the knee: the foot's turn (the shank only turns when the knee is bent) and the hip's flexion (the
  hamstrings hold back a straight leg). It is linear between its points.
- The foot's turn has two entries, `footTurnOut` and `footTurnIn`, because the foot rests turned out (torsion), so the two sides differ.

Alternatives considered:
- **Today's values in code, extended**: the viewer and the checks would need copies; rejected.
- **A full anatomical model (OpenSim)**: needs muscles and bone geometry that the 20 joints do not give, and a new dependency; rejected.
- **The means as limits**: athletes and children would break them in normal play; rejected.

## R3: Angles on the 20 joints

**Decision**: the angles are measured in two body frames.

| Frame | Built from |
|---|---|
| trunk | up = pelvis → neck; left = the hip line square to up; forward = left × up |
| chest | the shoulder line square to the trunk's up; forward = the shoulder line × up |

These are the frames that `limit_directions` uses today.

| Angle | Measured as |
|---|---|
| hip | thigh against the trunk frame: flexion and extension in the sagittal plane, abduction and adduction out of it; rotation = the knee's bending plane against the trunk's sagittal plane, only with the knee bent ≥ 20° |
| knee | flexion = the angle between thigh and shank; hyperextension = the bend pointing forwards |
| ankle | dorsiflexion = 90° minus the angle between the shank (ankle → knee) and the foot (heel → toe); inversion = the roll of the plane heel–ankle–toe about the foot's length, against the knee's bending plane; foot turn = the foot's direction square to the shank, against the knee's bending plane, only with the knee bent ≥ 20° |
| spine | rotation = the shoulder line against the hip line about the trunk's up; lateral bend = their tilt against each other |
| shoulder | upper arm in the chest frame; rotation = the elbow's bending plane, only with the elbow bent ≥ 20° |
| elbow | flexion = the angle between upper arm and forearm; its overstretch is not observable on three points (a bend the wrong way looks like a bend with the upper arm turned), so `elbow.extension` is checked on the viewer's figure only (`scope: viewer`) |
| neck | neck → head against the trunk's up (flexion, extension, lateral bend); rotation = head → nose about neck → head, against the chest's forward |
| forearm, wrist | only on the viewer's figure bones (`scope: viewer`) |

Rationale:
- **The pelvis's own tilt is not observable**: the 20 joints have three nearly collinear points at the pelvis. The hip is therefore
  measured against the trunk line, which includes the lower back, as `limit_leg` does today. The hip's flexion and extension ranges in R2
  include the lumbar share, marked [D].
- For the same reason the spine has no separate flexion and extension entries, only rotation and lateral bend. The contract is changed to
  match.
- Undefined angles are skipped, not counted: a turn has no plane when the joint is straight.

Alternatives considered:
- **A pelvis frame with an assumed tilt**: invents a value the video does not show; rejected.
- **Angles from the body model's own rotations (MHR70)**: these exist only for read frames, not for the running patterns or the fill-ins;
  rejected as the only source. They may serve as a cross-check in US1.

## R4: Motion check rule

**Decision**: three rules in `check_motion.py`, in the existing line format (contract
[naturalness-report.md](contracts/naturalness-report.md)):
- "Joint range", with a listing per joint and direction;
- "Crouch", from the band's crouch limit (R5);
- "Gait range", from the gait measures (R5).

The logic lives in `joint_ranges.py` and `gait_nature.py`; `check_motion.py` (299 lines) only calls them.

Rationale: the rules are what the owner and the PRs already read, and today they report 0 broken on scenes the owner calls unnatural.
FR-006 asks for rules for both the joints and the gait.

Alternatives considered: one rule per joint. That would give fifteen new lines; the listing under one rule shows the same detail.

## R5: Gait naturalness

**Decision**:
- A new module, `gait_nature.py`, measures per step and speed band against published ranges. Four bands: `walk` 1–2 m/s, `jog` 2–3.5,
  `run` 3.5–5.5 and `sprint` from 5.5.
- The 023 bands (walk, jog, sprint) stay in the 023 report as a summary, so the 023 numbers remain comparable.
- A range is the published mean ± 2 SD where an SD is known, else the published range.

| Measure | walk | jog | run | sprint |
|---|---|---|---|---|
| stanceKnee (mid-stance bend) | 0–25: loading 15–20 [S,18] | 25–50: up to about 45 [S,19] | 25–50 [S,19] | 20–45: less than running [S,19] |
| landing (foot against the ground at touch-down; + is toes up) | 5–30 [U]: heel first [S,18] | −10–30 [D]: rearfoot 20.4 ± 4.8, midfoot 1.6 ± 3.1 [S,21]; 61–68 % rearfoot [R,3] | −10–30, as jog | −20–10 [U]: forefoot |
| pushOff (plantarflexion at lift-off) | 10–25 [S,18] | 6–28: 16.6 ± 5.5 [R,3] | 11–32: 20.5–23.2 ± 4.7 [R,3] | 11–32, as run [U] |
| swingKnee (largest swing bend) | 50–70: about 60 [S,18] | 73–114: 93.5 ± 10.4 [R,3] | 87–140: 108.7–119.1 ± 10.7 [R,3] | 105–130 [S,19] |
| armSwing phase against the legs | 180 ± 45 [U]: opposite [S,26] | same | same | same |
| trunkLean (forward) | 0–10: about 6 [S,24] | 5–20: up to about 13 [S,24] | 5–20 [S,24] | 5–25 [U] |
| stepRate (steps per minute) | 90–130 [U] | 150–180: 162 ± 9 [R,3]; youths 161–166 [R,29] | 160–200: 171–183 [R,3] | 200–290 [R,22; S,28] |
| stepLength / body height | 0.35–0.50 [U] | 0.50–0.70: youths 0.58–0.67 [R,29] [D] | 0.65–0.95 [D, from 3] | 0.95–1.25 [D, from 22] |
| crouch: both knees bent beyond | 30 [U: suggestion, R5] | 55 [D: stance peak + 2 SD] | 55 | 55 |

Rationale:
- **Speed bands, not age bands**: gait is set by speed scaled to height, not by age, from age five on [S,31,32]. The young players need
  no separate norms, only the height scaling of step length.
- **Arm swing**: no source gives degrees. The phase (opposite to the legs) is the verdict; the size is only reported.
- **Bands with fewer than 4 steps** print `n/a`; one camera often sees only a few steps per band.

Alternatives considered:
- **Full curves, normalised over the gait cycle, against a reference curve**: they need clean touch-downs on every step, which one camera
  does not give; rejected for now.
- **The 023 bands as they are**: the jump from jog to sprint at 4 m/s hides the run band the published data covers best; rejected.

## R6: The foot from the step phase

**Decision**:
- `foot_pose.py` labels each leg and frame with a step phase (data model): `landing`, `stance`, `pushOff`, `swing` or `none`. It uses the
  stances of `foot_planting.contacts` and the touch-downs of the gait measure.
- It sets the foot's pitch against the shank by phase:

| Phase | Foot |
|---|---|
| landing | toes up, the band's landing angle (R5); in walking the heel touches first |
| stance | flat on the ground |
| pushOff | the heel rises as soon as the ankle would need more dorsiflexion than its range: the foot turns about the toe, so the ankle stays inside its range by construction |
| swing | relaxed: about 10° plantarflexed [S,18], easing from push-off to the next landing |
| none | flat when standing; when lying, within the range from the shank |

- The foot's direction across the ground follows the knee's bending plane, turned out by the resting angle (R2, `footTurnOut` typical).
- Where the body model read the foot clearly (018 trust high), that reading is kept, clamped into the table.

Phase shares:
- In walking, loading takes about the first 17 % of the stance and the heel lifts from about half of the stance [S,18].
- The starting values are 15 % for `landing`. `pushOff` begins when the geometry demands it (above), at the latest in the last 25 %.
- The tasks may tune both on the US1 numbers.

Rationale:
- **Root cause**: the folded feet come from the foot being set in the world, regardless of the shank. A foot set against the shank cannot
  fold.
- **What the video shows**: feet are a few pixels in the video, so the step phase is the most reliable information about them.

Alternatives considered:
- **Only clamping the ankle in the limit pass**: keeps the foot angle possible, but leaves it stiff and pointing forward in the world; it
  is the ankle-only fix the owner rejected.
- **Foot points from the video everywhere**: too noisy at this size; they stay for the frames where they are trusted.

## R7: Where the ranges act in the pose chain

**Decision**, in this order in `scene_poses.py`:

1. The limits as today.
2. Foot planting.
3. `limit_directions` with the whole table (it calls `joint_ranges`).
4. `foot_fit` where it applies.
5. A last foot pass (`foot_pose`): the step phase, then the ankle range.
6. At the end of the build, the 026 overlap correction. Its limit step includes the table through `limit_directions`.

How it acts:
- The projection is continuous: an angle inside its range stays unchanged, and an angle outside lands on the border.
- Where the projection acts, its change is smoothed over ±3 frames, and the result is checked again.
- Jumps are measured as in 026: 99 % of joint changes within 1 cm per frame.

Rationale:
- `limit_directions` is already the final limit pass and the 026 limit step. Putting the table there reaches every path at once.
- The foot pass comes last because `foot_fit` can set feet out of range.

Alternatives considered:
- **A windowed solver over all joints, as in 026**: heavier, and a per-joint clamp plus smoothing should be enough. It stays an option if
  the jump measure fails.
- **The ranges only in the checks**: measures but does not fix; rejected.

## R8: Gait (US3)

**Decision**: the method is chosen after the US1 baseline shows which measures fail. The candidates, ordered by how little they override
the video:

1. **Crouch and stance knee** from the band's range where 018 trust is low (running patterns and fill-ins). Where a reading is trusted, it
   stays.
2. **Arm swing phase** from the legs' phase, for frames without trusted arm readings.
3. **Trunk lean** by speed: it already exists as `max_lean`; only its values are checked against R5.

**After the US1 baseline (2026-12-06, [checks.md](checks.md))**: the feet fail most:
- landing on the heel while walking, in 8 % of steps;
- push-off over the toe, in 0–14 %;
- the foot turned in against the knee and the toes pulled up too far, together the largest share of joint violations.

US2's foot from the step phase (R6) addresses all of these; US3 does not touch the feet. The gait measures left for US3, in order:

1. **Crouch and stance knee**: crouched in 5–12 % of moving frames (SC-004: at most 5 %); the stance knee in range in 54–77 % of steps.
   Candidate 1 is chosen.
2. **Arm swing**: opposite in 71–87 % of strides (SC-005: 90 %). Candidate 2 is chosen.
3. **Trunk lean**: in range in about half the steps. Candidate 3 is chosen; first check whether the spread comes from the lean limits
   (`max_lean`) or from the readings.

Step rate and length (in range in 39–65 %) come from the path and the touch-downs the video shows. FR-009 keeps them, so US3 does not
change them. The tasks first check how much of their spread is the touch-down detection. The numbers are measured again after US2,
because the feet change the touch-downs.

The 023 US2 work (`motion.023-steps/`) is not reused as it is. It made the feet and the crouch worse (spec). Its touch-down detection
remains in the merged 023 US1 measure.

Alternatives considered: fixing gait before measuring it. That would repeat 023 US2, which moved numbers in the wrong direction unseen.

## R9: Viewer

**Decision**:
- `hand-pose.ts` sets the forearm's turn and the wrist. By default the palm faces the thigh and the wrist is straight. The elbow's bend
  and the arm's swing decide the turn, within the table's `forearm` and `wrist` entries.
- Head and feet stay as today, since the scene data is already in range after US2.
- The figure check gets `jointRange`, computed with `joint-angles.ts`.

Rationale:
- The hands copy the forearm today, which turns the palm forwards or backwards with the arm and looks stiff.
- The body model reads hand points (MHR70), but the scene data has no place for them. Adding them changes the format, which waits until a
  second camera shows hands better.

Alternatives considered: hand points in the scene data now. The data is a few pixels per hand from one camera; the cost of a format change
is not yet worth it.

## R10: Running patterns and "information only from the video"

**Decision**:
- The running patterns already in the project (`motion_clips.py`, cycles from a motion library) stay the fill-in where the video shows
  nothing.
- No new recordings and no bought animation are added.
- The table and the gait norms are general human knowledge with sources.

**Point for the owner**: FR-010 says "no motion capture of real people". The running patterns come from motion capture. They have been in
the project since before 018 and set no player's individual movement. They only fill gaps with a generic human cycle, scaled to speed and
the player's steps. The owner decided on 2026-12-06 that they stay.

## R11: Rebuild and clips

**Decision**:
- **Rebuild**: every real scene with `motion_update.py`, with the `veo_scene.py` arguments of the run it came from. The arguments are
  collected first and recorded in `checks.md`. Without them, a scene is rebuilt with the pose step only, or named as left out.
- **Numbers**: before and after, from `motion_report.py --previous`, `check_motion.py` and `fidelity_report.py`.
- **Clips**: `viewer_shot.py --page compare --clip`. Four angles, a quarter speed, the previous motion as a ghost. The cases are picked
  from the report: worst and most typical.

Rationale: the same as 018, 023 and 026, which the owner already knows.

## Sources

1. Soucie JM et al. 2011. Range of motion measurements: reference values and a database for comparison studies. Haemophilia 17:500–507.
   doi:10.1111/j.1365-2516.2010.02399.x
2. CDC Normal Joint Range of Motion Study, tables by age and sex. https://archive.cdc.gov/www_cdc_gov/ncbddd/jointrom/index.html
3. Fukuchi RK, Fukuchi CA, Duarte M. 2017. A public dataset of running biomechanics and the effects of running speed on lower extremity
   kinematics and kinetics. PeerJ 5:e3298. doi:10.7717/peerj.3298
5. Mossberg KA, Smith LK. 1983. Axial rotation of the knee in women. JOSPT 4:236. doi:10.2519/jospt.1983.4.4.236
6. Rotational motion of the knee: a comparison of normal and pronating subjects. JOSPT 1989. doi:10.2519/jospt.1989.10.9.366
8. Hip strength and range of motion: normal values from a professional football league. J Sci Med Sport 2017. PMID 28185809
9. Pearcy M, Portek I, Shepherd J. 1984. Three-dimensional x-ray analysis of normal movement in the lumbar spine. Spine 9:294–297. Pearcy
   MJ, Tibrewal SB. 1984. Spine 9:582–587. doi:10.1097/00007632-198409000-00008
10. Kinematics of the lumbar spine in trunk rotation: in vivo three-dimensional analysis using MRI. PMC2223353
11. Borkowski SL et al. 2016. Challenging the conventional standard for thoracic spine range of motion: a systematic review. JBJS Rev.
    doi:10.2106/jbjs.rvw.o.00048
13. AAOS normal values, as tabulated in Greene WB, Heckman JD. 1994. The Clinical Measurement of Joint Motion.
14. Boone DC, Azen SP. 1979. Normal range of motion of joints in male subjects. J Bone Joint Surg Am 61:756–759.
    doi:10.2106/00004623-197961050-00017
17. Youdas JW et al. 1992. Normal range of motion of the cervical spine: an initial goniometric study. Phys Ther 72:770–780.
18. Perry J, Burnfield JM. Gait Analysis: Normal and Pathological Function (via the O&P Library and Physiopedia summaries).
19. Novacheck TF. 1998. The biomechanics of running. Gait Posture 7:77–95. doi:10.1016/S0966-6362(97)00038-6
21. Initial foot contact and related kinematics affect impact loading rate in running. J Sports Sci 2017. PMID 27624557
22. Takai Y et al. 2025. Spatiotemporal and kinetic characteristics during maximal sprint running in fast running soccer players. PLOS ONE
    20(5):e0322216. doi:10.1371/journal.pone.0322216
24. Thorstensson A et al. 1984. Trunk movements in human locomotion. Acta Physiol Scand 121:9–22.
    doi:10.1111/j.1748-1716.1984.tb10452.x
26. Pontzer H et al. 2009. Control and function of arm swing in human walking and running. J Exp Biol 212:523–534.
28. Willer et al. 2024. How humans run faster. Scand J Med Sci Sports. doi:10.1111/sms.14690
29. Relationship between running spatiotemporal kinematics and muscle performance in well-trained youth female athletes. Int J Environ Res
    Public Health 2021;18:8869. doi:10.3390/ijerph18168869
31. Stansfield BW et al. 2001. J Pediatr Orthop 21:395–402 and 403–411.
32. Grieve DW, Gear RJ. 1966. The relationships between length of stride, step frequency, time of swing and speed of walking for children
    and adults. Ergonomics 9:379–399. doi:10.1080/00140136608964399

The numbers keep the research list's numbering; sources not cited above were left out.
