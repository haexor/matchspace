# Checks: feature 019 (numbers only; images and reports stay in the git-ignored scene data or `data/work/`)

## Test scene and inputs

`W=data/work/veo-2026-11-01`

| Scene | Camera | Clip | Detections |
|---|---|---|---|
| `veo-szene-nah-ki` | `$W/camera.json` | `data/raw/veo/2026-11-01/scenes/nah_1466.mp4` (scene frame f ↔ clip frame round(f · 29.97 / 25)) | `$W/nah/nah.det.json` |

Comparison region (`scene_reference.region`, margin 90): left lens, 1283 × 721 px at (764, 111). Render camera (`fidelity_camera`):
1804 × 1072 px.

## Foundational checks

- Render camera on the demo scene (frame 62, `data/work/fidelity-dev/smoke_62.jpg`): pitch lines, the figures' `ids` outlines and the
  ball lie on the video by eye; the quantitative line check comes with the report (T023).
- `ids` pass (T011): 11 figures and the ball decode to their entities; regions other, skin, hair, shirt, shorts, socks and boots all
  present. Hair cards keep their cut-out (alpha test); blended hair edges and eyebrows are left out of the pass by design.
- Timing on llvmpipe at 1804 × 1072 with post-processing: page ready 3.4 s, `setFrame` 7.4 s, canvas screenshot 13.1 s, `ids` 7.5 s.

## Baseline (T029, code ed99fed, 2026-12-01)

