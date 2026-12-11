# Evaluation summary

Status: group A (no graphics card) evaluated on 2026-12-11. Group B (card) and group C (rented card, paid) are still open
(rows `blocked` in `register.md`). Method, thresholds and noise floor: `register.md`; evidence per candidate: `records/<id>.md`.
Measurements ran on two scenes (705, 722) unless a record says otherwise; the machine was heavily loaded, so timings are
orders of magnitude only. Licence was not a filter (FR-003).

**Result so far: 21 group A candidates, 2 ADOPT, 2 COMPLEMENT, 17 KEEP OWN; two ADOPT/KEEP OWN verdicts are provisional until frame time is measured on the card.**
No dependency has been added to the project by this feature.

## Decision table

| id | own component | decision | evidence | deps added if adopted | licence | state |
|---|---|---|---|---|---|---|
| three-r187 | web viewer on three 0.170 | ADOPT (provisional) | 575 tests pass, 1 shader patch + 3 API fixes; pixels shift by mean 0.3-0.5/255; frame time open | 0 (version bump) | MIT | measuring |
| polyhaven-hdri | current sky/environment light | ADOPT (option per scene) | figure colour ΔE to video 17.92 → 13.56 (shirt 12.20 → 9.70, shorts 24.25 → 15.12), one scene, one moment | 0 (one CC0 asset, 38 lines) | CC0 | decided |
| gltf-transform | shipped GLBs | COMPLEMENT | meshopt: figure GLBs 42.77 → 25.29 MB (-40.9 %), renders at noise floor after a 34-line de-interleave on load | 1 dev tool | MIT (meshoptimizer MIT, ktx-tools Apache-2.0) | decided |
| spark-splat-stadium | `stadium.js` | COMPLEMENT | renders with correct depth next to our stadium, but only on three ≥ 0.180; no multi-view capture to train a splat | 1 (needs three-r187) | MIT | decided |
| pmndrs-postprocessing-n8ao | GTAO/SMAA composer | KEEP OWN (provisional) | AO half drops in (−20/+10 lines) but loses MSAA edges (4.2 % pixels > 8 levels); AA half needs a composer rewrite; frame time open | 2 | Zlib; n8ao file CC0, package.json ISC | measuring |
| export-frame-clock | `viewer_shot.py --clip` | KEEP OWN | no route gives identical frames; own differs ≤ 1 level on ~1 % pixels, fake clock up to 252, mediabunny up to 123 | 0-1 | mediabunny MPL-2.0 | decided |
| roboflow-trackers | `track_players.py` | KEEP OWN | defaults lose 1-3 points coverage (OC-SORT 12-14); best tuned BoT-SORT: 3.3 tracks/player vs 2.1, ties with own after `stitch()` (8, 7 vs 8, 10 switches) | 2 + ~29 | Apache-2.0 | decided |
| gta-link | `identity_link.py` | KEEP OWN | wrongly assigned time 5.1-5.4 vs 4.2 % (705), 14.9-18.6 vs 11.2 % (722); merges up to 3.2 % across teams | torch + OSNet | MIT | decided |
| pitch-space-nms | `detector_fusion.py` | KEEP OWN | within noise at 0.3/0.6/1.0 m on stored boxes; real SynLoc form needs raw detector output | 0 | n/a (method) | decided |
| roboflow-sports-team | `veo_colors.py` team assignment | KEEP OWN | SigLIP 87.2/94.1 % vs own 88.9/91.4 %; 2 of 20 runs collapse to 51-58 %; no referee class; 71 packages, 813 MB | 71 | MIT (SigLIP Apache-2.0, not re-read) | decided |
| tvcalib | `veo_camera.py`, `line_check.py` | KEEP OWN | no usable camera: median error 23-33 m vs own 0.41 m (383 spots) | torch stack | MIT code; submodule/checkpoint licence unstated | decided |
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

Reading notes: one scene or two scenes with 3-11 events cannot carry more than "not clearly better"; every KEEP OWN row
above is a tie or a loss against the thresholds in `register.md`, never a proof that the candidate is bad elsewhere.
Calibration candidates were given rectilinear views rendered with our own lens model, which favours them; they still lost.
Candidate parameters for the trackers were picked on the same two scenes, which also favours them.

## Not yet measured (group B and C)

