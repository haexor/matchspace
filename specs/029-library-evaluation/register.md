# Candidate register

Written before the first measurement (FR-002). Thresholds may be tightened per candidate with a reason, never loosened after measuring.
Licence is recorded and never a reason for any state (FR-003). Licences are as stated by the research (`research-report-de.md`, partly
secondary sources); the winners' licences are re-read from the licence files in `summary.md`.

Groups: **A** needs no graphics card, **B** needs the card (the owner frees it), **C** needs a rented card or paid service (needs an
approved spending limit). Noise floor: one to two points on two scenes (README 2026-11-28); a gain must exceed it and hold on at least
two scenes. Ties are KEEP OWN.

## Threshold classes

- **P** perception (tracking, identity, ball, jersey, team): coverage and purity at least +3 points on both scenes, or at least 30 %
  fewer identity switches, and no other of these measures worse by more than 1 point. For jersey numbers: correct numbers at least +5
  points with wrong numbers not higher.
- **C** calibration and ground position: median ground-position error (`tools/line_check.py`, depth and across) at least 20 % lower
  than the own value, on both lenses.
- **M** masks and textures: colour deviation on held-out frames (`tools/looks_eval.py`) at least 10 % lower, or equal with fewer own
  lines; invented edges or detail count against.
- **B** body, gait, cloth: the existing report numbers (joint-range violations, contact slip, planted share, fidelity, cloth report)
  improve by at least a quarter of the remaining gap to the target of the feature that set it (027, 028, 025), on near and on far
  players, with nothing else worse.
- **S** swap-in of plumbing (converters, metrics, geometry, compression, colour maths): same outputs within the tolerance of the measure
  and fewer own lines or special cases removed; otherwise keep own.
- **R** rendering and web: all viewer tests pass, no unintended visible change in the frame-by-frame diff, and either a quality gain the
  owner judges better or maintenance saved; frame time on the NVIDIA card not worse than +10 %.
- **E** export: two runs give identical frames, speed not worse, fewer own lines or special cases.
- **I** image AI and texture models: the project's judge score at least equal to the present winner at no more than the same cost per
  game, or at least +10 % judge score at no more than 1.5 times the cost; invented detail flagged and counts against.
- **X** hero clips (rented card): the owner prefers it in a side-by-side viewing and the fidelity measures are not worse; cost and run
  time per clip are recorded for the decision.
- **F** feasibility or benchmark role: it runs on our data and yields a result worth a follow-up feature (or becomes the standing
  external benchmark); otherwise keep own / not runnable.

## Register

