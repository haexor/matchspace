# Implementation Plan: Practice Scenes from Broadcast Footage

**Branch**: `032-broadcast-scenes` | **Date**: 2026-12-19 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/032-broadcast-scenes/spec.md`

## Summary

Three scenes of about 10 s from the wide main camera of the owner's broadcast highlight videos (Denmark–Norway 50.8–62.9 s, Real–Alavés 230.0–239.9 s, Atlético–Betis
262.5–273.9 s), built with the existing scene chain and shown in the viewer, with recognisable faces made from the close-ups of the same videos.

The scene chain assumes one fixed panorama camera with two lenses. The plan adds a moving camera without forking the chain: a broadcast camera file stores **one lens per
frame** in the existing camera format, so `project`, `rays` and `to_ground` stay unchanged for all callers, and a single new function `veo_camera.views(cam, frame)` replaces
the hard-coded split of a frame into two lens halves. The camera of each frame is found from the pitch lines (line fit drawn out of `live/calib/extrinsics.py`, with free
zoom) and then refined per shot (one position, smooth rotation and zoom). PnLCalib is measured as an alternative initial estimate. Measured on the chosen shots, a player is
57–75 px tall in the wide shot, about as in the panorama (61 px); realism therefore comes mainly from the close-ups (faces, hair, kit) and is judged by the owner in a blind
comparison of two face variants (image AI from close-ups vs the close-up face itself). Details: [research.md](research.md).

## Technical Context

**Language/Version**: Python 3 (project `.venv`), TypeScript (Nuxt 4 viewer in `web/`)

**Primary Dependencies**: numpy, scipy, OpenCV, ultralytics (YOLO11), ViTPose, SAM 3D Body (own venv), MediaPipe face landmarker, TrOCR, image AI through OpenRouter (existing
`photo_ai`); viewer: three.js, haex-ui. Candidate under measurement: PnLCalib (separate environment, not vendored).

**Storage**: files: `data/work/broadcast/<match>/` (work, git-ignored), `web/data/<scene>/` (viewer, git-ignored).

**Testing**: pytest (`tests/`, separate test files), vitest for `web/`; visual checks by line-overlay videos, viewer shots (`viewer_shot.py`) and clips I watch myself.

**Target Platform**: the owner's Linux machine; GPU for detection and pose (NVIDIA through prime-run outside `nix develop`).

**Project Type**: offline tools plus a web viewer.

**Performance Goals**: none beyond today's: a scene of 10 s may take as long as a panorama scene to build. Viewer frame time unchanged.

**Constraints**: footage, crops and faces never leave the local folders except as image-AI input (owner-approved, cost shown first); no source file over 500 lines; panorama
scenes unchanged (FR-021).

**Scale/Scope**: 4 videos, 3 scenes of 250–300 frames, about 30 players with faces.

## Constitution Check

*GATE: checked before Phase 0 and again after Phase 1.*

| Principle | Touched | How the plan complies |
|---|---|---|
| I Video only | yes | Teams, numbers, back names, links between close-ups and players come only from the video; unreadable stays empty; no team sheets or names from elsewhere. |
| II Own tracking | yes | No Veo data at all. PnLCalib is at most an initial estimate inside our own fit, measured first; the line fit to our own line mask decides. |
| III Nothing disappears | yes | Players leaving the picture during a pan are filled by `scene_fill`, marked inferred; ball gaps by `ball_gapfill`/physics. |
| IV Possible bodies | yes | Existing pose fit and joint limits unchanged. |
| V Contact | yes | Collision handling unchanged (set piece crowd). |
| VI Quality over quantity; home matches only | **exception** | Owner-accepted 2026-12-19 for these four videos and this feature (spec, Assumptions). Three scenes, not whole matches. |
| VII Appearance from the video; AI unchanged | yes | Variant A uses AI images unchanged except skin tone and global grade; variant B uses the video face itself. |
| VIII English, i18n, Nuxt + haex-ui | yes | New label through i18n; code and data values in English. |
| IX External services | yes | Image AI through OpenRouter, cost shown before each paid run. |
| X Switchable effects | yes | No new effect is forced; light grade stays switchable. |
| spaex: worktree, PR, Conventional Commits, tests separate, no absolute paths, no secrets, files ≤ 500 lines | yes | Work in `.worktrees/032-broadcast-scenes`; new tools sized below 500 lines; `pitch_lines.py` split out instead of growing `extrinsics.py`. |
| spaex: public repository | yes | No frame, crop, face or player name from the broadcasts in commits, docs or the PR (SC-008); docs quote only numbers. |

Result: passes, with the one owner-accepted exception (VI). Re-checked after Phase 1: unchanged.

## UI Building Blocks

- **Reused as it is**: `StageLayout`/`StageBar` (`web/app/components/layout/`); `SceneInfo` (`web/app/components/viewer/SceneInfo.vue`, loading state); `ReferenceVideo`
  (`web/app/components/viewer/ReferenceVideo.vue`, broadcast clip below the scene); `CameraLookPanel` (`web/app/components/viewer/CameraLookPanel.vue`, effect switches).
- **Extended**: `TransportBar` (`web/app/components/viewer/TransportBar.vue`): its camera `UiSelect` gains the option `broadcast` ("Fernsehkamera" / "Broadcast camera"),
  offered only when the scene carries a per-frame camera, through `CAMERA_MODES` in `web/app/lib/scene/match-options.ts` and i18n `viewer.camera.broadcast`. DESIGN.md row
  TransportBar gains: "camera choice offers the broadcast camera when the scene has one".
- **New**: none.
- **Feedback**: a scene without a per-frame camera does not offer the option (no error state); loading as before through `SceneInfo`.

## Reuse

**Reused as it is**

- Camera maths `veo_camera.project` (`tools/veo_camera.py:80`), `rays` (:94), `to_ground` (:115), `load` (:125): a broadcast frame is a lens.
- Pitch geometry `pitch_model.model_lines` (`tools/pitch_model.py:11`) and its constants.
- Ball flight `ball_physics.fit` (`tools/ball_physics.py:73`), `segment_track` (:159): works on rays.
- Gap filling `scene_fill.fill_scene` (`tools/scene_fill.py:176`); tracks file `track_file.read_tracks` (`tools/track_file.py:36`).
- Scene build without Veo `veo_scene.main` (`tools/veo_scene.py:50`) with `-` for Veo folder and alignment; `scene_output.write_scene` (`tools/scene_output.py:103`).
- Image AI `photo_ai.cmd_run` (`tools/photo_ai.py:212`) with plan/dry run and cost cap; `looks_from_photo` (`tools/looks_from_photo.py:287`); `kit_sheet` (`tools/kit_sheet.py:410`);
  `hair_style.player_hair` (`tools/hair_style.py:166`); `skin_video` (`tools/skin_video.py:122`).
- Blind comparison `blind_pairs.py`, `blind_compare.py` (feature 031).
- Viewer: `reference.ts` `planSync` (`web/app/lib/scene/reference.ts:49`), `ReferenceVideo.vue`.

**Extended**

- `veo_camera` (`tools/veo_camera.py`): `_prepare` leaves a `kind: "broadcast"` camera file as it is; the per-frame part lives in the new `tools/frame_camera.py`
  (`at(cam, frame)` gives the camera of one frame with the single lens `main`, `views`, `lens_names`), because veo_camera is close to 500 lines. Callers migrated to `frame_camera` (each keeps its behaviour for Veo): `veo_detect.py:26`, `veo_keypoints.py`, `veo_feet.py`, `veo_body.py:76`, `veo_ball.py:63`,
  `ball_motion.py:25`, `ball_gapfill.py`, `scene_boxes.py`, `scene_keypoints.py`, `scene_poses.py:109`, `scene_reference.py:30/:78`, `scene_overlay.py:67`, `fidelity_video.py:62`,
  `fidelity_camera.py:93`, `face_video.py`, `photo_candidates.py`, `keeper_role.py`, `player_samples.py`, `body_girth.py`, `team_text.py:113`.
- `video_io` (`tools/video_io.py:4`): frame rate read from the file; the Veo constant becomes the fallback. Callers using `VIDEO_FPS / SCENE_FPS`: `veo_body.py:76`,
  `scene_overlay.py:54`, `fidelity_video.py:45`, `ball_output.py`.
- `live/calib/extrinsics.py`: its camera-independent part (`line_mask` :111, chamfer `_residuals` :175, `deviations` :189) moves to `tools/pitch_lines.py`; extrinsics imports it
  (its callers in `live/` unchanged). `pitch_lines` adds a free focal length and a mask argument.
- `veo_colors.classify` (`tools/veo_colors.py:21`): gains a clustering mode (`--cluster`); fixed hue classes stay the default. `own_scene.py:28` (`TEAM_OF_COLOUR`) reads teams
  from the clustering result when present.
- `veo_ball.split_static` (`tools/veo_ball.py:140`): with a broadcast camera, stillness is judged in pitch coordinates.
- `photo_ai` (`tools/photo_ai.py`): reference images may be close-up crops instead of wide-shot candidates.
- `face_atlas` (`tools/face_atlas.py:283`): source `video` (variant B) reads a close-up face instead of the AI front view; `face_standard.run` (:65) accepts close-up faces as
  enough video information.
- `jersey_identity.assign` (`tools/jersey_identity.py:187`) / `identity_link` (`tools/identity_link.py:283`): numbers and names may come from linked close-ups.
- `fidelity-hook.ts` `applyView` (`web/app/lib/scene/fidelity-hook.ts:76`): drawn out into a shared camera-view function used by the fidelity hook and the new `broadcast` mode
  in `match-scene.ts` (`setMode` :153) and `match-camera.ts`.
- `fidelity_report` (`tools/fidelity_report.py:68`): the region is the whole broadcast image; `camera` measures and `compare` with a panorama scene added.

**New**

- `tools/shot_list.py`: cuts and shot kinds. Looked at: nothing in tools/ (search for cut, histogram, close-up, replay found only unrelated code).
- `tools/broadcast_camera.py`: per-frame and per-shot camera fit. Looked at: `veo_camera.main` (needs hand landmarks and a static background), `extrinsics.estimate` (fixed focal
  length, one image); its shared part is reused through `pitch_lines`.
- `tools/pitch_lines.py`: drawn out of `live/calib/extrinsics.py` (see Extended).
- `tools/image_motion.py`: homography between frames. Looked at: `team_text.align_stack` (ECC translation on small crops), `veo_align` (four Veo corners): neither tracks camera
  motion.
- `tools/overlay_mask.py`: graphics mask per shot. Looked at: `person_masks`, `split_static`: neither finds static screen regions.
- ~~`tools/broadcast_base.py`~~ (changed while building, 2026-12-19): the base match folder comes from `own_match.py` with a hand-written local `match.json` and the
  broadcast camera file; `own_match.build_meta` (`tools/own_match.py:65`) only gains keeping the `assumed` mark of the pitch. The background image it was thought to need
  is written by a separate later step, not by `own_match`.
- `tools/closeups.py` and `tools/closeup_link.py`: close-up sightings and their link to scene players. Looked at: `identity_link`, `entity_align`, `appearance`: they link within one
  scene or between rebuilds by position, not across shots.
- `tools/camera_path.py`: camera path file for the viewer. Looked at: `scene_output` (writes no camera), fidelity inputs (point to the work camera file only).
- PnLCalib runner `tools/pnlcalib_init.py` (only if it wins the measurement): thin wrapper calling the separate environment.

## Project Structure

### Documentation (this feature)

```text
specs/032-broadcast-scenes/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/ (cli.md, viewer.md)
├── checklists/requirements.md
└── tasks.md            (next: /speckit-tasks)
```

### Source Code (repository root)

```text
tools/
├── shot_list.py            new
├── image_motion.py         new
├── overlay_mask.py         new
├── pitch_lines.py          new (drawn out of live/calib/extrinsics.py)
├── broadcast_camera.py     new
├── camera_path.py          new
├── closeups.py             new
├── closeup_link.py         new
├── veo_camera.py           extended (views, broadcast kind)
├── video_io.py             extended (fps from file)
└── … scene chain tools     migrated to views
live/calib/extrinsics.py    imports tools/pitch_lines.py
web/app/lib/scene/
├── camera-view.ts          new shared function (from fidelity-hook applyView)
├── fidelity-hook.ts        uses camera-view
├── match-options.ts        CAMERA_MODES + broadcast
├── match-scene.ts          broadcast mode
└── camera-path.ts          new: load camera-path.bin
web/app/components/viewer/TransportBar.vue   option label
web/i18n/locales/{de,en}.json                viewer.camera.broadcast
tests/                       test_shot_list.py, test_pitch_lines.py, test_broadcast_camera.py, test_views.py, test_image_motion.py, test_closeup_link.py, …
web/app/lib/scene/*.test.ts  camera-path, match-options
```

**Structure Decision**: offline tools stay flat in `tools/` as all others; the viewer change sits in `web/app/lib/scene/` next to the camera code it shares.

## Order of work

1. Foundation: `views` + broadcast camera kind + `video_io` fps, Veo scene rebuilt byte-identical (FR-021).
2. US1: shot list → graphics mask → pitch lines + image motion → per-shot camera fit; PnLCalib measured; line-overlay videos checked by me, then shown to the owner.
3. US2: detection, colours (clustering), keypoints, body, ball, scene build, gap fill, camera path, viewer mode; clips checked by me.
4. US3: close-ups, links, face variants A and B (paid image AI after showing plan and cost), blind comparison by the owner.
5. US4: report and side-by-side video.

Long runs (scene builds, measurements, clip renders) go to subagents with exact commands; design, code and watching the clips stay with me.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|---|---|---|
| Constitution VI (home matches only) | The owner brought professional broadcast footage to see how realistic MatchSpace can get | Using home-match footage answers a different question; the owner accepted the exception explicitly (2026-12-19). |
| One lens per frame in the camera file (a camera file of ~300 lenses) | Keeps `project`/`rays`/`to_ground` and 43 callers unchanged | A new frame-camera API would touch every caller and fork the chain. |
