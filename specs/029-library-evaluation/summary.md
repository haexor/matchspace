# Evaluation summary

Status: groups A (no card) and B (card) evaluated on 2026-12-11 and 2026-12-12; group C (rented card, paid) is open because no
spending limit is approved (rows `blocked: awaiting budget`). Method, thresholds and noise floor: `register.md`; evidence per
candidate: `records/<id>.md`. Measurements ran on two scenes (705, 722) unless a record says otherwise. Group A ran on a heavily
loaded machine, so its timings are orders of magnitude only; frame time and the group B runs were taken on the free card under
a shared lock. Licence was not a filter (FR-003).

**Result: 58 candidates registered. Measured and decided: 0 ADOPT, 1 COMPLEMENT, 42 KEEP OWN. Not runnable: 6. Blocked on an owner step or an
external file: 2 (sam3-masks, physhmr). Group C: 6, awaiting budget. TVCalib is measuring because its available results do not match the
registered class C metric.**
No dependency has been added to the project by this feature. The single COMPLEMENT is the Spark feasibility result, a measured capability
absent from the viewer; all other measured candidates remain KEEP OWN under their registered thresholds.

## Decision table

| id | own component | decision | evidence | deps added if adopted | licence | state |
|---|---|---|---|---|---|---|
| yolo26 | person detection | KEEP OWN | coverage and switches improve, but purity drops 2 points on scene 722, beyond class P's allowance | isolated model environment | AGPL-3.0 weights | decided |
| sahi-tiles | person detection | KEEP OWN | identity switches 7→1 and 7→2; class P passes, but inference is 7× slower | isolated environment | SAHI MIT; YOLO weights AGPL-3.0 | decided |
| rfdetr-detection | person detection | KEEP OWN | fewer switches, but more tracks per player and an extra model environment | isolated model environment | Apache-2.0 | decided |
| three-r187 | web viewer on three 0.170 | KEEP OWN | frame time 13.46→13.26 ms is within run spread; small shading change was not judged better; Spark is future work | version bump | MIT | decided |
| polyhaven-hdri | current sky/environment light | KEEP OWN | figure colour ΔE 17.92→13.56 on one scene and one moment; class R requires two scenes and passing viewer tests | one CC0 asset, 38 lines | CC0 | decided |
| gltf-transform | shipped GLBs | KEEP OWN | meshopt shrinks GLBs 42.77→25.29 MB, but the working route adds 59 lines and a build step, contrary to class S | 1 dev tool | MIT (meshoptimizer MIT, ktx-tools Apache-2.0) | decided |
| spark-splat-stadium | `stadium.js` | COMPLEMENT | renders with correct depth next to our stadium, but only on three ≥ 0.180; no multi-view capture to train a splat | 1 (needs three-r187) | MIT | decided |
| pmndrs-postprocessing-n8ao | GTAO/SMAA composer | KEEP OWN | AO half drops in (−20/+10 lines) but loses MSAA edges (4.2 % pixels > 8 levels); AA half needs a composer rewrite; frame time 10.30 vs 13.46 ms (-23.5 %), of which about 7 points are the dropped MSAA target; trade-off call, not a frame-time loss | 2 | Zlib; n8ao file CC0, package.json ISC | decided |
| export-frame-clock | `viewer_shot.py --clip` | KEEP OWN | no route gives identical frames; own differs ≤ 1 level on ~1 % pixels, fake clock up to 252, mediabunny up to 123 | 0-1 | mediabunny MPL-2.0 | decided |
| roboflow-trackers | `track_players.py` | KEEP OWN | defaults lose 1-3 points coverage (OC-SORT 12-14); best tuned BoT-SORT: 3.3 tracks/player vs 2.1, ties with own after `stitch()` (8, 7 vs 8, 10 switches) | 2 + ~29 | Apache-2.0 | decided |
| gta-link | `identity_link.py` | KEEP OWN | wrongly assigned time 5.1-5.4 vs 4.2 % (705), 14.9-18.6 vs 11.2 % (722); merges up to 3.2 % across teams | torch + OSNet | MIT | decided |
| pitch-space-nms | `detector_fusion.py` | KEEP OWN | within noise at 0.3/0.6/1.0 m on stored boxes; real SynLoc form needs raw detector output | 0 | n/a (method) | decided |
| roboflow-sports-team | `veo_colors.py` team assignment | KEEP OWN | SigLIP 87.2/94.1 % vs own 88.9/91.4 %; 2 of 20 runs collapse to 51-58 %; no referee class; 71 packages, 813 MB | 71 | MIT (SigLIP Apache-2.0, not re-read) | decided |
| tvcalib | `veo_camera.py`, `line_check.py` | PENDING | existing Euclidean medians use different in-view spots and do not report the registered per-lens depth/across medians | torch stack | MIT code; submodule/checkpoint licence unstated | measuring |
| pnlcalib | `veo_camera.py`, `line_check.py` | KEEP OWN | 3-6 of 40 views solve; best 0.75 m (own 0.32 m), unstable 0.75-6.6 m | torch stack | GPL-2.0+ code, CC BY 4.0 weights | decided |
| kloppy | `convert_metrica.py` | KEEP OWN | positions equal within 1 cm on 3.28 M samples; saves ~35 lines for 13 packages / 510 MB | 13 | BSD-3 | decided |
| databallpy | `game_analysis.py`, `player_rating.py` | KEEP OWN | distance −0.11 %; max acceleration 0/23 match (3-7.5× ours); numpy pin conflict | many | MIT | decided |
| floodlight | `game_analysis.py` | KEEP OWN | backward difference reproduces our distance exactly; no smoothing or gap handling | several | MIT | decided |
| mplsoccer | own plots | KEEP OWN | no own plot to replace; static PNG only; +3 packages | 3 | MIT | decided |
| anny | `body_build.py`, `template_build.py` | KEEP OWN | 117 youth players: own template RMS 9.1 % vs Anny 7.2-13.6 % by age window; misses the quarter-gap bar; no garments/hair/rig | torch stack | Apache-2.0 (smplx topology optional, non-commercial) | decided |
| mhr-glb-export | own GLB export | KEEP OWN | 28.0 vs 8.4 MB, 127 joints, none of the 22 `pose-driver.ts` bone names, no UVs/materials | model assets 4.5 GB | Apache-2.0 | decided |
| coal | `collision_terms.py` | KEEP OWN | capsule distances equal to 2.6e-13 m on 9,327 pairs, 4.5× slower, tapered garment segments not expressible | 9 packages / 311 MB | BSD-3 | decided |
| colour-science | looks calibration | KEEP OWN | CIEDE2000 bit-identical, ~41 lines replaceable for 94 MB; Lab comes from cv2 and cv2 stays | 94 MB | BSD-3 | decided |
| jolt-version | web cloth on jolt-physics 1.1.2 | KEEP OWN | 1.1.2 (2026-11-21) is already the newest release | 0 | MIT | decided |
| rfdetr-seg | `person_masks.py` | KEEP OWN | held-out colour deviation 14.429 vs 14.433 (near, 19 players), 21.555 vs 21.556 (far, 8); needs 10 %; no mask vs own mask differs 0.07 %; faster (24-33 vs 52-76 ms per crop), 61 packages / 5.8 GB env | 61 | Apache-2.0 (own YOLO weights AGPL-3.0) | decided |
| sam3-masks | `person_masks.py`, `looks_*.py` | BLOCKED | `facebook/sam3` is gated with manual approval by Meta; the account on this machine gets 403; nothing measured | torch stack | SAM License (not read, visible after access) | blocked |
| synloc-keypoint | box foot point in `track_players.py` | NOT RUNNABLE | models only after registration at research.spiideo.com; stand-in (hip keypoint + height prior) beats box point in 3 of 4 cases but is 1.41 m vs 0.35 m own on scene 722 lens 1, so class C fails; not the real model | 0 | Spiideo/mmpose Apache-2.0, data and weight terms unread | not runnable |
| wasb-sbdt | `veo_ball.py` | KEEP OWN | alone worse than own chain; as gap filler adds +10 (705) / +45 (722) frames of which 25-56 % show the ball vs own 48 of 48; hurts 705 in every setting; one-reader eye check, no `ball_eval` reference | 0 beyond torch | code MIT, weight and data terms unknown | decided |
| parseq-jersey | `jersey_reader.py` | KEEP OWN | crop level 20 % correct / 4.9 % wrong vs own 65 % / 3.7 %; per player 10 of 11 correct (1 wrong) vs 14 of 14; truth read by eye, own net partly trained on these scenes | torch | Apache-2.0 | decided |
| soccertrack-v2 | whole own tracking chain | KEEP OWN | one validation match gives an external comparison, not a measured improvement over the own chain; IDF1 0.253, 23.5 tracks/player, team right 46.9 %, 0 of 2 goalkeepers | 0 (data CC BY 4.0, gated) | data CC BY 4.0, code MIT | decided |
| human3r | `veo_body.py` | KEEP OWN | no group improves: 705 far planted jog 0.194 → 0.161, near 0.353 → 0.276; no person in 34 % of far crops; peak 4.96 GiB | torch stack | CC BY-NC-SA 4.0 (CUT3R) + NAVER non-commercial, needs SMPL-X | decided |
| wham | `veo_body.py` | KEEP OWN | far planted jog 705 0.194 → 0.314 (64 % of gap) but tie on nah (0.339 → 0.341) and worse jitter and planted share on near players; far-only variant not tested | torch stack | MIT code, SMPL, AGPL YOLOv8 weights bundled | decided |
| tram | `veo_body.py` | NOT RUNNABLE | VIMO checkpoint behind Google sign-in; nothing measured | torch stack | MIT code, SMPL | not runnable |
| gvhmr | `veo_body.py` | NOT RUNNABLE | three checkpoints refused by Drive quota on three attempts; environment and driver prepared (about 1-2 h once files arrive) | torch stack | Zhejiang University non-commercial, SMPL-X | not runnable |
| prompthmr | `veo_body.py` | NOT RUNNABLE | Drive quota on the checkpoint, BEDLAM2 weights behind the MPG login; no environment built (about 3 h) | torch stack, conda | Meshcapade non-commercial | not runnable |
| sapiens2 | keypoints, `person_masks.py` | KEEP OWN | 2D only (no 3D, no SMPL), far 0.0135 vs 0.0146 body heights (SAM) at 20× compute (727 vs 35.6 ms); masks 21.586 vs 21.557, merge neighbours | torch stack, 15 GB | Meta sapiens2-license (use restrictions on identification and biometrics) | decided |
| cleanmdm | foot planting, gait | NOT RUNNABLE | paper without code or weights (searched again 2026-12-12); own numbers on 12 scenes recorded | n/a | none | not runnable |
| physhmr | foot planting, gait | BLOCKED | needs GVHMR and TRAM output as input; shipped smoke test not run; environment and checkpoints ready; expected KEEP OWN (argued from protomotions) | Isaac Gym, py3.8 env | no licence file; Isaac Gym proprietary; SMPL | blocked |
| protomotions | foot planting, gait | KEEP OWN | 35 runs on our poses, 1 completed; where walkers survived joint-range excess 24-32 % vs 0-0.3 %; 2.5 s wall per clip-second; shipped pack 10/10 at 4.4 cm | 1.7 GB venv | Apache-2.0 code, NVIDIA Open Model License weights | decided |
| contourcraft | `template_cloth.py` (offline) | KEEP OWN | hem 14.6 cm p95 from bound place vs 1.6 cm; stretch up to 65.9 % vs 14.8 %; 130-150× the cost; better only on shirt-inside-body and loose drape; a distance-clamped hero mode is the untried idea | torch stack | MIT code, weights and data unstated, SMPL-derived | decided |
| newton-cloth | `template_cloth.py` (offline) | KEEP OWN | VBD garment 9.0 m from player, stretch 665-2024 %, XPBD exploded; about 800× cost; our setup in the time box, not a limit of the tool | warp env | Apache-2.0 | decided |
| qwen-image-edit | `photo_ai.py` | KEEP OWN | own rating 72.5 vs Sunburst 90.3; 106-150 s per image (Q4_K_S, Lightning 4-step); text wrong on 4 of 4 back views; full-precision hosted model not measured | torch stack | Apache-2.0 | decided |
| flux2-klein | `photo_ai.py` | KEEP OWN | own rating 73.7 vs 90.3 (stored judge); about 10 s per image, $0; club text misspelled on all back views; 5 of 6 cases give the same boy; realism better than Sunburst; paid judge not run | torch stack | Apache-2.0 (4B) | decided |
| seedvr2 | far-crop textures | KEEP OWN | held-out colour deviation +6.7 % worse (needs -10 %); invents face and printed marks; 3B Q4 only, scene 705 | torch stack | Apache-2.0 | decided |
| real-esrgan | far-crop textures | KEEP OWN | +0.4 to +2.6 %, no gain | torch | BSD-3 | decided |
| basicvsr | far-crop textures | KEEP OWN | -0.2 % mean (noise), faithful 43 dB, no gain; saw 4× the frames | torch | Apache-2.0 | decided |
| ic-light | `light_grade.py` | KEEP OWN | CIEDE2000 28.7-30.7 vs the video; repaints the crop (kit turns grey); run without cut-out | torch stack | repo Apache-2.0, weights unclear | decided |
| marigold-iid | `light_grade.py` | KEEP OWN | albedo spread 5.9 / 17.6 / 12.4 vs raw 3.6 / 10.0 / 8.5, 5.7-14.3 ΔE from video colour | torch | OpenRAIL++-M | decided |
| diffusionlight | `light_estimate.py` | KEEP OWN | agrees with own estimate (overcast), own pitch ΔE already 2.63 vs threshold 3.0; one scene; 7.5 GiB peak | torch | MIT, SDXL OpenRAIL++-M | decided |
| insightface-id | `face_*.py` | KEEP OWN | identity not recoverable from far crops (same-scene AUC 0.594); generators not run | onnx stack | code MIT, models non-commercial | decided |
| codeformer | `face_*.py` | KEEP OWN | identity AUC 0.594 → 0.494, sharpness ×100, face drifts from the patch | torch | S-Lab non-commercial | decided |
| supir | `face_*.py` | NOT RUNNABLE | needs at least 12 GB (plus 16 GB captioner) vs 8 GB card; not attempted | torch stack | non-commercial | not runnable |

