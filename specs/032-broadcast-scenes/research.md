# Research: Practice Scenes from Broadcast Footage (032)

Measurements on 2026-12-19 use the four videos under `data/raw/videos/` (1280 × 720, 25 fps). Frame contents stay local; only numbers are quoted here.

## Facts measured before planning

| Question | Result |
|---|---|
| Does ffmpeg's scene filter (threshold 0.3) find the cuts? | No. About half of the cuts are missed, including hard cuts into close-ups (one "shot" of 74 s held many cuts). |
| Uninterrupted main-camera shots of the candidates (histogram correlation + mean absolute difference per frame, checked by eye at 1 s steps) | Denmark–Norway 50.8–62.9 s (12 s, attack to goal); Denmark–Norway 101.7–111.9 s (10 s, then a replay from behind the goal); Genoa–Milan 364.9–371.9 s (7 s only, then a close-up replay); Real–Alavés 230.0–239.9 s (10 s, a transition graphic until 229.9 s); Atlético–Betis 262.5–273.9 s (11 s, attack to goal). |
| Person height in the wide main camera (YOLO11m, 8 frames per shot, stands excluded) | Denmark–Norway median 57 px (p10 46, p90 73); Real–Alavés median 75 px (p10 51, p90 102, max 148); Atlético–Betis median 71 px (p10 47, p90 87). 13–17 persons per frame. |

**Consequence.** In the wide shot a player is about as large as in the Veo panorama (61 px). Pose, shirt numbers and kit detail from the wide shot will be at most a little
better than with the panorama. The large gain in realism must come from the **close-ups** of the same players in other shots of the same video, and from the cleaner
picture (no stitched lenses, professional light). The plan puts its weight there.

## Decisions

### R1 Scenes

- **Decision**: Denmark–Norway 50.8–62.9 s, Real–Alavés 230.0–239.9 s, Atlético–Betis 262.5–273.9 s (frame-exact limits come from the shot list, US1).
- **Rationale**: the three longest clean main-camera passages, one per match: three stadiums, three kit pairs (red/white, white/blue stripes, red-white stripes/dark), evening
  floodlight and daylight. Each ends in a goal, so the ball has shots and crosses in flight.
- **Alternatives**: Genoa–Milan 364.9 s is only 7 s long; Denmark–Norway 101.7 s is a second passage of a match already chosen. Both stay reserves.

### R2 Shot list

- **Decision**: own detector `tools/shot_list.py`: per frame a hue/saturation histogram and a small grey image; a hard cut where the histogram correlation drops below 0.85 or
  the mean absolute difference exceeds 25 grey levels (values that separated every cut above); a soft transition where the difference stays raised over several frames.
  Each shot is classified from the share of pitch green, the median person height and the presence of pitch lines: main camera (green ≥ 0.45 and persons below about
  150 px), close-up, replay (a shot whose direct neighbours are broadcaster transition graphics, or a slow-motion rate seen as repeated near-identical frames), other.
- **Rationale**: ~150 lines, no dependency, already measured on the candidates.
- **Alternatives**: ffmpeg scene filter (measured: misses half); PySceneDetect (extra dependency for the same two measures; kept as a candidate if the owner's spot-check finds
  missed cuts, SC-002).

### R3 Camera model for a moving broadcast camera

- **Decision**: a pinhole camera with one position per shot and, per frame, its own rotation and focal length; principal point at the image centre, one radial distortion
  term per shot, no skew. `frame_camera.at(cam, frame)` hands each frame to the existing camera maths as a camera with the single lens `main` (`R`, `t`, `K`, `dist`, identity `map`);
  `veo_camera.project`, `rays` and `to_ground` then work unchanged for all 43 tools that call them. (First idea, one lens key per frame in the file and in det.json,
  dropped on 2026-12-19: every detection tool would have needed the camera, and det.json would no longer have one lens key per lens.)
- **Rationale**: a broadcast camera on a head turns about a nearly fixed point and zooms; fixing the position per shot removes the scale/depth ambiguity a single frame has
  and makes metres consistent across the shot. Re-using the lens slot avoids a second camera API (reuse rule).
