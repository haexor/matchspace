---

description: "Task list for feature 029 library evaluation"
---

# Tasks: Library evaluation

**Input**: Design documents from `specs/029-library-evaluation/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, quickstart.md

**Tests**: Only for the two code changes (the completeness check and the tracker hook). Evaluations produce records, not product code.

**Organization**: By user story. Groups: **A** needs no graphics card, **B** needs the card (the owner frees it; do not start before), **C** needs a rented card or paid service (do not start before the owner approves a spending limit).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on an unfinished task)
- **[Story]**: US1 register, US2 group A, US3 group B, US4 group C, US5 summary
- Every record task: create the candidate's own environment under `data/work/eval/<id>/` (never `.venv`), pin version and checkpoint, measure
  with the baseline named in the register, write `specs/029-library-evaluation/records/<id>.md` in the format of `data-model.md`, and
  set the register row's state. Every record ends in ADOPT / COMPLEMENT / KEEP OWN (or NOT RUNNABLE / BLOCKED with the reason). The
  threshold of the register row decides; ties are KEEP OWN. Licence is recorded, never a reason to skip.

## Phase 1: Setup

- [X] T001 Create `data/work/eval/` (git-ignored, check with `git check-ignore`) and note in `specs/029-library-evaluation/records/README.md` how a record is named (`<id>.md`) and where a candidate environment lives
- [X] T002 [P] Confirm the baseline inputs exist and write their paths relative to the repository into `specs/029-library-evaluation/records/README.md`: Metrica sample (`data/raw/metrica/`), detections and cameras of scenes 705 and 722 (`data/work/`), the 2026-11-28 detector numbers (README "Detector comparison")

---

## Phase 2: Foundational (blocks the stories)

- [X] T003 [P] Write `tests/test_eval_register_check.py`: a register with an empty threshold, a row without record, a record without decision, a missing licence entry, and a row marked excluded for its licence each make the check fail; a complete set passes
- [X] T004 Implement `tools/eval_register_check.py SPEC_DIR` per `data-model.md` (reads `register.md`, `records/*.md`, `summary.md`; exit 1 with one line per problem; accepts states `registered`, `measuring`, `decided`, `not runnable`, `blocked: <reason>`)
- [X] T005 [P] Write `tests/test_detector_bench_tracker.py`: `--tracker own` selects `track_players.track`, an unknown name fails with the list of known names, a registered name is called with the filtered detections and the camera
- [X] T006 Extend `tools/detector_bench.py` `cmd_measure` (line 103) with `--tracker NAME` (default `own`); trackers register by name in a small dict in the same file; the printed table is unchanged for `own` (compare with the 2026-11-28 README numbers)

**Checkpoint**: check and tracker hook are tested; `python -m unittest` for the two new tests passes.

---

## Phase 3: User Story 1 - One register, rules fixed before measuring (P1)

**Goal**: every candidate registered with its threshold before the first measurement.

**Independent test**: `tools/eval_register_check.py specs/029-library-evaluation` reports no register problem (it will still list missing records).

- [X] T007 [US1] Create `specs/029-library-evaluation/register.md` with the table header from `data-model.md` and the group A rows. Data and analysis: `kloppy` (own `tools/convert_metrica.py`), `databallpy` and `floodlight` (own `tools/game_analysis.py`, `tools/player_rating.py`), `mplsoccer` (own plots, if any; else feasibility only). Tracking: `roboflow-trackers` (ByteTrack, BoT-SORT, OC-SORT against `tools/track_players.py`), `gta-link` (against `tools/identity_link.py`), `pitch-space-nms` (SynLoc idea against `tools/detector_fusion.py`), `roboflow-sports-team` (SigLIP + UMAP + KMeans against `tools/team_detect.py`). Calibration: `tvcalib`, `pnlcalib` (against `tools/line_check.py`; CPU first, move to B if it cannot run)
- [X] T008 [US1] Add the remaining group A rows to `register.md`. Body and physics: `anny` (own `tools/body_build.py`, `tools/template_build.py`), `mhr-glb-export` (own GLB export), `coal` (own `tools/collision_terms.py` distance queries), `jolt-version` (installed 1.1.2 against the latest release). Rendering and web: `three-r187` (correctness and visual diff on the WebGL renderer, `web/package.json` pins 0.170.0), `pmndrs-postprocessing-n8ao` (own `web/app/lib/scene/postfx.ts`), `gltf-transform` (shipped GLB and texture sizes), `polyhaven-hdri` (current sky), `export-frame-clock` (own `tools/viewer_shot.py --clip` with FFmpeg or mediabunny), `spark-splat-stadium` (feasibility only), `colour-science` (own `tools/looks_calibrate.py`, `tools/skin_video.py`)
- [X] T009 [US1] Add the group B rows. Perception: `sam3-masks` (own `tools/person_masks.py`, `tools/looks_*.py`), `rfdetr-seg` (own `tools/person_masks.py`), `synloc-keypoint` (pelvis/ground keypoint against box foot point, `tools/line_check.py`), `wasb-sbdt` (own `tools/veo_ball.py`, `tools/ball_eval.py`), `parseq-jersey` (own `tools/jersey_reader.py`, `tools/jersey_eval.py`), `soccertrack-v2` (external benchmark for own tracking), `tvcalib-gpu`/`pnlcalib-gpu` only if T007 moved them. Body: `human3r`, `wham`, `tram`, `gvhmr`, `prompthmr`, `sapiens2` against the SAM 3D Body pipeline (`tools/veo_body.py`, `tools/body_pose.py`, `tools/pose_fit.py`), `cleanmdm`, `physhmr`, `protomotions` against `tools/foot_planting.py`, `tools/foot_pose.py`, `tools/gait_*.py`; cloth `contourcraft`, `newton-cloth` against `tools/template_cloth.py` and `web/app/lib/scene/cloth/`
- [X] T010 [US1] Add the remaining group B rows and the group C rows. B, image AI: `qwen-image-edit`, `flux2-klein` (against the `tools/photo_ai.py` winner via `tools/photo_ai_bench.py`), `seedvr2`, `real-esrgan`, `basicvsr` (against `tools/looks_eval.py` on far crops), `ic-light`, `marigold-iid`, `diffusionlight` (against `tools/light_estimate.py`, `tools/light_grade.py`), `insightface-id` (InstantID, PuLID, IP-Adapter-FaceID), `codeformer`, `supir` (measured comparisons against `tools/face_*.py`); B, web frame time: `three-r187-frame-time`, `postprocessing-frame-time` (via `tools/viewer_shot.py --frame-time`). C: `cosmos-transfer`, `wan-vace`, `ltx-control`, `light-a-video`, `hunyuan-video` (hero clips, against the fidelity report of `tools/fidelity_*.py`; hunyuan-video only for reference, its licence excludes our territory), `seedvr2-hosted`
- [X] T011 [US1] For every register row fill `measure`, `threshold` (research R2 default or tighter with a reason), `licence`, `licence_cost` (`unknown` allowed, empty not), `group`, `state: registered`; link the 2026-11-28 detector comparison from the detection-related rows and list only untried variants as new work
- [X] T012 [US1] Run `tools/eval_register_check.py specs/029-library-evaluation`; fix register problems until only missing records remain; commit the register on its own (`docs(029): register all candidates with thresholds before measuring`)

**Checkpoint**: register complete and committed before any measurement (SC-001).

---

## Phase 4: User Story 2 - Evaluations without the graphics card (P1)

**Goal**: group A decided from numbers.

**Independent test**: each group A row has a record with own and candidate numbers on the same inputs and a decision.

### Data and analysis

- [X] T013 [P] [US2] Evaluate `kloppy`: load the Metrica CSVs with kloppy in `data/work/eval/kloppy/`, compare positions, frame rate, coordinate frame and missing data with the output of `tools/convert_metrica.py` (read with `tools/track_file.py`); record in `specs/029-library-evaluation/records/kloppy.md`; also state whether an adapter from our track format to a kloppy dataset is possible without losing what downstream tools need
- [X] T014 [P] [US2] Evaluate `databallpy` in `records/databallpy.md`: run its distance, speed, acceleration and space measures on the same scene folders as `tools/game_analysis.py` and `tools/player_rating.py` (use `tools/track_file.py` output via a kloppy dataset if T013 allows) and compare numbers per player; judge behaviour on noisy video-derived paths
- [X] T015 [P] [US2] Evaluate `floodlight` in `records/floodlight.md` against the same measures as T014
- [X] T016 [P] [US2] Evaluate `mplsoccer` in `records/mplsoccer.md`: check whether any own plot exists (graphify query "heatmap pitch plot"); if none, feasibility record only (draw one player heatmap from a scene)

### Tracking

- [X] T017 [US2] Register the candidate trackers in `tools/detector_bench.py` as adapters that run in their environment (subprocess or import of a prepared path) and return tracks in the own result form; add one test case to `tests/test_detector_bench_tracker.py` for the adapter contract
- [X] T018 [P] [US2] Evaluate `roboflow-trackers` (ByteTrack, BoT-SORT, OC-SORT) on scenes 705 and 722 with `detector_bench.py measure --tracker ...` at the same thresholds as 2026-11-28; record coverage, purity, identity switches and run time in `records/roboflow-trackers.md`
- [X] T019 [P] [US2] Evaluate `gta-link` as a track-linking step after the own tracking and next to `tools/identity_link.py` on the same scenes (`jersey_eval.py` reference metrics); record in `records/gta-link.md`
- [X] T020 [P] [US2] Evaluate `pitch-space-nms` (suppression in metres on the ground plane, SynLoc rank 3) as a variant of `tools/detector_fusion.py` on the stored detections; record in `records/pitch-space-nms.md`
- [X] T021 [P] [US2] Evaluate `roboflow-sports-team` clustering on stored player crops against `tools/team_detect.py` on the scenes' known teams; record in `records/roboflow-sports-team.md`

### Calibration

- [X] T022 [P] [US2] Evaluate `tvcalib` on CPU: run it on the stored background images of the Veo panorama lenses and compare the resulting camera with `tools/veo_camera.py` using `tools/line_check.py` numbers; record in `records/tvcalib.md`; if it cannot run on CPU set the state to `blocked: needs card` and keep the row for group B
- [X] T023 [P] [US2] Same for `pnlcalib` in `records/pnlcalib.md`

### Body, physics and colour

- [X] T024 [P] [US2] Evaluate `anny` on CPU: fit the model to the stature and limb lengths of youth players from the stored poses and compare with the template reshaping of `tools/body_build.py` and `tools/body_girth.py` (stature, limb lengths, silhouette against `tools/fidelity_measure.py` masks where possible); record in `records/anny.md`
- [X] T025 [P] [US2] Evaluate `mhr-glb-export`: export one MHR body with the candidate exporter and diff against the own GLB export (joint names, skinning, size, loading in the viewer through `tools/viewer_shot.py`); record in `records/mhr-glb-export.md`
- [X] T026 [P] [US2] Evaluate `coal` against `tools/collision_terms.py` distance queries on the 15 corrected scenes: same distances within tolerance, run time, lines replaced; record in `records/coal.md`
- [X] T027 [P] [US2] Check `jolt-version`: installed `jolt-physics` 1.1.2 against the latest JoltPhysics.js release and which features it exposes (vertex radius, skinning constraints, double-sided faces); if a newer version exists test the cloth report (`web/app/lib/scene/cloth/cloth-report-run.ts`) in the throwaway worktree; record in `records/jolt-version.md`
- [X] T028 [P] [US2] Evaluate `colour-science` against the own colour maths in `tools/looks_calibrate.py` and `tools/skin_video.py` (same Lab and CIEDE2000 values on a set of colours; lines replaced); record in `records/colour-science.md`

### Web and export (throwaway worktree `.worktrees/029-eval-web`, created from this branch, deleted at the end; see research R7)

- [X] T029 [US2] Create `.worktrees/029-eval-web` (`git worktree add .worktrees/029-eval-web -b 029-eval-web 029-library-evaluation`); in it establish the baseline: `pnpm -C web test`, `typecheck`, `lint`, and viewer images of scenes at fixed times with `tools/viewer_shot.py` (software GL is enough for correctness)
- [X] T030 [US2] Evaluate `three-r187` in the throwaway worktree on the WebGL renderer: upgrade, fix breakages, run the tests, take the same images, diff them against the baseline (frame by frame, list visible changes), count files with `onBeforeCompile` that needed changes; record in `records/three-r187.md` (frame time later, T044)
- [X] T031 [US2] Evaluate `pmndrs-postprocessing-n8ao` against `web/app/lib/scene/postfx.ts` in the throwaway worktree on top of the best three version from T030: same images, quality diff of ambient occlusion and edges, lines replaced; record in `records/pmndrs-postprocessing-n8ao.md`
- [X] T032 [P] [US2] Evaluate `gltf-transform` (meshopt, KTX2) on `web/models/player/` and a player texture atlas: size before and after, load check in the viewer; record in `records/gltf-transform.md`
- [X] T033 [P] [US2] Evaluate `polyhaven-hdri` overcast maps against the current sky (`web/app/lib/scene/` sky and `tools/light_estimate.py`): same scene, images side by side; record in `records/polyhaven-hdri.md`
- [X] T034 [P] [US2] Evaluate `export-frame-clock`: render a short clip with `tools/viewer_shot.py --clip` against a frame-clock plus FFmpeg route and a mediabunny route; check determinism (two runs give the same frames), speed, codec availability; record in `records/export-frame-clock.md`
- [X] T035 [P] [US2] Evaluate `spark-splat-stadium` as feasibility only (load a splat in a throwaway page next to the stadium); record in `records/spark-splat-stadium.md`
- [X] T036 [US2] Remove the throwaway worktree (`git worktree remove .worktrees/029-eval-web`, delete its branch) after T030 to T035 are recorded; verify `git diff main -- web/package.json web/pnpm-lock.yaml` on this branch is empty

**Checkpoint**: group A decided or blocked with a reason.

---

## Phase 5: User Story 5 - Decisions, dependency cost and licence ledger (P1)

**Goal**: one readable table of all decisions and a licence ledger for winners; re-run after groups B and C.

**Independent test**: `tools/eval_register_check.py specs/029-library-evaluation` passes for every candidate that has a record, and `summary.md` has a row for each.

- [X] T037 [US5] Create `specs/029-library-evaluation/summary.md` with the decision table (id, own component, decision, one line of numeric evidence, dependencies added, licence, state) from the group A records, the licence ledger (winners only: licence read from the licence files, what it forbids, what to do or buy, cost) and the dependency count today (from `web/package.json`, `requirements-test.txt`, `flake.nix`, the per-tool environments named in the README) and after adopting all winners
- [X] T038 [US5] Run `tools/eval_register_check.py specs/029-library-evaluation`; fix until only open group B and C rows remain as `blocked`; commit records and summary (`docs(029): group A evaluation records and summary`)

---

## Phase 6: User Story 3 - Candidates on the graphics card (P2)

**Goal**: group B decided. **Do not start before the owner says the card is free.** First check `nvidia-smi` shows enough free memory.

**Independent test**: each group B row has a record with the existing body, gait, fidelity, ball, jersey or image numbers for own and candidate on the same scenes, split by player distance where relevant.

### Perception

- [ ] T039 [P] [US3] `sam3-masks` and `rfdetr-seg` against `tools/person_masks.py` with `tools/looks_eval.py measure --masks` and the fidelity mask matching; records in `records/sam3-masks.md`, `records/rfdetr-seg.md` (open: sam3-masks awaits Hugging Face access (rfdetr-seg done))
- [X] T040 [P] [US3] `synloc-keypoint`: pelvis and ground-point keypoints as foot point on scenes 705 and 722 against box foot points, scored with `tools/line_check.py` (depth and across errors); record in `records/synloc-keypoint.md`
- [X] T041 [P] [US3] `wasb-sbdt` as ball candidate generator through `tools/detector_bench.py ball-merge` and `tools/ball_eval.py`; record in `records/wasb-sbdt.md`
- [X] T042 [P] [US3] `parseq-jersey` recogniser against `tools/jersey_reader.py` with `tools/jersey_eval.py`; record in `records/parseq-jersey.md`
- [X] T043 [P] [US3] `soccertrack-v2` as external benchmark: run the own detection and tracking on its panorama video and score identity, team and role with its ground truth (noting its grid quantisation and interpolated ball); record in `records/soccertrack-v2.md`
- [X] T044 [US3] Frame time on the card (`tools/viewer_shot.py --prime --headed --no-vsync --windows 5`, as in the laptop notes): baseline viewer, `three-r187` and `pmndrs-postprocessing-n8ao` in a recreated throwaway worktree; fill the frame-time rows in `records/three-r187.md`, `records/pmndrs-postprocessing-n8ao.md`
- [X] T045 [P] [US3] `tvcalib` and `pnlcalib` on the card if T022 or T023 were blocked; update their records

### Body and motion

- [X] T046 [P] [US3] World-grounded pose alternatives `human3r`, `wham`, `tram`, `gvhmr`, `prompthmr`, `sapiens2` on the same close and far players as the SAM 3D Body pipeline; measure with `tools/motion_report.py` (joint-range violations, contact slip, planted share), `tools/fidelity_*.py`, split by player distance; one record each in `records/<id>.md`
- [ ] T047 [P] [US3] Motion refinement `cleanmdm`, `physhmr`, `protomotions` against `tools/foot_planting.py`, `foot_pose.py`, `gait_*.py` on the scenes the 027 and 028 reports use (`tools/gait_report.py`, `tools/nature_report.py`); one record each (open: physhmr needs GVHMR and TRAM output (cleanmdm, protomotions done))
- [X] T048 [P] [US3] Cloth `contourcraft` and `newton-cloth` against `tools/template_cloth.py` and the browser cloth on `web/app/lib/scene/cloth/` using the cloth report (`cloth-report-run.ts`); one record each

### Image AI

- [X] T049 [P] [US3] `qwen-image-edit` and `flux2-klein` in `tools/photo_ai_bench.py` (`prepare`, `run`, `judge`, `costs`) on the existing cases against the present winner; records with quality and cost per game; flag invented detail separately
- [X] T050 [P] [US3] `seedvr2`, `real-esrgan`, `basicvsr` on far crops with `tools/looks_eval.py` held-out frame measure; records; flag invented detail
- [X] T051 [P] [US3] `ic-light`, `marigold-iid`, `diffusionlight` against `tools/light_estimate.py` and `tools/light_grade.py` with the fidelity colour measure (`tools/fidelity_measure.py`); records
- [X] T052 [P] [US3] `insightface-id`, `codeformer`, `supir` as measured comparisons against the `tools/face_*.py` results (identity kept, invented features, cost); records; note the privacy side (faces of minors) in each

**Checkpoint**: group B decided, blocked or not runnable with reasons.

---

## Phase 7: User Story 4 - Rented card or paid service (P3)

**Goal**: group C decided. **Do not start before the owner approves a spending limit; record the limit in `records/README.md`.**

- [ ] T053 [US4] Choose a fixed set of 3 to 5 short close-up clips (list in `records/README.md`), render their depth, normal, segmentation and pose passes once
- [ ] T054 [P] [US4] `cosmos-transfer`, `wan-vace`, `ltx-control` on the clip set on a rented card; record cost and run time per clip, fidelity against the video with `tools/fidelity_*.py`, side by side for the owner, invented detail; one record each
- [ ] T055 [P] [US4] `seedvr2-hosted` on the same clips; record cost per clip
- [X] T056 [US4] If no limit has been approved, set all six group C rows to `blocked: awaiting budget`, create one blocker record per candidate naming the blocker and unblock condition, and spend nothing

---

## Phase 8: Polish and cross-cutting

- [X] T057 Update `specs/029-library-evaluation/summary.md` from all records (T037 again for groups B and C), including the final dependency count and the licence ledger re-read from the licence files of every winner
- [X] T058 Run `tools/eval_register_check.py specs/029-library-evaluation` and `python -m unittest` for the two new tests; run the quickstart steps 1 to 4
- [X] T059 Check `git diff main -- web/package.json web/pnpm-lock.yaml requirements-test.txt flake.nix flake.lock` is empty (SC-004)
- [X] T060 Add a short note to `README.md` and update `tools/detector_bench.py`'s header with `--tracker`
- [X] T061 Open the pull request from `029-library-evaluation` (no squash merge; conventional commits; no agent mention in commits or the description) (PR #103)
- [ ] T062 [P] [US4] `light-a-video` on the fixed clips; measure relighting consistency over time against `tools/light_grade.py`, record the component licences and cost per clip
- [ ] T063 [P] [US4] `hunyuan-video` on the fixed clips; measure fidelity and invented detail, record the territory restriction and cost per clip without excluding it from evaluation
- [X] T064 [US2] Reassess earlier YOLO26, SAHI and RF-DETR measurements from the README, add one record per candidate, and do not repeat already measured variants
- [ ] T065 [US2] Re-measure TVCalib with depth and across medians on matching spots, separately for both lenses, before deciding its class C result
- [ ] T066 Refresh the summary and completeness check after the newly registered and re-opened evaluations are complete

---

## Dependencies and order

- Phase 1 → Phase 2 → Phase 3 (register must be committed before any measurement) → Phase 4 → Phase 5.
- Phase 6 needs the owner's go for the card; Phase 7 needs the owner's approved limit. Both may start in any order after Phase 5; Phase 8 last.
- Inside Phase 4 the `[P]` tasks are independent (separate environments and records). T017 before T018 to T020; T029 before T030 to T035; T030 before T031; T036 last.
- T044 needs T030 and T031 in a recreated worktree.

## Parallel example (Phase 4)

T013, T014, T015, T016, T024, T025, T026, T027, T028, T032, T033, T034, T035 can run at the same time, each as its own piece of work with its own environment.

## Implementation strategy

1. Phases 1 to 3 first: the register and its thresholds are the MVP (User Story 1).
2. Phase 4 and 5: the first real answers on "are we reinventing the wheel", no card needed.
3. Stop and report. Phases 6 and 7 only on the owner's word. Every decision stays with the register's rule; "keep own" is a full result.