Reading notes: one scene or two scenes with 3-11 events cannot carry more than "not clearly better"; every KEEP OWN row
above is a tie or a loss against the thresholds in `register.md`, never a proof that the candidate is bad elsewhere.
Calibration candidates were given rectilinear views rendered with our own lens model, which favours them; they still lost.
Candidate parameters for the trackers were picked on the same two scenes, which also favours them.

## Not yet measured (group C)

| id | own component | group | licence | state |
|---|---|---|---|---|
| cosmos-transfer | fidelity of the rendered clip | C | NVIDIA Open Model License (commercial allowed, notices) | blocked: awaiting budget |
| wan-vace | fidelity of the rendered clip | C | Apache-2.0 | blocked: awaiting budget |
| ltx-control | fidelity of the rendered clip | C | free under USD 10M revenue | blocked: awaiting budget |
| light-a-video | tools/light_grade.py | C | Apache-2.0 code on IC-Light and a video backbone | blocked: awaiting budget |
| hunyuan-video | fidelity of the rendered clip | C | licence excludes EU, UK and South Korea; recorded, not a filter | blocked: awaiting budget |
| seedvr2-hosted | tools/looks_eval.py, hero clips | C | Apache-2.0 | blocked: awaiting budget |

Decision for each: pending. Group C needs an approved spending limit (`records/README.md`) and a fixed clip set (T053); nothing has been spent.

