---
description: "Task list for 032 practice scenes from broadcast footage"
---

# Tasks: Practice Scenes from Broadcast Footage

**Input**: Design documents from `specs/032-broadcast-scenes/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: required by the project rules (every behaviour change has tests, in separate files under `tests/` or next to the viewer code as `*.test.ts`).

**Local only**: every output that shows the broadcast (frames, crops, faces, overlay videos, scenes) goes to `data/work/broadcast/` or `web/data/`, never into git, docs or the PR.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on an unfinished task)
- **[Story]**: US1–US4 of spec.md

## Phase 1: Setup

- [ ] T001 Create the work folders `data/work/broadcast/{den-nor,rma-ala,atm-bet}/` and short links to the three videos there (local, git-ignored); record the scene list `scenes.json` per match with the limits of research.md R1 (Denmark–Norway 50.8–62.9 s, Real–Alavés 230.0–239.9 s, Atlético–Betis 262.5–273.9 s)

## Phase 2: Foundational (blocks all stories)

- [x] T002 [P] Test `tests/test_views.py`: `frame_camera.views` returns `[("left", top half), ("right", bottom half)]` for a Veo camera and `[("main", whole image)]` for a broadcast camera; `frame_camera.at(cam, frame)` projects a known pitch point to the expected pixel and `to_ground` inverts it
- [x] T003 Add `tools/frame_camera.py` (`at`, `views`, `lens_names`, `lens_height`; broadcast camera file with one view per frame, identity map) and the broadcast guard in `veo_camera._prepare` (veo_camera stays below 500 lines)
- [x] T004 [P] Test and change `tools/video_io.py`: `frame_rate(path)` from the video file, Veo constant `30000/1001` only as fallback (`tests/test_video_io_rate.py`)
- [x] T005 Migrate the scene chain from the hard-coded lens halves to `views` and from `VIDEO_FPS` to the file rate: `tools/veo_detect.py`, `tools/veo_keypoints.py`, `tools/veo_feet.py`, `tools/veo_body.py`, `tools/veo_ball.py`, `tools/ball_motion.py`, `tools/ball_gapfill.py`, `tools/ball_output.py`, `tools/scene_boxes.py`, `tools/scene_keypoints.py`, `tools/scene_poses.py`, `tools/scene_reference.py`, `tools/scene_overlay.py`
- [x] T006 Migrate the measuring and looks tools to `views`: `tools/fidelity_video.py`, `tools/fidelity_camera.py`, `tools/face_video.py`, `tools/photo_candidates.py`, `tools/keeper_role.py`, `tools/player_samples.py`, `tools/body_girth.py`, `tools/team_text.py`
  - Done: `fidelity_video` (clip layout: frame rate and stacked lenses), `scene_reference.regions` (whole frame), `body_girth`, `keeper_role`, `face_video`, `player_samples` (`tests/test_broadcast_regions.py`).
  - Replaced for broadcast: `photo_candidates` judges sides with a fixed 3D camera and a still background; `tools/broadcast_candidates.py` picks the crops from the 2D keypoints (`tests/test_broadcast_candidates.py`).
  - Not needed: `team_text` averages a club's shared back print; professionals carry their own names, read from the close-ups.
  - Moved to T036: `fidelity_camera` (render camera of the report).
- [x] T007 Regression: rebuild the panorama scene `veo-szene-nah-ki` into a candidate folder and compare with the current one (tracks, poses, meta identical; FR-021); run the full pytest suite

**Checkpoint**: the chain accepts a broadcast camera; panorama scenes unchanged.

**Order (decided 2026-12-19)**: T005–T007 are only needed by US2; US1 (shots and camera) is done first because it is the uncertain part and the MVP.

## Phase 3: User Story 1 - Usable passages and the pitch in every frame (P1) 🎯 MVP

**Goal**: shot lists for the four videos; for each of the three scenes a camera per frame whose projected lines lie on the real lines.

**Independent test**: shot lists checked against the contact sheets; line-overlay video of each scene watched frame by frame; SC-001 numbers printed.

- [x] T008 [P] [US1] Test `tests/test_shot_list.py` on synthetic clips (hard cut, soft transition over 8 frames, constant shot): cuts found at the right frame, shots "cover the video without gap or overlap"
- [x] T009 [P] [US1] Implement `tools/shot_list.py` (contracts/cli.md): hard and soft cuts, kinds `main`/`closeup`/`replay`/`other` from pitch green, median person height and neighbouring transition graphics; `--sheet` writes one contact sheet per shot
- [x] T010 [US1] Run `shot_list.py` on all four videos; check every shot list against the 4 s contact sheets; confirm the three scene limits frame-exactly and update `scenes.json`
- [x] T011 [P] [US1] Draw the camera-independent line code out of `live/calib/extrinsics.py` (`line_mask`, chamfer residuals, `deviations`) into `tools/pitch_lines.py`, with a mask argument and a free focal length; `extrinsics.py` imports it; tests `tests/test_pitch_lines.py` and the existing live tests pass
- [x] T012 [P] [US1] Test and implement `tools/overlay_mask.py`: pixels constant while the camera moves become the graphics mask (`overlay.png`); saturated non-white overlays excluded from the line mask (`tests/test_overlay_mask.py` on a synthetic panning image with a fixed logo)
- [x] T013 [P] [US1] (Not needed: the pitch lines alone carry every frame of the three scenes, 0 inferred; nothing built.) Test and implement `tools/image_motion.py`: ORB + RANSAC homography between consecutive frames, players and graphics masked (`tests/test_image_motion.py`: a synthetic rotation and zoom of a pitch image is recovered)
- [x] T014 [US1] Implement `tools/broadcast_camera.py`: per-frame initial estimate (pitch_lines with free focal length, grid start on the first frame, then propagation through image motion), per-shot joint fit (one position, per-frame rotation and focal length, smoothness, pitch length/width free when seen); frames with too few lines marked `inferred`; validation "focal length changes by at most 8 % between neighbouring frames"; writes the broadcast camera file and `--overlay` video; prints median and maximum line distance (`tests/test_broadcast_camera.py` on a synthetic rendered pitch path)
- [x] T015 [US1] Run `broadcast_camera.py` on the three scenes; watch each line-overlay video myself (pans, zooms, few-line frames); record SC-001 numbers in `specs/032-broadcast-scenes/steps.md` (numbers only)
- [x] T016 [US1] (Not needed: the own fit meets SC-001 with a 2.5 px maximum and no inferred frame, so a second initial estimate cannot improve it; not downloaded.) Measure PnLCalib as initial estimate: separate environment under `data/work/broadcast/pnlcalib/` (not in the repo), run on the same frames, compare line distance and failures with T015; adopt as `--init pnlcalib` through a thin `tools/pnlcalib_init.py` only if it is better; record result and licence in `steps.md`
- [ ] T017 [US1] Show the owner the three line-overlay videos and the shot lists (local paths); note the verdict in `steps.md`

**Checkpoint**: the broadcast camera is located in every scene frame.

## Phase 4: User Story 2 - The scene moves in the viewer as in the video (P1)

**Goal**: three scenes in the viewer, players, referee and ball as in the video, viewable from the broadcast camera.

**Independent test**: open a scene with `mode=broadcast` next to the reference clip; nobody vanishes; clip watched frame by frame.

- [x] T018 [P] [US2] Base match folder: reuse `tools/own_match.py` with a local `match.json` and the broadcast camera file; `build_meta` keeps the pitch's `assumed` mark ("105 × 68 was used"); viewer standard pitch, no backdrop (`tests/test_own_match.py`). (Changed from a new `broadcast_base.py`.)
- [x] T019 [P] [US2] Extend `tools/veo_colors.py` with `--cluster` (Lab clustering: two teams, goalkeepers, referee) and let `tools/own_scene.py` read teams from it; fixed hue classes stay the default (`tests/test_veo_colors.py`)
- [x] T020 [P] [US2] Change `split_static` in `tools/veo_ball.py` to judge stillness in pitch coordinates for a broadcast camera (`tests/test_veo_ball.py`)
- [x] T021 [US2] Drop detections inside the graphics mask in `tools/veo_detect.py` and `tools/veo_ball.py` when a mask is given
- [ ] T022 [US2] Build the Denmark–Norway scene with the no-Veo chain (detect, colours, keypoints, feet, ball, scene, SAM 3D Body, scene again, looks_clean, scene_reference) into `web/data/broadcast-den-nor-51` (subagent with exact commands; candidate folder)
- [x] T023 [P] [US2] Test and implement `tools/camera_path.py`: `camera-path.bin` ("pos3-quat4-fovy1-f32", 8 float32 per scene frame) and `meta.cameraPath` (`tests/test_camera_path.py`: viewer-world conversion of a known camera)
- [x] T024 [P] [US2] (Changed while building: the broadcast mode needs a plain field of view, not the fidelity hook's off-axis frustum, so `applyView` stays where it is and nothing is drawn out.) Draw `applyView` out of `web/app/lib/scene/fidelity-hook.ts` into `web/app/lib/scene/camera-view.ts`; fidelity hook uses it; add `web/app/lib/scene/camera-path.ts` (load and sample per frame) with `camera-path.test.ts`
- [x] T025 [US2] Add the `broadcast` mode: `CAMERA_MODES` in `web/app/lib/scene/match-options.ts` (offered only with `meta.cameraPath`), mode handling in `web/app/lib/scene/match-scene.ts` and `match-camera.ts`, option label in `web/app/components/viewer/TransportBar.vue`, i18n `viewer.camera.broadcast` in `web/i18n/locales/{de,en}.json`, DESIGN.md TransportBar row; tests in `match-options.test.ts`
- [ ] T026 [US2] Watch the Denmark–Norway scene myself from the broadcast camera and from free views over several frames (vanishing players, foot sliding, ball, crowd contact); fix what fails; then build Real–Alavés and Atlético–Betis the same way (subagent) and watch them
- [ ] T027 [US2] Show the owner the three scenes (viewer links, local); note the verdict in `steps.md`

**Checkpoint**: three scenes play in the viewer like the video.

## Phase 5: User Story 3 - Faces, hair and kit like the real players (P2)

**Goal**: recognisable faces from the close-ups.

**Independent test**: per linked player the 3D face next to the best close-up; the owner judges likeness.

- [x] T028 [P] [US3] Test and implement `tools/closeups.py`: persons, faces (MediaPipe face landmarker), backs, shirt number and back name (TrOCR; image-AI reading as second opinion), shirt colour in `closeup`/`replay` shots; crops into the work folder; `closeups.json` as in data-model.md (`tests/test_closeups.py` on synthetic crops)
- [x] T029 [P] [US3] Test and implement `tools/closeup_link.py`: link by team cluster and number, name must agree when both are read, ambiguous links not used, proposed links listed for the owner (`tests/test_closeup_link.py`: "same number, other team" is rejected)
- [ ] T030 [US3] Extend `tools/jersey_identity.py` / `tools/identity_link.py` so numbers and names of linked close-ups enter the scene identities
- [ ] T031 [US3] Extend `tools/photo_ai.py` to take close-up crops as reference images; run the plan with the dry-run option and show the owner views, players and cost; wait for agreement
- [ ] T032 [US3] After agreement: paid image-AI run for the linked players of the three scenes; variant A through `looks_from_photo`, `face_atlas`, `hair_style`, `kit_sheet`, `skin_video`
- [x] T033 [P] [US3] Extend `tools/face_atlas.py` with source `video` (variant B: frontalised close-up face as texture) and `tools/face_standard.py` to accept close-up faces as enough video information; `looks.face.source` in meta (`tests/test_face_atlas.py`)
- [ ] T034 [US3] Blind comparison A vs B with `blind_pairs.py`/`blind_compare.py` for several players per scene, after checking on a sample image that the difference is visible; the owner judges; keep the winner; record in `steps.md`
- [ ] T035 [US3] Side-by-side likeness sheet per linked player (3D face next to close-up, local) for SC-006; the owner judges recognisability

**Checkpoint**: recognisable faces where close-ups exist; standard faces marked elsewhere.

## Phase 6: User Story 4 - Measured against the video (P3)

- [ ] T036 [US4] Extend `tools/fidelity_report.py` for broadcast scenes: whole-image region, `camera.fitPxMedian`, `camera.fitPxMax`, `camera.inferredShare`, `compare` with the best panorama scene (`tests/test_fidelity_report.py`)
- [ ] T037 [US4] Run the report on the three scenes and render side-by-side videos (broadcast left, render right) (subagent); check SC-001, SC-003, SC-004, SC-005 and record numbers in `steps.md`

## Phase 7: Polish

- [ ] T038 [P] README section "Scenes from broadcast footage" (commands only, no frames, no player names)
- [ ] T039 [P] Check: no file over 500 lines, no absolute paths, no broadcast frame, crop or name in the diff (SC-008); full pytest and `pnpm -C web lint|typecheck|test`
- [ ] T040 Pull request (Conventional Commits, no agent hints), owner reviews and merges

## Dependencies & Execution Order

- Setup → Foundational (T002–T007) → US1 → US2 → US3 → US4 → Polish.
- US2 needs the cameras of US1. US3 needs the scenes of US2 (links to scene players). US4 needs US2; it can run before US3 and again after it.
- Inside US1: T011, T012, T013 in parallel → T014 → T015 → T016.
- Inside US2: T018–T021 and T023–T024 in parallel; T022 after T018–T021; T025 after T024.
- Inside US3: T028, T029, T033 in parallel; T031 waits for the owner before T032.

## Parallel Example: User Story 1

```text
T011 pitch_lines.py   |  T012 overlay_mask.py   |  T013 image_motion.py
                     \             |             /
                       T014 broadcast_camera.py
```

## Implementation Strategy

1. MVP = Foundational + US1: shows whether the broadcast camera can be followed at all; the owner sees the line overlays.
2. US2 delivers the first scene, then the other two.
3. US3 is the realism step the owner asked for; paid only after agreement.
4. US4 puts numbers on it.

Each step ends with me watching the result myself before the owner sees it.