| id | area | own | baseline | measure | threshold | group | licence | licence_cost | state |
|---|---|---|---|---|---|---|---|---|---|
| kloppy | data | tools/convert_metrica.py | Metrica sample (`data/raw/metrica/`) | positions, frame rate, frame, gaps vs own conversion; adapter feasibility | S | A | BSD-3 | none | registered |
| databallpy | data | tools/game_analysis.py, tools/player_rating.py | scene folders of scenes 705, 722 | per-player distance, speed, acceleration vs own; behaviour on noisy paths | S | A | MIT | none | registered |
| floodlight | data | tools/game_analysis.py, tools/player_rating.py | scene folders of scenes 705, 722 | same measures as databallpy | S | A | MIT | none | registered |
| mplsoccer | data | own plots (if any) | one player heatmap from a scene | feasibility of per-player graphics | F | A | MIT | none | registered |
| roboflow-trackers | tracking | tools/track_players.py | `detector_bench.py measure`, scenes 705, 722, thresholds 0.2/0.3/0.4 (ByteTrack, BoT-SORT, OC-SORT) | coverage, purity, identity switches, run time | P | A | Apache-2.0 | none | registered |
| gta-link | identity | tools/identity_link.py | `tools/jersey_eval.py` reference metrics, scenes 705, 722 | identities per person, wrongly assigned time, switches at least 1 s | P | A | MIT | none | registered |
| pitch-space-nms | tracking | tools/detector_fusion.py | `detector_bench.py measure`, scenes 705, 722 | coverage, purity, switches with suppression in metres on the ground plane | P | A | idea only (SynLoc rank 3); reference code has no licence file | none | registered |
| roboflow-sports-team | tracking | tools/team_detect.py | stored player crops of scenes 705, 722 with known teams | team accuracy, goalkeeper and referee handling | P | A | MIT | none | registered |
| tvcalib | calibration | tools/veo_camera.py, tools/line_check.py | stored background images of the panorama lenses | ground-position error by `line_check.py` | C | A | MIT | none | registered |
| pnlcalib | calibration | tools/veo_camera.py, tools/line_check.py | stored background images of the panorama lenses | ground-position error by `line_check.py` | C | A | GPL-2.0+ code (API: NOASSERTION), weights CC BY 4.0 | unknown: copyleft, would run as separate process; no purchase route known | registered |
| anny | body | tools/body_build.py, tools/body_girth.py, tools/template_build.py | stature and limb lengths of youth players from stored poses | stature, limb lengths, silhouette fit vs template reshaping | B | A | Apache-2.0 (bundled smplx topology non-commercial) | none | registered |
| mhr-glb-export | body | own GLB export of the figure | one MHR body | joint names, skinning, size, loads in viewer | S | A | Apache-2.0 | none | registered |
| coal | physics | tools/collision_terms.py | 15 corrected scenes (026) | signed distances and contact patches within tolerance, run time, lines replaced | S | A | BSD-3 | none | registered |
| jolt-version | physics | web cloth on jolt-physics 1.1.2 | cloth report (`cloth-report-run.ts`) | newer release available; features exposed (vertex radius, skinning constraints, double-sided) | S | A | MIT | none | registered |
| three-r187 | rendering | web viewer on three 0.170.0 (WebGLRenderer) | viewer tests, images of fixed scene times | tests pass, visible changes, files with `onBeforeCompile` needing change | R | A | MIT | none | registered |
| pmndrs-postprocessing-n8ao | rendering | web/app/lib/scene/postfx.ts | same images as three-r187 | ambient occlusion and edge quality, lines replaced | R | A | permissive (Zlib/MIT, verify) | none | registered |
| gltf-transform | rendering | shipped GLB and texture atlases (`web/models/`) | sizes and load check | size before and after, loads in viewer | S | A | MIT | none | registered |
| polyhaven-hdri | rendering | current sky and environment lighting | one scene, images side by side | match to the video lighting (fidelity colour measure) | R | A | CC0 | none | registered |
| export-frame-clock | export | tools/viewer_shot.py --clip | one short clip | determinism of two runs, speed, codec availability (FFmpeg route, mediabunny route) | E | A | FFmpeg LGPL/GPL by build, mediabunny MPL-2.0 | none | registered |
| spark-splat-stadium | rendering | web/app/lib/scene/stadium.js | one splat in a throwaway page | feasibility next to the stadium | F | A | MIT | none | registered |
| colour-science | image | tools/looks_calibrate.py, tools/skin_video.py | a set of colours (Lab, CIEDE2000) | same values within 0.01 dE, lines replaced | S | A | BSD-3 | none | registered |
| sam3-masks | masks | tools/person_masks.py, tools/looks_*.py | `looks_eval.py measure --masks` on far and near players | held-out colour deviation, mask quality on small players | M | B | Meta SAM License (commercial allowed, restrictions, gated) | none known (accept terms) | blocked: needs card |
| rfdetr-seg | masks | tools/person_masks.py | `looks_eval.py measure --masks` | held-out colour deviation | M | B | Apache-2.0 | none | blocked: needs card |
| synloc-keypoint | tracking | box foot point in tools/track_players.py | `line_check.py`, scenes 705, 722 | ground-position error with pelvis and ground keypoints | C | B | reference code no licence file | unknown | blocked: needs card |
| wasb-sbdt | ball | tools/veo_ball.py | `ball_eval.py`, `detector_bench.py ball-merge`, scenes 705, 722 | ball coverage, outliers, contacts found and invented | P | B | MIT | none | blocked: needs card |
| parseq-jersey | identity | tools/jersey_reader.py | `tools/jersey_eval.py` | numbers correct, wrong, unknown | P | B | Apache-2.0 | none | blocked: needs card |
| soccertrack-v2 | tracking | whole own tracking chain | its panorama video and ground truth (grid quantised, ball interpolated) | identity, team, role scores | F | B | data CC BY 4.0, code NOASSERTION | none for data, code unknown | blocked: needs card |
| human3r | body | tools/veo_body.py (SAM 3D Body) | `motion_report.py`, `fidelity_*.py`, near and far players | joint-range violations, contact slip, planted share, fidelity | B | B | no licence stated (SMPL-X bound) | SMPL commercial licence via Meshcapade, price unknown | blocked: needs card |
| wham | body | tools/veo_body.py (SAM 3D Body) | same as human3r | same | B | B | MIT code, SMPL dependency | SMPL commercial licence, price unknown | blocked: needs card |
| tram | body | tools/veo_body.py (SAM 3D Body) | same as human3r | same | B | B | MIT code, SMPL dependency | SMPL commercial licence, price unknown | blocked: needs card |
| gvhmr | body | tools/veo_body.py (SAM 3D Body) | same as human3r | same | B | B | non-commercial (Zhejiang University), SMPL | needs separate agreement, price unknown | blocked: needs card |
| prompthmr | body | tools/veo_body.py (SAM 3D Body) | same as human3r | same | B | B | non-commercial (Meshcapade) | Meshcapade licence, price unknown | blocked: needs card |
| sapiens2 | body | tools/person_masks.py, keypoints | masks and keypoints on near and far players | mask and keypoint quality, as M and B | M | B | Sapiens2 licence (text not read) | unknown | blocked: needs card |
| cleanmdm | gait | tools/foot_planting.py, tools/foot_pose.py, tools/gait_*.py | `gait_report.py`, `nature_report.py` on 027/028 scenes | contact slip, planted share, steps in human range | B | B | not verified | unknown | blocked: needs card |
| physhmr | gait | tools/foot_planting.py, tools/foot_pose.py, tools/gait_*.py | same as cleanmdm | same | B | B | no licence file | unknown | blocked: needs card |
| protomotions | gait | tools/foot_planting.py, tools/foot_pose.py, tools/gait_*.py | same as cleanmdm | same | B | B | Apache-2.0 (SMPL notices) | SMPL commercial licence, price unknown | blocked: needs card |
| contourcraft | cloth | tools/template_cloth.py | cloth report on stored garments | cloth quality offline, run time | B | B | MIT, SMPL dependency | SMPL commercial licence, price unknown | blocked: needs card |
| newton-cloth | cloth | tools/template_cloth.py | cloth report on stored garments | cloth quality offline, run time | B | B | Apache-2.0 | none | blocked: needs card |
| qwen-image-edit | image-ai | tools/photo_ai.py (present winner) | `tools/photo_ai_bench.py` on the existing cases | judge score, cost per game, invented detail | I | B | Apache-2.0 | none (hosted price per call) | blocked: needs card |
| flux2-klein | image-ai | tools/photo_ai.py (present winner) | `tools/photo_ai_bench.py` on the existing cases | judge score, cost per game, invented detail | I | B | Apache-2.0 (4B), non-commercial (9B) | none for 4B | blocked: needs card |
| seedvr2 | image-ai | tools/looks_eval.py far-crop textures | held-out frame measure on far crops | colour deviation, invented detail | M | B | Apache-2.0 | none | blocked: needs card |
| real-esrgan | image-ai | tools/looks_eval.py far-crop textures | held-out frame measure on far crops | colour deviation, invented detail | M | B | BSD-3 | none | blocked: needs card |
| basicvsr | image-ai | tools/looks_eval.py far-crop textures | held-out frame measure on far crops | colour deviation, alignment as texture fusion idea | M | B | Apache-2.0 | none | blocked: needs card |
| ic-light | image-ai | tools/light_estimate.py, tools/light_grade.py | fidelity colour measure | colour error after relighting | I | B | repo Apache-2.0, weights licence inconsistent, v2 non-commercial | unknown | blocked: needs card |
| marigold-iid | image-ai | tools/light_grade.py | albedo on kit crops, fidelity colour measure | colour error, kit colour stability | I | B | CreativeML Open RAIL++-M | none (use restrictions) | blocked: needs card |
| diffusionlight | image-ai | tools/light_estimate.py | environment map vs own estimate, fidelity colour measure | light estimate error | I | B | MIT | none | blocked: needs card |
| insightface-id | image-ai | tools/face_*.py | identity kept, invented features, cost | judge score, invented detail | I | B | non-commercial weights (InsightFace; InstantID, PuLID, IP-Adapter-FaceID) | InsightFace commercial licence, price unknown | blocked: needs card |
| codeformer | image-ai | tools/face_*.py | far face crops | judge score, invented detail | I | B | S-Lab non-commercial | author agreement, price unknown | blocked: needs card |
| supir | image-ai | tools/face_*.py, far crops | far crops | judge score, invented detail | I | B | non-commercial | author agreement, price unknown | blocked: needs card |
| three-r187-frame-time | rendering | web viewer on three 0.170.0 | `viewer_shot.py --frame-time` on the NVIDIA card | frame time vs baseline | R | B | MIT | none | blocked: needs card |
| postprocessing-frame-time | rendering | web/app/lib/scene/postfx.ts | `viewer_shot.py --frame-time` on the NVIDIA card | frame time vs baseline | R | B | permissive (verify) | none | blocked: needs card |
| cosmos-transfer | hero-clip | fidelity of the rendered clip | fixed clip set, fidelity measures plus owner viewing | fidelity vs video, invented detail, cost per clip | X | C | NVIDIA Open Model License (commercial allowed, notices) | rented card cost per clip | blocked: awaiting budget |
| wan-vace | hero-clip | fidelity of the rendered clip | fixed clip set | same | X | C | Apache-2.0 | rented card cost per clip | blocked: awaiting budget |
| ltx-control | hero-clip | fidelity of the rendered clip | fixed clip set | same | X | C | free under USD 10M revenue | none now; paid above revenue limit | blocked: awaiting budget |
| light-a-video | hero-clip | tools/light_grade.py | fixed clip set | relighting consistency over time | X | C | Apache-2.0 code on IC-Light and a video backbone | licences of the parts apply | blocked: awaiting budget |
| hunyuan-video | hero-clip | fidelity of the rendered clip | fixed clip set | same | X | C | licence excludes EU, UK and South Korea | cannot be licensed for our territory; measured for reference only | blocked: awaiting budget |
| seedvr2-hosted | image-ai | tools/looks_eval.py, hero clips | fixed clip set | restoration quality, cost per clip | X | C | Apache-2.0 | hosted price per megapixel | blocked: awaiting budget |