## Camera dependence of the verdicts

All measurements used one capture setup: the Veo panorama camera (two stitched lenses, players 60-85 px tall, median 61 px on scene 705)
and, for SoccerTrack v2, its own stitched panorama. Other cameras are planned, so a verdict is only as portable as the measure behind it.

| Kind | Candidates | Reading |
|---|---|---|
| Independent of the camera | kloppy, databallpy, floodlight, mplsoccer, mhr-glb-export, coal, jolt-version, three-r187, pmndrs-postprocessing-n8ao, gltf-transform, spark-splat-stadium, export-frame-clock, colour-science, contourcraft, newton-cloth, protomotions, polyhaven-hdri (a rendering choice, checked against one video) | The verdict stands for any camera. |
| Depends on the pitch view and player size | roboflow-trackers, gta-link, pitch-space-nms, synloc-keypoint, wasb-sbdt (ball size in pixels), rfdetr-seg, sam3-masks, parseq-jersey (digit height), roboflow-sports-team, soccertrack-v2, tvcalib, pnlcalib (they expect broadcast-like views and lost on our rectilinear renders of the panorama) | Re-measure on each new camera before keeping the verdict. A KEEP OWN here means "not better on the panorama". |
| Depends on how many pixels a player has | human3r, wham, tram, gvhmr, prompthmr, sapiens2 (built for larger people, tested on 61 px players), seedvr2, real-esrgan, basicvsr (need far crops by design), insightface-id, codeformer, supir (faces are unreadable at panorama distance, AUC 0.594) | The likeliest to flip with closer cameras. Re-measure first when a camera puts players above about 150 px. |
| Mostly independent, input quality matters | qwen-image-edit, flux2-klein, ic-light, marigold-iid, diffusionlight, anny, cleanmdm, physhmr | Re-check when the crops or the light estimate change. |