`tools/fidelity_report.py veo-szene-nah-ki --set-baseline`, quality `high` (today's fx=1; the quality levels of US3 do not exist yet),
moments 12, 38, 62, 88, 112, 138, 162, 188, 212, 238; renderer llvmpipe (LLVM 21.1.8). Run time 452 s (SC-001: < 600 s).
Camera self-check: pitch lines 1.27 px apart (limit 1.5).

| Measure | Mean | Median | n | Noise floor (video vs twin) | Tolerance of the mean |
|---|---|---|---|---|---|
| position (m) | 0.454 | 0.344 | 88 | 0.074 | 0.022 |
| across the view (m) | 0.066 | | 88 | 0.022 | 0.009 |
| along the view (m) | 0.438 | | 88 | 0.060 | 0.022 |
| outline overlap | 0.472 | 0.490 | 88 | 0.896 | 0.013 |
| ΔE all regions | 19.59 | 17.30 | 314 | 2.02 | 0.49 |
| ΔE shirt / shorts / socks / skin / hair | 19.19 / 19.06 / 20.44 / 22.31 / 15.13 | | 88 / 63 / 59 / 67 / 37 | 1.35 / 1.80 / 5.46 / 2.87 / 2.04 | |
| ball (m) | 0.091 | | 8 | – | – |
| pitch ΔE / contrast ratio / stripe correlation | 4.43 / 1.18 / 0.98 | | 10 | 0.0 | |
| score (0-100) | 26.4 | | | | |

- Not measurable: 21 of 109 player entries (noMask 12, cutOff 8, occluded 1); 68 of the 109 entries are players without a read number.
- The position error is almost all depth (along the view); across the view it is 7 cm.
- Origins: all `default` / `unrecorded` (no tool records origins yet; `provenance.py --derive` is US5).
- Visible on the crops: opponent-1002 is a goalkeeper in black in the video and rendered in the field kit (shirt ΔE 39).

## Runs per phase

### Repeatability and the 1 m shift (T030)

- Second run without changes (417 s): the report equals the baseline except `run` and `comparison`; every change 0, `worse` empty,
  `largestDrop` null (FR-004).
- `--shift 1,0` (every player 1 m along the pitch length, which is mostly across the camera's view): position mean 0.454 → 0.939 m
  (across 0.066 → 0.876 m), outline overlap 0.472 → 0.000, `worse` lists positionM, acrossM, iou (and pitch ΔE +0.03: the free pitch
  pixels move with the players; its twin tolerance is 0.003), largest drop own-15 at frame 162 (across +1.04 m); report, history and
  baseline untouched (SC-002).
- `/fidelity?match=veo-szene-nah-ki` (screenshot under `data/work/fidelity-dev/`): summary with floors, tolerances and changes, moments
  strip, per moment the players worst first with their strips, the not measurable ones with reasons, the circularity note (FR-006).

- Two lenses (T032 note): the Veo's lenses sit 7.8 cm apart with axes 90° apart, so they split the pitch rather than give a second
  view. The baseline above used the left lens only, and 6 of the scene's 19 players (opponent-1007 … -1011, own-1005) stand in the
  right lens the whole scene: they were missing from the baseline altogether. Since then every lens that shows the scene gets a region
  of its own (`scene_reference.regions`, `fidelity_moment.merge`); the baseline is taken again with both regions (below).

### Baseline with both lenses (2026-12-01, replaces the left-only baseline above)

Code: per-lens regions (left 1283 × 721 at (764, 111), right 1260 × 709 at (0, 89)); otherwise as above. Run time 875 s: above
SC-001's 600 s (two regions, each about as long as the single one before); camera self-check 1.08 px (both lenses).

| Measure | Mean | Median | n | Noise floor | Tolerance of the mean |
|---|---|---|---|---|---|
| position (m) | 0.552 | 0.401 | 185 | 0.065 | 0.016 |
| across / along the view (m) | 0.069 / 0.537 | | 185 | 0.024 / 0.043 | 0.007 / 0.016 |
| outline overlap | 0.462 | 0.471 | 185 | 0.890 | 0.010 |
| ΔE all regions | 18.98 | 16.34 | 574 | 2.02 | 0.48 |
| ΔE shirt / shorts / socks / skin / hair | 17.93 / 16.99 / 22.48 / 21.16 / 15.17 | | 182 / 111 / 105 / 120 / 56 | 1.24 / 1.89 / 5.46 / 3.17 / 1.88 | |
| ball (m) | 0.091 | | 8 | – | – |
| pitch ΔE / contrast ratio / stripe correlation | 4.41 / 1.19 / 0.98 | | 10 | | |
| score (0-100) | 24.7 | | | | |

- Not measurable: 15 of 200 entries (noMask 9, cutOff 4, occluded 2).
- SC-003 against this baseline: ΔE all ≤ 13.29 (−30 %), outline overlap ≥ 0.512 (+5 points).
- The left-only baseline is kept locally as `fidelity/baseline-left-only.json`.

### US2: girth classes and kits of their own (2026-12-01)

- `body_girth.py` (both lenses, every 2nd frame, YOLO 3.5 min on the CPU): 19 of 20 figures measured (the referee has no keypoints);
  slim opponent-1001, own-1003, own-1006, own-1007; broad opponent-15, -1008, -1009, -1011, own-1008; average 5 measured, 5 kept at
  average because their split halves disagree. own-1003 and own-1008 rest almost only on side frames (chest depth).
- Figures `youth-14-male-slim` (weight 0.25, muscle 0.5) and `-broad` (weight 0.7, muscle 0.65) built locally, 7.1 MB each.
  Penetration check (step 5): every slim and broad figure 0 % except opponent-1011 (broad) 1 of 50 frames (boots, 2.2 mm); referee-1001
  and own-15 fail as before (017 T057).
- `keeper_role.py`: three people in black, ΔE 28-33 from both teams: opponent-1002 (in front of the left goal) and opponent-1008 (in
  front of the right goal) goalkeepers; opponent-1011 beside the pitch (y ≈ 28 m), the goalkeeper role the scene's build had given
  it removed. Both goalkeepers were tracked as opponent. Owner (2026-12-01): each goalkeeper belongs to their team. The team defending
  a goal is the one whose outfield player stands nearest to it (offside rule): left goal own in 250 of 250 frames, right goal opponent
  in 250 of 250. `keeper_role.py` now sets opponent-1002 (left goal) to team own; opponent-1008 stays opponent. Ids unchanged.
- Report `--against baseline` (viewer rebuilt; 1008 s, 8.4 min per lens): ΔE all 18.98 → 17.10, shirt 17.93 → 12.11, shorts 16.99 →
  16.21, skin 21.16 → 21.60, hair 15.17 → 15.04, socks 22.48 → 22.60; overlap 0.462 → 0.463; position unchanged; worse: none. The three
  black kits: shirt ΔE about 40 → 2-3. A report run with a viewer build older than its sources measured the old viewer: the report now
  refuses such a build.

### US2: skin, hair and boots calibrated against the video (T044, 2026-12-01)

- First run unusable (opponents' skin turned green): the render's thin skin regions fall on kit or grass in the video (overlap 0.46).
  meta.json restored from its backup. The video side is now found by the person's keypoints (forearms, top of the head, below the
  ankles); skin pixels must have skin colour and differ from the shirt (sleeves), hair pixels must not be green.
- Run with 20 calibration frames, 2 rounds (on battery: about 70 min; plugged in the second round took about 10 min): 23 tints changed,
  boots of 13 players, hair of 9, skin of 2. Skin is rarely measurable: most players wear long sleeves (1 November).
- The two skin results were not plausible (opponent-1007 yellow-green [142, 148, 80], own-15 grey-beige [123, 110, 92]): restored to their
  previous values; the calibration now keeps a tint that leaves the attribute's colour range (skin hue 35-75°, chroma 10-45; hair not
  green). The report below still contains them.
- Report `--against baseline` (with the two wrong skins; 1059 s, slowed by builds running in parallel): ΔE all 18.98 → 16.87 (before
  calibration 17.10), hair 15.17 → 13.16, shirt 17.93 → 11.94, shorts 16.99 → 16.70, skin 21.16 → 21.14, socks 22.48 → 22.75; overlap
  0.462 → 0.466; position and camera unchanged (0.553 m, 1.08 px); worse: none; largest single drop opponent-7 shorts at frame 88 (+4.5).
- Skin stays the largest ΔE: the report compares the render's skin region pixel by pixel with the video, and with an overlap of 0.47
  thin forearms and knees land on kit and grass there as they did in the first calibration. That part of the skin ΔE is overlap, not
  tint; it falls with better positions and poses, not with colour.

## Owner decisions (plan "Owner decisions needed")

| # | Question | Answer |
|---|---|---|
| 1 | SC-003 targets after the baseline | 2026-12-01: colour −30 % kept; overlap lowered to +5 points (against the two-lens baseline: ΔE ≤ 13.29, overlap ≥ 0.512) |
| 2 | Kit colour gap: marked per-team correction, regeneration with measured colours, or accept | open |
| 3 | Video-only face: generic template face (marked default) or featureless | 2026-12-01: a few standard faces (default); an individual face only with enough image information; stored for reuse in other matches in feature 020 (proposed from team and read number, confirmed by the owner) |
| 4 | Girth in three preset classes | 2026-12-01: yes (youth-14-male-slim and -broad built locally) |
| 5 | Paid regeneration of failing kit sheets and a long-sleeved sheet | 2026-12-02: not needed (both sheets pass, no long-sleeved team shirt) |
| 7 | Run time with two lens regions (SC-001) | 2026-12-01: under 10 minutes per lens region |
| 6 | Moments: 10 evenly spread or the owner's own 10 | 2026-12-01: 10 evenly spread (12, 38, …, 238) |

### Kit sheet check (T045)

- `kit_sheet.py --check` on the original sheets of the demo scene: own all six garments pass (blotch 0.77-1.15, specks 0); opponent
  all pass (blotch 0.93-2.03, specks 0). Limits: blotch ≤ 3.0 (spread of the local mean L*), specks ≤ 2 per 10 000 px. A first speck
  rule counted the edges of the white collar and cuff trims (3.5 per 10 000 px); a speck now has to lie inside the plain fabric. No
  sheet fails, so no paid regeneration is needed for blotches (decision 5 only for long sleeves, if any).

## US3: light

- `light_estimate.py --dry-run --every 10` on the demo scene (32 s): 475 player shadows in 25 frames, all round contact shadows, none
  elongated: `source: default`, `sun: null`, reason "no shadows found: overcast" (as the research probe expected); contact-shadow
  core contrast 0.56; no goal shadow. Not written yet: the measurements against the baseline run one after another (T060 after T048).

- T060 `light_estimate.py --fit-grade` written on the demo scene: `source: default`, `sun: null`, "no shadows found: overcast" (0 of
  475 player shadows elongated, no goal shadow); the viewer keeps today's (overcast) lighting. Pitch ΔE after normalisation 4.10
  (above 3.0) over 16.5 M pixels of 10 calibration frames: grade fitted, matrix rows sum 0.93-0.96 (a little darker, a little less
  saturated), offset within ±0.03. Not applied: a grade matches every pixel to the video, the image-AI faces and kit sheets included,
  which the owner rule keeps unchanged. Kept as `light.gradeCandidate`; `--apply-grade` applies it. **Owner question**: apply it?
- T059: the report measured the turf 1.19 times as contrasty as the video; the fine grain of `stadium.js` now swings half as much at
  the same mean. Report after the rebase onto main (light block written, grade not applied, turf changed; 930 s): pitch ΔE 4.41 →
  2.90, contrast ratio 1.19 → 1.16, stripes 0.98; ΔE all 16.90, players unchanged; worse: none. With the pitch now below the grade
  threshold (3.0), the grade candidate fitted before the turf change is likely not needed any more.

## US4: faces from the video

- `face_video.py --dry-run` on the demo scene (first version, before the hairline bound): 7 of 20 figures with at least 6 frontal frames
  (7-44 frames), head shape 0.67-0.86, video skin as seen in shade; 13 default ("no usable face" 8, "too few frontal frames" 5). One
  hairline of 0.715 (below the eyes, a forehead in shade) led to the bound 0.05-0.45 per frame. Not written yet (owner decision 3, T066).
- Owner decision 3 (2026-12-01): standard faces by default, an individual face only with enough image information, reuse across
  matches in feature 020. Six standard faces (`oval, round, square, long, heart, broad`) built into every preset as morph targets
  (youth head shapes 0.749-0.857, adult 0.719-0.824); figures 7.9-8.0 MB (budget 15). Facial features are never chosen by skin tone;
  targets tied to origin are not used.
- `face_video.py` written on the demo scene: 7 of 20 figures with at least six frontal frames (7-44), head shape 0.67-0.86, hairline
  measurable for 4. `face_standard.py`: the 7 keep their image-AI face, 13 show a standard face (reason on the player page); measured
  shapes take the nearest face, the 13 unmeasured ones are spread over all six (a first version gave nine opponents the same face via
  the team median). Close-ups (`data/work/faces019/`, generic template faces, no player): eyes and brows sit on the morphed faces;
  the light forehead patch of the MakeHuman skin texture (017) is still visible.
- Penetration check (FR-011, step 5, all presets rebuilt with the standard faces and skin maps): 17 of 20 figures pass; the three that
  fail are the known ones: referee-1001 (adult-male shorts, 50/50, 5.5 mm, 017 T057), own-15 (base layer on the forearm, 3/50, 6.1 mm)
  and opponent-1011 (boots, 1/50, 2.2 mm). The face morphs add none.
- Report `--against baseline` after skin maps, the two skins restored, standard faces, girth list, number print and quality levels
  (948 s, 7.9 min per lens): ΔE all 18.98 → 16.91, hair 13.09, shirt 12.12, shorts 16.21, skin 21.56, socks 22.61; overlap 0.463;
  position 0.551 m; camera 1.08 px; worse: none. Largest single change own-1008 shirt at frame 212 (21.3 → 38.8 since the girth run;
  overlap 0.35, the render's shirt lies beside the video's: a position and pose matter, as noted under US2); the pitch is unchanged
  (ΔE 4.41, contrast ratio 1.19, stripes 0.98).

## After the rebase onto main (2026-12-02, night)

- Presets rebuilt with main's garment fixes (#49), the standard faces and the skin maps (outside the devShell: inside it the build's own
  nix calls fail on the devShell's glibc). Penetration check (step 5): **PASS, 0 of 20 figures** at or above 1 % (before: 3).
- Report `--against baseline` (932 s): ΔE all 18.98 → 16.93, hair 13.12, shirt 11.98, shorts 16.60, skin 21.54, socks 22.56; overlap
  0.462 → 0.467; position 0.551 m; pitch ΔE 2.90, contrast ratio 1.16, stripes 0.98; camera 1.12 px; worse: none.

## Other scenes, untuned (T072, FR-019)

Numbers only, first runs (no baseline), same code and settings as the demo scene:

| Scene | ΔE all | shirt / shorts / socks / skin / hair | overlap | position m (across / along) | pitch ΔE / contrast | not measurable | run time |
|---|---|---|---|---|---|---|---|
| veo-szene-wurf-foto | 16.14 | 12.82 / 13.50 / 19.76 / 19.88 / 15.99 | 0.479 | 0.476 (0.052 / 0.467) | 1.40 / 1.09 | 47 of 214 (noMask 32, occluded 11, noPose 4) | 1260 s, 2 regions |
| veo-szene-722 | 15.03 | 8.96 / 14.50 / 15.83 / 27.46 / 6.74 | 0.511 | 0.750 (0.094 / 0.735) | 1.31 / 1.04 | 153 of 200 (noMask 147, cutOff 3, occluded 3) | 847 s, 2 regions |

- The same pattern as on the demo scene: the error lies along the viewing ray (depth), not across it; skin is the largest colour error.
- veo-szene-722 has no person mask at 147 of 200 player moments; why (a clip that does not match the scene's time, or players outside
  the video crop) is not examined here (untuned on purpose). wurf-foto took 10.5 minutes per lens region, just above SC-001's 10.

## Final report of the night (T073, 2026-12-02, with creases and boot materials)

- `--against baseline` (958 s): ΔE all 18.98 → **16.93** (−2.06), shirt 17.93 → 11.98, hair 15.17 → 13.12, shorts 16.99 → 16.60,
  skin 21.16 → 21.54, socks 22.48 → 22.56; overlap 0.462 → 0.467; position 0.551 m (across 0.069, along 0.537); pitch ΔE 2.90, contrast
  1.16, stripes 0.98; camera 1.12 px; worse: none. Creases and the boot upper change no measure (normals and gloss only), as expected.
- **SC-003 not reached**: colour target ΔE ≤ 13.29 (now 16.93), overlap target ≥ 0.512 (now 0.467). What is left is mostly geometry:
  the along-ray (depth) error of 0.54 m and the overlap of 0.47 put thin parts (forearms, knees, socks) on kit and grass in the
  pixel-by-pixel comparison, which is what keeps skin and socks above 21. Colour work alone will not close the gap.
- Origins (T070): `provenance.py --derive` on the demo scene (287 + 2 entries), `--summary` 26.9 % measured, 32.8 % image-AI, 40.3 %
  default, nothing unrecorded; the report's `summary.origins` holds the same shares and the squad page's origins sheet shows 27 / 33 /
  40 % (screenshot under data/work/faces019/). A source token "default" had been read as measured for two entries: fixed.
- Close-ups (T047): front and back of all 20 figures at scale 3 under `data/work/closeups/` (local, minors) for the owner's check.
- Checks: 1225 Python tests, 364 web tests, typecheck and lint clean; kit_sheet.py back under 500 lines (prompt and team preset
  helpers moved out); template_garments.py (664, from main) stays above.