| id | own component | group | licence | state |
|---|---|---|---|---|
| sam3-masks | tools/person_masks.py, tools/looks_*.py | B | Meta SAM License (commercial allowed, restrictions, gated) | blocked: needs card |
| rfdetr-seg | tools/person_masks.py | B | Apache-2.0 | blocked: needs card |
| synloc-keypoint | box foot point in tools/track_players.py | B | reference code no licence file | blocked: needs card |
| wasb-sbdt | tools/veo_ball.py | B | MIT | blocked: needs card |
| parseq-jersey | tools/jersey_reader.py | B | Apache-2.0 | blocked: needs card |
| soccertrack-v2 | whole own tracking chain | B | data CC BY 4.0, code NOASSERTION | blocked: needs card |
| human3r | tools/veo_body.py (SAM 3D Body) | B | no licence stated (SMPL-X bound) | blocked: needs card |
| wham | tools/veo_body.py (SAM 3D Body) | B | MIT code, SMPL dependency | blocked: needs card |
| tram | tools/veo_body.py (SAM 3D Body) | B | MIT code, SMPL dependency | blocked: needs card |
| gvhmr | tools/veo_body.py (SAM 3D Body) | B | non-commercial (Zhejiang University), SMPL | blocked: needs card |
| prompthmr | tools/veo_body.py (SAM 3D Body) | B | non-commercial (Meshcapade) | blocked: needs card |
| sapiens2 | tools/person_masks.py, keypoints | B | Sapiens2 licence (text not read) | blocked: needs card |
| cleanmdm | tools/foot_planting.py, tools/foot_pose.py, tools/gait_*.py | B | not verified | blocked: needs card |
| physhmr | tools/foot_planting.py, tools/foot_pose.py, tools/gait_*.py | B | no licence file | blocked: needs card |
| protomotions | tools/foot_planting.py, tools/foot_pose.py, tools/gait_*.py | B | Apache-2.0 (SMPL notices) | blocked: needs card |
| contourcraft | tools/template_cloth.py | B | MIT, SMPL dependency | blocked: needs card |
| newton-cloth | tools/template_cloth.py | B | Apache-2.0 | blocked: needs card |
| qwen-image-edit | tools/photo_ai.py (present winner) | B | Apache-2.0 | blocked: needs card |
| flux2-klein | tools/photo_ai.py (present winner) | B | Apache-2.0 (4B), non-commercial (9B) | blocked: needs card |
| seedvr2 | tools/looks_eval.py far-crop textures | B | Apache-2.0 | blocked: needs card |
| real-esrgan | tools/looks_eval.py far-crop textures | B | BSD-3 | blocked: needs card |
| basicvsr | tools/looks_eval.py far-crop textures | B | Apache-2.0 | blocked: needs card |
| ic-light | tools/light_estimate.py, tools/light_grade.py | B | repo Apache-2.0, weights licence inconsistent, v2 non-commercial | blocked: needs card |
| marigold-iid | tools/light_grade.py | B | CreativeML Open RAIL++-M | blocked: needs card |
| diffusionlight | tools/light_estimate.py | B | MIT | blocked: needs card |
| insightface-id | tools/face_*.py | B | non-commercial weights (InsightFace; InstantID, PuLID, IP-Adapter-FaceID) | blocked: needs card |
| codeformer | tools/face_*.py | B | S-Lab non-commercial | blocked: needs card |
| supir | tools/face_*.py, far crops | B | non-commercial | blocked: needs card |
| three-r187-frame-time | web viewer on three 0.170.0 | B | MIT | blocked: needs card |
| postprocessing-frame-time | web/app/lib/scene/postfx.ts | B | permissive (verify) | blocked: needs card |
| cosmos-transfer | fidelity of the rendered clip | C | NVIDIA Open Model License (commercial allowed, notices) | blocked: awaiting budget |
| wan-vace | fidelity of the rendered clip | C | Apache-2.0 | blocked: awaiting budget |
| ltx-control | fidelity of the rendered clip | C | free under USD 10M revenue | blocked: awaiting budget |
| light-a-video | tools/light_grade.py | C | Apache-2.0 code on IC-Light and a video backbone | blocked: awaiting budget |
| hunyuan-video | fidelity of the rendered clip | C | licence excludes EU, UK and South Korea | blocked: awaiting budget |
| seedvr2-hosted | tools/looks_eval.py, hero clips | C | Apache-2.0 | blocked: awaiting budget |

Decision for each: pending (no record yet).

## Open and provisional

- `three-r187-frame-time`, `postprocessing-frame-time`: need the card (group B). A slower frame time turns three-r187 into KEEP OWN; a cheaper N8AO could change the AO verdict.
- `polyhaven-hdri` is one scene and one moment: confirm on more before it becomes the default; the choice of image matters (`belfast_open_field` only reaches 16.43).
- `spark-splat-stadium` depends on `three-r187`.
- Not testable on stored detections: the SynLoc form of pitch-space NMS (needs raw detector output on the card).

## Licence ledger (winners only)

Licences below were read from licence files by the evaluators; nothing here forbids our use.

| winner | licence | what to do | cost |
|---|---|---|---|
| three 0.187 | MIT | keep notice | none |
| @gltf-transform, meshoptimizer | MIT; ktx-tools Apache-2.0 | keep notices | none |
| Spark 2.4.0 | MIT | keep notice | none |
| Poly Haven HDRI | CC0 (licence page; the download has no LICENSE file) | none; note the source | none |

Re-read the licence files of every winner again before an adoption feature merges (T057).

## Dependency count

- Today: `web/package.json` has 21 dependencies and 6 devDependencies; `requirements-test.txt` pins 6 entries; each tool environment of the README comes on top.
- After adopting every winner: +1 devDependency (gltf-transform CLI), +1 dependency if Spark is taken up; three is a version bump; the HDRI is an asset. So at most 29 npm entries, 0 new Python packages.
- Candidates tested and rejected would have added: 2 + ~29 (trackers), 71 (team assignment), 13 (kloppy), 9 (coal), plus torch environments for the calibration and body candidates.