How to carry this forward: the measures are scripts, not one-off numbers (`detector_bench.py`, `line_check.py`, `looks_eval.py`, `motion_report.py`,
`jersey_eval.py`, `photo_ai_bench.py`, `tools/eval_register_check.py`), and the candidate environments sit under `data/work/eval/<id>/`. A re-measure
on a new camera reuses the same record format and the same thresholds, with the scene list swapped. The README already limits the detector
ranking to the panorama for the same reason.

## Open and provisional

- `polyhaven-hdri` remains KEEP OWN because its one-scene, one-moment result does not meet the two-scene gate or document all viewer tests; the choice of image matters (`belfast_open_field` only reaches 16.43).
- `tvcalib` remains measuring until its depth and across medians use the same in-view spots for candidate and own camera on both lenses.
- `spark-splat-stadium` depends on `three-r187`.
- Feature 030 moved the viewer to three 0.187.0 (`specs/030-three-r187-upgrade/look-decision.md`): the owner judged the look blind and saw no systematic preference; the bloom blur of 0.170 was kept. `spark-splat-stadium` can now be taken up as its own feature.
- Not testable on stored detections: the SynLoc form of pitch-space NMS (needs raw detector output and the SynLoc models).
- Owner steps that unblock a measurement: accept the SAM licence for the Hugging Face account on this machine (`sam3-masks`, about 1 h), register at research.spiideo.com for the SynLoc models (`synloc-keypoint`).
- Google Drive quota: `gvhmr`, `prompthmr`, `tram` weights can be retried later or downloaded in a browser; PromptHMR also needs the BEDLAM2 weights behind the MPG login. `physhmr` then needs the GVHMR and TRAM output.
- `soccertrack-v2` follow-ups named in its record: a fitted camera for stitched panoramas, a kit-colour step without a fixed palette, a second match (M7 or M9).
- Borderline readings to challenge: `soccertrack-v2` (external benchmark only; it does not qualify as a COMPLEMENT under FR-007); `wham` (far planted share gain on one scene with higher jitter; a far-players-only complement was not tested), `contourcraft` (the distance measure punishes any free drape; a hero-clip mode with a distance clamp is untried), `wasb-sbdt` (scaled tiles on scene 722, where the own chain finds a third of the frames), `rfdetr-seg` (masks barely move the colour measure), `pmndrs-postprocessing-n8ao` (speed against edge quality).
- Weaknesses of the evidence: ball counts and jersey truth are one reader's eye check; `flux2-klein` and `qwen-image-edit` scores are own ratings, the paid judge did not run; the super-resolution trio ran on scene 705 with the 3B model only; IC-Light ran without a cut-out; `fidelity_*.py` renders were not run for the body candidates.

## Licence ledger (winners only)

Licences below were read from licence files by the evaluators; nothing here forbids our use.

| winner | licence | what to do | cost |
|---|---|---|---|
| Spark 2.4.0 | MIT | keep notice | none |

Re-read the licence files of every winner again before an adoption feature merges (T057).

## Dependency count

- Today: `web/package.json` has 21 dependencies and 6 devDependencies; `requirements-test.txt` pins 6 entries; each tool environment of the README comes on top.
- After adopting the sole measured COMPLEMENT, Spark: +1 dependency if it is taken up. No project dependency is added by this evaluation.
- Candidates tested and rejected would have added: 2 + ~29 (trackers), 71 (team assignment), 13 (kloppy), 9 (coal), plus torch environments for the calibration and body candidates.