- **Alternatives**: a new frame-camera API with `project(cam, frame, …)` (touches every caller); a homography per frame (no height, no 3D ball, no body pose).

### R4 Locating the pitch in every frame

- **Decision**: two stages.
  1. **Per frame, initial estimate.** Two candidates are measured against each other on the three scenes before one is adopted (rule: measure first, licence recorded):
     (a) **own**: the white-line mask and chamfer fit of `live/calib/extrinsics.py`, moved to `tools/pitch_lines.py` and extended with a free focal length, a mask for
     graphics and stands, and propagation from the previous frame through the image motion between frames (R5);
     (b) **PnLCalib** (pretrained on broadcast football, SoccerNet; code GPL-2.0-or-later, weights CC BY 4.0), run as a separate process in its own environment, never
     vendored into the repository.
  2. **Per shot, joint refinement (own).** All frames of a shot together: one camera position, per-frame rotation and focal length, a smoothness term on rotation and zoom,
     robust chamfer distance to the line mask of every frame, pitch length and width as free parameters when enough of the pitch is seen. Frames with too few lines get
     their rotation and zoom from the image motion alone and are marked inferred (FR-005).
- **Rationale**: single-frame estimates jump; the shot-level fit gives a camera path that stays on the lines (SC-001: median ≤ 3 px) and does not shake.
- **Alternatives**: hand-picked landmarks per frame (as `veo_camera`: impossible for 250+ frames); TVCalib / NBJW (same group as PnLCalib, PnLCalib is its successor).

### R5 Image motion between frames

- **Decision**: new `tools/image_motion.py`: ORB features on the pitch area (players masked by their boxes, graphics and stands masked), RANSAC homography between
  consecutive frames. For a camera that only turns and zooms, the homography between two frames is K₂R K₁⁻¹, so it constrains rotation and zoom directly.
- **Rationale**: nothing in the repository does this (searched: no optical flow, `findHomography` or phase correlation); OpenCV is already a dependency.

### R6 Graphics, stands and LED boards

- **Decision**: a per-shot mask: pixels whose colour stays constant while the camera moves are graphics (score bug, logo); the region above the far touchline (stands, LED
  boards) comes from the camera estimate itself; saturated non-white overlays drawn on the pitch (possession figures) are excluded from the line mask by colour.
  Detections inside the graphics mask are dropped.
- **Rationale**: these are the overlays seen in the chosen scenes; a learned overlay detector is not needed for three scenes.

### R7 Views of a frame (the one extension point of the chain)

- **Decision**: `veo_camera.views(cam, frame)` returns the lenses of a frame with their crop rectangle in the video image: for Veo `[("left", top half), ("right", bottom half)]`,
  for a broadcast camera `[("main", whole image)]`. Detections keep their per-lens keys in `det.json`. Every tool of the scene chain that today writes
  `image[:half], image[half:]` or loops over `veo_camera.LENSES` calls `views` instead; for Veo the result is identical.
- **Rationale**: one small function instead of a fork of the chain; Veo scenes stay byte-identical (FR-021, checked by rebuilding one panorama scene).
- **Tools touched** (from the reuse search): veo_detect, veo_keypoints, veo_feet, veo_body, veo_ball, ball_motion, ball_gapfill, scene_boxes, scene_keypoints, scene_poses,
  scene_reference, scene_overlay, fidelity_video, fidelity_camera, face_video, photo_candidates, keeper_role, player_samples, body_girth, team_text.

### R8 Frame rate

- **Decision**: `video_io` reads the frame rate of the video file; the Veo constant `30000/1001` stays the fallback. The broadcast videos run at 25 fps, the scene rate, so
  the frame ratio is 1.

### R9 Teams, goalkeepers, referee

- **Decision**: extend `veo_colors` with a clustering mode: shirt colours of all persons of a scene clustered in Lab (two large clusters = teams, small distinct ones =
  goalkeepers and referee), then the existing `keeper_role` logic (goalkeeper by goal side and long track). The fixed hue classes of the home match stay the default.
