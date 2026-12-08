# Checks: Natural body, the remaining gaps

**Records**: the numbers of each story before and after, and the owner clips. Clips and stills stay local under
`data/work/natural-body-gaps/`, since they show minors; only numbers are written here.

## Setup

- **Scenes**: they live in the main checkout's `web/data/`, as in 027. Tools take the scene folder as an argument, and `viewer_shot.py
  --web` points at the main checkout's `web/`. The worktree's `.venv` links to the main checkout's.
- **Code graph**: `graphify-out/graph.json` was built on 2026-12-08 at 14:02 when the worktree was created. It is current for the
  reuse check.

## Starting point: merged 027 (2026-12-08)

From `specs/027-natural-body/checks.md`, after the rebuild of all real scenes (#97):

| Scene | Beyond a range | Largest excess | Crouch | SC-003 measures at 90 % | Arms against legs |
|---|---|---|---|---|---|
| nah-ki | 0.48 % | 10° | 7.9 % | 2 of 18 | 75 % |
| nah2-ki | 1.04 % | 35° | 12.4 % | 4 of 23 | 86 % |
| wurf-ki | 0.30 % | 65° | 6.5 % | 2 of 18 | 76 % |
| 705 | 0.21 % | 32° | 5.3 % | 6 of 24 | 89 % |
| 722 | 0.45 % | 34° | 5.1 % | 8 of 24 | 88 % |
| 4928-luft | 0.69 % | 46° | 7.6 % | 4 of 24 | 85 % |

Viewer figure check: joint range 0.1–1.0 % and arm in trunk 0.7–5.0 % of figure frames.

Body turned against travel: in the demo scene, running players face against it in 6 of 1113 player-frames (0.5 %), all own-6 around
3.3 s.

## User Story 1: feet and knees

### Baseline with the 027 readings (T005)

`tools/range_residuals.py` on the merged scenes (2026-12-08). The table lists player-frames beyond the table's tolerance; "knee <30°"
is the share of those frames whose knee is bent less than 30°.

| Scene | Player-frames | Foot turned in | knee median, <30° | Knee overstretched | Other |
|---|---|---|---|---|---|
| nah-ki | 5000 | 7 (up to 10°) | 20–23°, 100 % | 17 (up to 7°) | 0 |
| nah2-ki | 6279 | 54 (up to 35°) | 26–29°, 52–70 % | 6 (up to 7°) | 7 (foot turned out up to 16°, ankle) |
| wurf-ki | 4977 | 12 (up to 65°) | 20–22°, 88–100 % | 3 (up to 15°) | 3 (hip turned out up to 34°, foot out) |
| 705 | 13125 | 24 (up to 32°) | 23–26°, 73–92 % | 0 | 5 |
| 722 | 12500 | 47 (up to 24°) | 24–30°, 48–67 % | 9 (up to 17°) | 4 |
| 4928-luft | 24728 | 113 (up to 46°) | 23–24°, 75–79 % | 50 (up to 10°) | 13 |

"Bone spin" (`check_motion`, a bone turning faster than 2000°/s), merged against before 027 (`motion.previous/`):

| Scene | Before 027 | Merged | Bones (merged, local script) |
|---|---|---|---|
| nah-ki | 0 | 4 | shoulder line 2, forearm 1, left shin 1 |
| nah2-ki | 3 | 35 | shoulder line 12, hip line 11, forearms 5, left shin 3, feet 4 |
| wurf-ki | 0 | 21 | shoulder line 9, hip line 5, shins 3, forearm 2, feet 2 |
| 705 | 1 | 55 | hip line 15, shoulder line 13, left shin 12, forearms 8, right shin 3, feet 4 |
| 722 | 4 | 20 | left shin 9, shoulder line 3, hip line 2, forearms 2, others 4 |
| 4928-luft | 10 | 103 | shoulder line 25, hip line 25, left shin 25, forearms 14, right shin 4, feet 10 |

Findings:
- **Hip and shoulder lines**: they turn 80–180° in one frame, most often where the body's pace crosses 2.0 m/s, the border between
  walking and jogging. 027's `gait_shape.face_travel` turns a jogging body to within 20° of its travel and nothing below that pace, so
  a body read facing away while walking is turned round in one frame when it starts to jog, and back when it slows. These are body
  snaps, visible in the viewer, not only measure noise.
  - On 705, 20 of the 34 flips lie at 1.92–2.18 m/s.
  - 11 lie at 2.36–3.09 m/s and 3 at 4.66–4.92 m/s. These are not yet separated: the shaping weight or the band changes there.
- **Left shin**: the knee jumps from about 120–130° of bend to 10–50° in one frame. The swing keeps the read knee where it is bent more
  than the swing profile, and the stance range then clamps it at touchdown (research R3).
- **Forearms**: before 027 they spin in 0 (nah-ki), 2 (722) and 1 (705) frames, merged in 1, 2 and 8. They count towards SC-001's
  "no more than before 027". The arm swing is blended by the same shaping weight as the facing turn, so they are measured again after
  T017a.
- New task T017a: the facing turn must fade in and out over pace instead of switching at 2.0 m/s.

### New readings on the unchanged merged scenes (T019)

The merged scenes, read with the readings of US1 (`tools/range_residuals.py` and `tools/check_motion.py`, 2026-12-08). The scenes are
not rebuilt: only the reading changed. "Old" is the T005 table and the starting point.

| Scene | Beyond a range, old → new | Largest, old → new | Foot turned in, old → new | Foot turned out, new | Knee overstretched, old → new |
|---|---|---|---|---|---|
| nah-ki | 0.48 % → 0.66 % | 10° → 12° | 7 (10°) → 6 (9°) | 13 (12°) | 17 (7°) → 14 (7°) |
| nah2-ki | 1.04 % → 1.97 % | 35° → 56° | 54 (35°) → 105 (56°) | 18 (54°) | 6 (7°) → 3 (7°) |
| wurf-ki | 0.30 % → 0.56 % | 65° → 42° | 12 (65°) → 16 (30°) | 9 (42°) | 3 (15°) → 3 (10°) |
| 705 | 0.21 % → 0.68 % | 32° → 88° | 24 (32°) → 69 (88°) | 24 (50°) | 0 → 0 |
| 722 | 0.45 % → 0.99 % | 34° → 39° | 47 (24°) → 88 (22°) | 32 (39°) | 9 (17°) → 2 (16°) |
| 4928-luft | 0.69 % → 1.16 % | 46° → 136° | 113 (46°) → 226 (105°) | 44 (136°) | 50 (10°) → 19 (7°) |

Player-frames beyond the tolerance, both sides together, largest excess in brackets.

- **Overstretch**: it falls on every scene but wurf-ki (equal) and 705 (none). The old count included nearly straight knees bent
  sideways, whose twist reads beyond 90°.
- **Foot turn**: it rises, because the new reading sees the foot's turn at a nearly straight knee, which the old one did not read at all
  (below 20° of bend). Of the frames beyond the table, 76–100 % per scene and side now have the knee bent less than 30°; the knee's
  median per scene and side is 7–13° where the foot is turned out and 17–21° where it is turned in.
- **The deep cases are hip flips**: of the feet turned more than 20° beyond the table, 93 % (705, 14 frames), 83 % (4928-luft, 30) and
  85 % (nah2-ki, 20) lie within 2 frames of the hip line turning more than 30° in one frame. There the hips turn round with the facing
  snap (T005 findings) and the feet stay where they are, so the foot reads as turned up to 136° against the hips. T017a removes the
  snap; the candidates (T021) show whether these cases go with it.
- `check_motion` reports the same: "Joint range" is the table above; "Body turn" and "Bone spin" do not depend on the readings and are
  unchanged.

### Candidates, first round (T020, T021)

Built on 2026-12-08 with the code of eb1a398 (`web/data/veo-szene-SCENE-028-us1`; the ghost in `motion.previous/` is the merged motion;
the merged scenes were checked unchanged by checksum). Measured with the readings of US1.

| Scene | Joint range, merged (new reading) → candidate | Largest | Bone spin, before 027 / merged / candidate | Body turn, merged → candidate |
|---|---|---|---|---|
| nah-ki | 0.66 % → 0.20 % | 12° → 7° | 0 / 4 / 0 | 14 → 15 |
| nah2-ki | 1.97 % → 1.11 % | 56° → 21° | 3 / 35 / 6 | 59 → 80 |
| wurf-ki | 0.56 % → 0.16 % | 42° → 10° | 0 / 21 / 1 | 54 → 56 |
| 705 | 0.68 % → 0.18 % | 88° → 11° | 1 / 55 / 11 | 70 → 160 |
| 722 | 0.99 % → 0.46 % | 39° → 27° | 4 / 20 / 8 | 11 → 54 |
| 4928-luft | 1.16 % → 0.63 % | 136° → 45° | 10 / 103 / 24 | 156 → 273 |

"Body turn" (pelvis faster than 720°/s, player-frames) rose. Its worst values per player fell from up to 4400°/s: on the five smaller
scenes they are 900–1100°/s, apart from one player each on nah2-ki (3981°/s), 705 (2290°/s) and 722 (2568°/s, as merged); 4928-luft
keeps 2300–3600°/s. The likely cause, to be confirmed by the second round: the turn towards the travel was limited to 720°/s on its
own, and a body read turning added its own rate on top. Changed in 8c0d400 (the turned heading is limited, not the turn).

### Candidates, second round (T020, T021)

Built on 2026-12-08 with the code of 74fc55d. Measured with the readings of US1.

**The first round's "Body turn" was not the cause named above.** Limiting the turned heading (8c0d400) left 705 at 161 frames. With the
turn limited to 720°/s the hips turned at about that rate over several frames, and the later build steps pushed them just over it
(median 736°/s at the flagged frames; before 027 no frame of 705 turned faster than 500°/s). The facing turn is now limited to 540°/s
(74fc55d).

| Scene | Joint range | Largest | Bone spin, before 027 / merged / candidate | Body turn, merged → candidate |
|---|---|---|---|---|
| nah-ki | 0.20 % | 7° | 0 / 4 / 0 | 14 → 1 |
| nah2-ki | 1.16 % | 35° | 3 / 35 / 5 | 59 → 8 |
| wurf-ki | 0.20 % | 10° | 0 / 21 / 1 | 54 → 4 |
| 705 | 0.19 % | 11° | 1 / 55 / 11 | 70 → 1 |
| 722 | 0.44 % | 27° | 4 / 20 / 9 | 11 → 2 |
| 4928-luft | 0.70 % | 55° | 10 / 103 / 17 | 156 → 29 |

- **Bone spin**: the bones still spinning are mostly forearms (705: 9 of 11; 4928-luft: 9 of 17; nah2-ki: 3 of 5), which US3's arm
  phase takes up. Hip and shoulder lines are left with 0–4 frames per scene, shins with 0–2.
- **Turns towards the travel**: fast hip turns (above 360°/s) as events, before 027 → merged → candidate: 705 10 → 62 → 91 (above 90°:
  1 → 25 → 49; frames per turn, median, 1 → 1 → 5), 4928-luft 34 → 144 → 148, nah2-ki 7 → 51 → 42. The half-turns come from 027's
  `face_travel`; US1 spreads them over frames instead of one. Whether a jogging body read facing away is really turned round is US4's
  question.
- **SC-008 guards**, merged → candidate:
  - contact point slip: nah-ki 0.03 → 0.006 m/s, the others unchanged (0–0.013 m/s);
  - legs crossed and arm in shirt: within 0.1 points;
  - **leg sideways rises on five scenes**: nah2-ki 7.2 → 7.5 %, wurf-ki 5.8 → 6.5 %, 705 4.8 → 5.9 %, 722 4.9 → 5.3 %, 4928-luft
    6.5 → 7.3 % (nah-ki 6.9 → 6.8 %). On 705 the new frames are 249 of 270 a knee bending in a plane turned more than 30° from the
    trunk's, and 198 of 270 lie where the hips stand turned more than 20° against the merged motion: the hips turn over several frames
    while a standing leg stays. Open for the owner with the clips; US4 decides whether these turns stay.
- **T010**: needed. Running the range projection once more over the candidates' built poses removes every remaining excess (all six
  scenes, 0 left), so they arise after the last limit pass (`scene_poses.py`, line 230). After it only the gap filling and the 026
  correction run; 0–3 excesses per scene lie in filled frames. The 026 correction's replant is fixed in acf9def (T016); the candidates
  are built a third time with it.

### Candidates, third round (T020, T021): the US1 result

Built on 2026-12-08 with the code of acf9def (motion version 4b24758; the commits after acf9def change only docs). Measured with the
readings of US1, against the merged scenes read the same way (T019).

| Scene | Joint range, merged → candidate | Largest | Bone spin, before 027 / merged / candidate | Body turn, merged → candidate |
|---|---|---|---|---|
| nah-ki | 0.66 % → 0 | 12° → – | 0 / 4 / 0 | 14 → 1 |
| nah2-ki | 1.97 % → 0 | 56° → – | 3 / 35 / 5 | 59 → 8 |
| wurf-ki | 0.56 % → 0 | 42° → – | 0 / 21 / 1 | 54 → 4 |
| 705 | 0.68 % → 0.01 % (1 frame) | 88° → 3° | 1 / 55 / 11 | 70 → 1 |
| 722 | 0.99 % → 0.02 % (3) | 39° → 14° | 4 / 20 / 9 | 11 → 2 |
| 4928-luft | 1.16 % → 0.02 % (4) | 136° → 17° | 10 / 103 / 18 | 156 → 29 |

- **SC-001 (at most 0.5 % beyond a range, at most 5° beyond)**: the share holds on all six scenes. The depth holds on nah-ki, nah2-ki,
  wurf-ki and 705; 722 keeps one player 14° beyond in hip external rotation (3 frames), 4928-luft one 17° beyond in hip internal
  rotation and one foot 5° turned in. Running the range projection once more over the built poses removes these too.
- **Bone spin**: still above before 027 on nah2-ki, wurf-ki, 705, 722 and 4928-luft; mostly forearms (705: 9 of 11, 4928-luft: 9 of 18,
  nah2-ki: 3 of 5), left for US3's arm phase.
- **Body turn**: a few frames remain on 4928-luft (29, 10 players, up to 3489°/s), nah2-ki (8) and wurf-ki (4).
- **SC-008 guards**, merged → candidate: contact point slip ≤ 0.025 m/s on all scenes (nah2-ki 0.013 → 0.025, 4928-luft 0 → 0.025,
  nah-ki 0.03 → 0.006); legs crossed and arm in shirt within 0.1 points; leg sideways as in the second round (rises on five scenes by
  0.3–1.1 points, on 705 4.8 → 5.9 %), open for the owner with the clips.

### Owner clips (T024)

`data/work/natural-body-gaps/us1/clips/` (local: they show minors). Each clip is a 2×2 grid of the compare page: front and left on
top, back and top below, quarter speed, two seconds of the scene; solid is the US1 candidate (third round), see-through the merged
motion. The five feet are the deepest of the merged scenes read with the US1 readings (T019), not T005's: the new reading sees what the
fix is about. My look, over several frames each:

| Clip | Case (merged) | What I see |
|---|---|---|
| 01-4928-luft-own-1005 | foot turned out 136° at 34.2 s | A running step towards the travel: standing foot flat along the travel, swing knee bent about 90°, foot along the shin. The ghost faces against the travel there, one foot showing its sole to the camera. |
| 02-705-own-9 | foot turned in 88° at 25.0 s (scene end) | The body turns about 90° on its standing foot over half a second, smoothly; the feet stay under the body. The ghost stands turned differently throughout. |
| 03-nah2-ki-own-18 | foot turned in 56° at 5.7 s | Both feet point along the travel, from behind slightly turned out. The trunk leans back as if braking, in the ghost too (not US1). |
| 04-wurf-ki-own-5 | foot turned out 42° at 6.7 s | Walks on evenly, feet under the body. The ghost turns away at 6.6–6.8 s and meets the candidate again at 7.1 s. |
| 05-722-opponent-11 | foot turned out 39° at 22.3 s | A deep forward bend with a wide stance (tying a shoe or reaching down); candidate and ghost nearly one; the feet stand naturally. |
| 06-722-own-15 | knee overstretched 15° at 12.6 s | The standing leg is straight without bending backwards from the side. From the front the knees stand crossed close together, in the ghost the same (not US1). |
| 07-705-own-15 | hip line snapping 4417°/s at 19.7 s | The candidate runs forwards in an ordinary stride throughout; the ghost shows its back from 19.8 s on: merged it snapped round 180° and ran on turned away. |

No foot in these clips points against its shin or the travel; I saw no snap. What I cannot judge at this size: the small foot turns of
5–10° that the table's tolerance is about.

### Viewer figure check (T022)

`tools/viewer_shot.py --penetration` on the third-round candidates, viewer built from this branch (default sampling). Merged values from
the 027 rebuild (`specs/027-natural-body/checks.md`; 4928-luft was not measured there).

| Scene | Joint range, merged → candidate | Arm in trunk | Body parts in each other |
|---|---|---|---|
| nah-ki | 0.7 % → 0 of 1000 | 2.2 % → 1.4 % | 0.0 % → 0.0 % |
| nah2-ki | 1.0 % → 0 of 1260 | 5.0 % → 5.3 % | 0.4 % → 0.5 % |
| 722 | 0.6 % → 1 of 2500 (0.04 %) | 1.3 % → 1.4 % | 0.2 % → 0.1 % |
| 4928-luft | – → 2 of 4950 (0.04 %) | – → 4.2 % | – → 0.2 % |

SC-002 (the figure's joint range 0 %): holds on nah-ki and nah2-ki, 1–2 figure frames on 722 and 4928-luft. The arms in the trunk are
US5's (SC-007). The checks of nah2-ki, 722 and 4928-luft end "incomplete" only for the figures without poses (tracks the gap closing
joined into others, as in 027).

### Fidelity against the video (T023)

`tools/fidelity_report.py` on the third-round candidates and on control copies of the merged scenes (`-028-merged`, the same build
inputs), mean over the measured player-moments (nah-ki 184, 722 47), merged → candidate:

| Scene | Position (m) | Overlap (IoU) | Colour difference ΔE |
|---|---|---|---|
| nah-ki | 0.507 → 0.504 (−0.6 %) | 0.474 → 0.474 | 16.95 → 16.91 (−0.3 %) |
| 722 | 0.802 → 0.809 (+0.8 %) | 0.495 → 0.495 (−0.04 %) | 15.44 → 15.60 (+1.1 %) |

SC-008's "at most 2 % worse" holds on both scenes for position, IoU and ΔE. Below these, three part measures on 722 move by more than
2 %, each inside the report's own noise tolerance: across the viewing ray 0.105 → 0.109 m (+3.5 %, tolerance 0.017 m), socks ΔE
17.06 → 17.60 (+3.1 %, tolerance 2.8), hair ΔE 8.13 → 7.46 (−8.3 %, 6 → 5 measured patches). On nah-ki across moves 0.0657 → 0.0669 m
(+1.8 %). The nah-ki report names no measure as worse, on control and candidate alike; the 722 report names position and shirt colour
on both, plus hair on the control and along the viewing ray on the candidate.