- **Rationale**: the fixed classes (red = own, green = opponent, yellow = referee) are the owner's club; professional kits differ per match.

### R10 Ball on a moving camera

- **Decision**: `veo_ball` through `views`; its static-ball filter (`split_static`, same pixel for a long time) is checked in pitch coordinates for a moving camera, because a
  ball can stay at one pixel while the camera follows it. `ball_physics` already works on rays and needs no change.

### R11 Faces, hair and kit from close-ups

- **Decision**:
  1. **Find close-ups** (`tools/closeups.py`): in close-up and replay shots of the same video, detect persons, the face (MediaPipe face landmarker, already used by
     `face_atlas`) and the back; read shirt number and back name (TrOCR models are already in `models/`; `team_detect.read_text` through the image AI as second reader) and
     the shirt colour.
  2. **Link** close-ups to scene players: same team (shirt colour cluster of R9) and same number; a back name read in the close-up must agree with any name read in the scene.
     Ambiguous links are not used; the owner can confirm or reject a proposed link on the squad page (as decided for the face store, feature 020).
  3. **Build** faces in two variants and let the owner choose in a blind comparison (tools from 031: `blind_pairs`, `blind_compare`):
     (A) the image AI makes the front, back and side views from the close-ups as reference images, `face_atlas` puts the AI front onto the template face (the current path,
     AI images unchanged, skin tone from the video);
     (B) the real close-up face, frontalised by the same landmark warp, is the face texture directly ("appearance comes from the video").
  4. Hair from the close-ups through `hair_style`; kit through `kit_sheet` per team from the best back and front close-ups.
- **Rationale**: at 57–75 px a face in the wide shot is about 8 px; only the close-ups hold a likeness. Which of A or B looks more real is not knowable in advance; the owner's
  blind verdict decides (031 showed that small technical steps are invisible to the owner).
- **Alternatives**: faces from wide-shot frames (too small, measured); names from team sheets (forbidden: video only).

### R12 Base match and pitch

- **Decision** (changed while building: no new tool, `tools/own_match.py` with a local `match.json` and the broadcast camera file does it; the pitch keeps
  `assumed`): a base match folder per stadium: pitch length and width from the camera fit (or 105 × 68 m, marked assumed),
  standard pitch texture of the viewer, no backdrop image (the stand is not static and is never seen whole). The scene is then built with the existing no-Veo path:
  `veo_scene.py - CAMERA.json - SCENE.mp4 START DET.json BASE OUT`.

### R13 Broadcast camera in the viewer

- **Decision**: the scene folder gets `camera-path.bin` (per frame position, rotation quaternion, vertical field of view; float32) and `meta.cameraPath`. The viewer gets the
  camera mode `broadcast`, offered only when `meta.cameraPath` exists; it applies the frame's view through the code that `fidelity-hook.ts` `applyView` uses today, drawn
  out into a shared function. `ReferenceVideo` shows the broadcast clip below the scene; with the broadcast camera both line up.

### R14 Light

- **Decision**: `light_grade` (pitch colour difference → global grade) works per scene without a static background; the sun estimate from shadows (`light_estimate`) needs a
  median background and is skipped; floodlight scenes get the overcast light already used. Effects stay switchable.

### R15 Measuring

- **Decision**: `fidelity_report` and its parts through `views`; the per-frame region is the whole broadcast image. Line fit (SC-001) comes from the shot-level fit. The
  report states the same measures for the best panorama scene next to it (SC-005).

## Licences recorded

| Candidate | Use | Licence |
|---|---|---|
| PnLCalib (mguti97/PnLCalib) | per-frame initial camera, separate process, only if it wins the measurement | code GPL-2.0-or-later; weights CC BY 4.0 (attribution in the scene source line) |
| HRNet parts inside PnLCalib | same | MIT |
| Broadcast videos | input, local only | third-party broadcast; never committed, quoted or published |
