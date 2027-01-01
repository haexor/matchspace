# MatchSpace

Reconstruction of football matches as a freely navigable 3D replay.
Current state: a web viewer that plays back tracking data in the project's own format.

## Starting the viewer

```sh
nix develop --command pnpm -C web install   # first time
nix develop --command pnpm -C web dev       # serves web/data and web/models too
# then open http://127.0.0.1:8765
```

The viewer is a Nuxt 4 app in `web/` (static build; Node and pnpm come from the dev shell). Other commands:
`pnpm -C web generate|lint|typecheck|test` (run them with `nix develop --command`). The build lands in `web/.output/public`;
the Python tools `viewer_shot.py`, `avatar_bake.py` and `review_server.py` need it. Texts are in `web/i18n/locales/{de,en}.json`:
the browser language selects German or English (default German). More in `web/README.md`.

Pages: `/` (match viewer), `/player` (single player), `/squad` (every figure of a scene in the T-pose, one row per team, a click
opens it on `/player`), `/play` (play preview), `/compare` (a player's motion with the previous one as a ghost), `/fidelity`
(report of `tools/fidelity_report.py`), `/review` (review tool, only behind `tools/review_server.py`).

Moving in `/`: W A S D (Shift: faster) or dragging with the right mouse button moves over the pitch, the wheel zooms towards the
pointer (while following: towards the player), the left mouse button turns and tilts; while walking with W A S D the mouse does so without a button. On a touch screen one finger moves, two fingers zoom, turn and tilt (both up or down). A click on a player
selects them and, from the free camera, follows them; moving away goes back to the free camera.

URL parameters of `/`: `?match=game1` (folder under `web/data/`), `&t=600` (start time in
seconds), `&mode=free|follow|fp`, `&player=own-9`, `&look=body|sticks|simple` (body model,
stick skeleton or simple figure), `&zoom=0.5` (camera distance when following), `&orbit=90` and
`&tilt=0.5` (direction and height of the follow camera), `&view=top`, `&ui=0` (without controls, for
videos), `&labels=0` (without number tags and rings). Further parameters: `trail`, `ref`, `bake`, `kit`, `layer`, `far`.
`/player` takes `match`, `player`, `frame`, `tpose`, `turn=0` (turntable stands still), `layer`, `kit`, `cam`; `/squad` takes `match`,
`turn=0`, `side=back`; `/play` takes `match`, `player`, `kit`. On all of them `figure=legacy` shows the previous body model instead of
the template figure, and `fx=0` renders without ambient occlusion, edge smoothing and the physical skin and fabric (for comparison and
slow machines). The page writes its mean frame time to `<html data-frame-ms>` (`viewer_shot.py --frame-time`).

The figures are the template figure (`web/models/player/template-<preset>.glb`, built with `tools/template_build.py PRESET` from
MakeHuman/MPFB data, CC0; presets with age, sex and build in `tools/template_presets.json`). A team wears the default preset (the own
youth team), the referee `adult-male`, any team the preset `teams.<team>.figure` of the scene names (`tools/kit_sheet.py ... --scene
SCENE --figure PRESET`). Hair style and colour, skin colour and the face come per player from the image-AI views (see below). While no
template is built, the viewer falls back, with a warning, to the previous body model `web/models/player/player.glb` (source and
licence in `LICENSE.txt` next to it); if that is missing too, it shows stick skeletons.
It supplies only the shape. The appearance comes from the video: If a match has a `looks.png` (see
`veo_looks.py` below), each figure wears the colours its player has in the video (shirt, shorts, socks,
boots, skin, hair). Without it, the kit is one colour per body region; the default is the
team colour from `meta.json` (`teams.<team>.kit` with `shirt`, `shorts`, `socks` overrides it).
Matches with images from the video are lit under an overcast sky as on the day of recording.

Structure of the viewer (`web/`): the pages are in `app/pages/` (`index.vue`, `player.vue`, `squad.vue`, `play.vue`, `compare.vue`,
`fidelity.vue`, `review.vue`), their
components in `app/components/`. The scene code is in `app/lib/scene/`: `track.ts` (load and sample match data and poses),
`stadium.js` (pitch, backdrop, goals), `props.js` (number tag, ball), `looks.js` (video texture and shirt per player),
`avatar.js` (map the body model onto the joints), `avatar-body.js` (reshape and dress the model) and `avatar-look.js` (video
texture on the model, shader). The play logic is in `app/lib/play/`, the review logic in `app/lib/review/`; three.js comes
from the npm package.

## Generating sample data

The data is not in the repository. Source: Metrica Sports Sample Data
(https://github.com/metrica-sports/sample-data, credit the source in public use).

```sh
B=https://raw.githubusercontent.com/metrica-sports/sample-data/master/data/Sample_Game_1
mkdir -p data/raw/metrica
curl -L $B/Sample_Game_1_RawTrackingData_Home_Team.csv -o data/raw/metrica/game1_Home.csv
curl -L $B/Sample_Game_1_RawTrackingData_Away_Team.csv -o data/raw/metrica/game1_Away.csv
python3 tools/convert_metrica.py data/raw/metrica/game1_Home.csv data/raw/metrica/game1_Away.csv web/data/game1
.venv/bin/python tools/synth_poses.py web/data/game1   # pose from the running paths, approx. 490 MB
```

The Metrica data contains no body poses. `synth_poses.py` therefore generates a natural movement
from the running paths (standing, walking, running from recorded movements of a
human, `tools/motion_clips.py`). This is a placeholder, not a measurement.

Two players are never inside each other: as the last step of every match and scene `tools/player_spacing.py` leads the paths
of overlapping bodies softly around each other. Hands, forearms and feet may still reach the other player. For data that already
exist and already have poses (without them there is nothing to do): `.venv/bin/python tools/player_spacing.py web/data/game1`
(`--check` only measures).

## Own matches from Veo

Needs the Python environment `.venv` (numpy, opencv, scipy, ultralytics, torch, transformers) and the
ViTPose weights under `models/vitpose-plus-base` (Hugging Face `usyd-community/vitpose-plus-base`). Intermediate results
are stored under `data/work/`. The raw data under `data/raw/veo/` (Veo export and panorama video,
retrieved via the Veo connection of vereinsfunk) are movement profiles of minors
and stay local.

```sh
V=data/raw/veo/2026-11-01; W=data/work/veo-2026-11-01
# 1. Calibrate the camera on the pitch lines, measure the pitch (per recording: different pitch, different location)
#    Hand-picked points $W/landmarks.json are required; from camera_alignment.json only the lens data of the camera are read
.venv/bin/python tools/veo_camera.py $V/panorama_600_900.mp4 $W/landmarks.json $V/camera_alignment.json $W/camera.json $W/camera_check.jpg
# 2. Detect people and shirt colours (1 frame/s is enough for step 3)
.venv/bin/python tools/veo_detect.py $V/panorama_600_900.mp4 $W/detections.json 1
.venv/bin/python tools/veo_colors.py $V/panorama_600_900.mp4 $W/detections.json
# 3. Map Veo's position data onto the real pitch
.venv/bin/python tools/veo_align.py $V $W/camera.json $W/veo_align.json 600:$W/detections.json 4110:$W/detections_4110.json
# 4. Whole match for the viewer: positions, pose from the running paths, aerial image and backdrop of the pitch
python3 tools/convert_veo.py $V/export.json web/data/veo-2026-11-01 $W/veo_align.json $W/camera.json
.venv/bin/python tools/track_limits.py web/data/veo-2026-11-01   # split Veo's jumps, limit speed and acceleration
.venv/bin/python tools/synth_poses.py web/data/veo-2026-11-01
.venv/bin/python tools/veo_ground.py $W/camera.json $V/panorama_600_900.mp4 web/data/veo-2026-11-01
.venv/bin/python tools/veo_backdrop.py $W/camera.json $W/background.png web/data/veo-2026-11-01   # after veo_ground.py
# 5. Evaluate a short scene densely: detect all frames (veo_detect.py + veo_colors.py on the scene video),
#    joint points per person on the pitch (about 2 minutes per 25 seconds of video), then positions and pose
.venv/bin/python tools/veo_keypoints.py $W/scene_705.mp4 $W/scene_705.det.json --camera $W/camera.json
.venv/bin/python tools/veo_scene.py $V $W/camera.json $W/veo_align.json $W/scene_705.mp4 705 $W/scene_705.det.json web/data/veo-2026-11-01 web/data/veo-scene-705
#    first search for the ball in the video ourselves (about 3 minutes; without Veo, the last two arguments only for comparison)
#    .venv/bin/python tools/veo_ball.py $W/scene_705.mp4 $W/scene_705.det.json $W/camera.json web/data/veo-2026-11-01 705
#    without Veo (own player tracking, shirt numbers read by ourselves): VEO_DIR and VEO_ALIGN.json as "-",
#    optionally --squad SQUAD.json ({"own": [1, 7, 15], "opponent": []}, numbers only)
#    .venv/bin/python tools/veo_scene.py - $W/camera.json - $W/scene_705.mp4 705 $W/scene_705.det.json web/data/veo-2026-11-01 web/data/veo-scene-705-own
#    first train the number reader once (about 12 minutes, GPU) and retrain it on its confident readings:
#    .venv/bin/python tools/jersey_reader.py train --negatives $W/scene_705.det.json $W/scene_722.det.json --output models/jersey-digits-synth.pt
#    .venv/bin/python tools/jersey_reader.py train --init models/jersey-digits-synth.pt --samples 150000 --epochs 4 \
#        --negatives $W/scene_705.det.json $W/scene_722.det.json --pseudo $W/scene_705.det.json --camera $W/camera.json
#    entirely without Veo: own match folder from match.json (kick-off per half in the video, teams; no names)
#    .venv/bin/python tools/own_match.py $W/match.json $W/camera.json web/data/match-2026-11-01   # then veo_ground/veo_backdrop into it
#    .venv/bin/python tools/no_veo_check.py --forbid web/data/veo-2026-11-01 tools/veo_scene.py - $W/camera.json - $W/scene_705.mp4 705 \
#        $W/scene_705.det.json web/data/match-2026-11-01 web/data/veo-scene-705-own
#    only for checking: decide disputed spots yourself, then measure against the own reference (Veo only with --veo)
#    .venv/bin/python tools/review_spots.py $W/scene_705.det.json $W/camera.json
#    .venv/bin/python tools/review_server.py $W/scene_705.mp4 $W/scene_705.det.json   # prints the page URL (/review)
#    .venv/bin/python tools/jersey_eval.py $W/scene_705.det.json $W/camera.json [--veo $V $W/veo_align.json 705]
#    .venv/bin/python tools/line_check.py $W/scene_705.mp4 $W/scene_705.det.json $W/camera.json web/data/veo-scene-705-own
# 6. Appearance per player from the video (about 4 minutes per scene); repeat after every new pose
.venv/bin/python tools/veo_looks.py $W/scene_705.mp4 $W/scene_705.det.json $W/camera.json $W/background.png web/data/veo-scene-705
# then http://127.0.0.1:8765/?match=veo-2026-11-01 or ?match=veo-scene-705
# 7. Pose from the body model instead of from the template (about 8 s per frame with 16 people, GPU; setup see below).
#    Runs on a finished scene (paths of the players) and is read afterwards when the scene is rebuilt:
#    models/sam-3d-body/.venv-sam/bin/python tools/veo_body.py web/data/veo-scene-705-own $W/camera.json $W/scene_705.mp4 \
#        $W/scene_705.det.json.body.npz --code models/sam-3d-body
#    .venv/bin/python tools/veo_scene.py - $W/camera.json - $W/scene_705.mp4 705 $W/scene_705.det.json web/data/veo-2026-11-01 web/data/veo-scene-705-own
# 8. Prepare the video texture (number patch removed, boot colour, four times larger) and put the original under the scene:
#    .venv/bin/python tools/looks_clean.py web/data/veo-scene-705-own
#    .venv/bin/python tools/scene_reference.py web/data/veo-scene-705-own $W/camera.json $W/scene_705.mp4
# 9. Sharp back and front views per player with an image AI (OpenRouter, paid; key OPENROUTER_API_KEY in .env, see .env.example).
#    --dry-run only selects the crops and states the costs; without --dry-run it generates (cache, cost limit --max-cost).
#    Mesh: tools/avatar_bake.py (once, needs the build: `pnpm -C web generate`; the viewer runs with ?bake=1). Result: new scene, single view http://127.0.0.1:8765/player?match=NAME&player=own-6
#    .venv/bin/python tools/looks_ai.py $W/scene_705.mp4 $W/scene_705.det.json $W/camera.json $W/background.png web/data/veo-scene-705-own \
#        data/work/mesh.pkl --work-dir data/work/ai-705 --output web/data/veo-scene-705-ai [--dry-run]
```

**Setting up the body model (once).** SAM 3D Body (Meta, SAM License; weights `facebook/sam-3d-body-dinov3` on Hugging Face, unlocked
after an application) lives with its own Python environment under `models/sam-3d-body` (not in the repository):
`git clone https://github.com/facebookresearch/sam-3d-body models/sam-3d-body`, then `uv venv --python 3.12 models/sam-3d-body/.venv-sam`,
and install into it torch (matching the graphics card) and `pytorch-lightning opencv-python-headless yacs scikit-image einops timm dill pandas rich hydra-core
pyrootutils webdataset networkx roma joblib loguru optree fvcore pycocotools huggingface_hub omegaconf braceexpand`. Everything runs locally.
Without `.body.npz`, the scene falls back to the template.

**Body build per player.** The height comes from the measurement in the frame; shoulder and hip width as well as lengths of upper and lower leg, trunk
and arms come from the distances between the body points (`tools/body_build.py`): median over all frames of the player, relative to the median of all
players, pulled towards the template when there are few frames and clamped (widths 0.85–1.2, lengths 0.93–1.07). The body height stays the measured one.
The result is stored per player as `build` in `meta.json`. Measured, it scatters only by about ±5 % in the close scene; the thickness of trunk and
limbs (build) is not seen by the model.

**How lively the motion is, and comparing motion.** `tools/motion_report.py web/data/SCENE` compares, per player and body part (trunk
lean, twist, pelvis tilt, shoulder tilt, weight over the feet, sideways shift of the path), the motion the viewer plays with the raw body
model reading (`motion/raw.npz`, written by the pose step): `kept` (share of the measured movement, 0.5–6 Hz), `keptQuick` (its quick part,
2–6 Hz, where the feints are), `jitter` (above 6 Hz), plus the feint candidates with their video time. `tools/motion_update.py SCENE --
<arguments of tools/veo_scene.py>` recomputes only the motion (paths and poses) of a finished scene with the run it came from (looks, faces,
kit stay) and keeps the motion before the first update in `motion.previous/` (`--drop-previous` removes it after acceptance); the report
with `--previous` prints before → after. A scene built with other entity ids than the pipeline gives today (before the shirt numbers were
read) takes `--match-tracks`: the rebuilt entities are paired with the scene's by their positions and keep the scene's ids
(`tools/entity_align.py`). The page `/compare?match=SCENE&player=ID&from=S&to=S&speed=0.25` plays one player with the previous
motion as a see-through ghost next to the original video; `tools/viewer_shot.py SCENE data/work/…/clip.mp4 --page compare --query
"player=ID&from=S&to=S" --clip` writes it as a clip (only under `data/work/`: it shows minors). `view=front|left|right|back|top` sets
the camera around the figure, relative to its direction of travel when first-to-last displacement is at least 1 m; below that
threshold it uses the head direction in the first frame. The pose chain trusts each body reading by
its quality (size in the image, occlusion, agreement with the neighbouring frames; `tools/motion_smoothing.py`), lets the pelvis tilt
and the shoulders rise where the body model read the player, and takes quick sideways weight shifts into the path; running patterns
without readings lean into curves and with the acceleration, but get no feint that was not measured. Numbers: `specs/018-natural-motion/checks.md`.

**Viewer frame without a window.** `tools/viewer_shot.py SCENE OUTPUT.png --time 3.2 --player own-6 --mode follow` starts the viewer in a
Chromium via Playwright (with WebGL) and saves an image, for checking pose, texture and contact. In the Nix devShell, browser and
software graphics (Mesa) come from the atom `com.github.haexmas.atoms.nix-playwright`; the Playwright client has to match the version of the browsers
(`pip install playwright==1.64.1` with the pinned nixpkgs, `nix eval nixpkgs#playwright-driver.version`). Without the devShell, Playwright takes
its own browser (`playwright install chromium`) and the graphics of the machine.

- `veo_camera.py` determines, per recording, the location and viewing direction of the camera as well as the length and width of the
  pitch. None of this is taken over from another match: At an away match the pitch has a different size and the
  camera stands elsewhere. Every line of the standard pitch is tracked in the frame and stays firmly
  assigned to its standard line. The scale is provided by the goal (7.32 × 2.44 m), centre circle, penalty area and goal area; without these
  standardised markings it does not work this way. The check image shows the standard lines over the video.
  As a start it needs a `landmarks.json` with about 19 hand-read points per image half; the
  camera position starts from a grid of possible locations behind the touchline, without Veo's camera position or Veo's
  corners. At the end the tool reports whether it has found all lines. For the recording of 2026-11-01 this results
  in the same camera as before with the Veo start.
- Assumptions of the line search: white lines on green grass (yellow small-pitch lines are ignored), dimensions of
  penalty area, goal area and centre circle per the standard for a full-size pitch. A light kerb may lie behind the outer lines:
  The first line from the inside is counted.
- What is known about Veo: The lens data in `camera_alignment.json` (focal length, distortion, orientation
  of the two lenses) are correct. The image halves of the panorama are not the sensor image, however: They are scaled
  differently, and below row 608 (of 1024) the image is vertically compressed to half. Straight
  lines have a kink there. `veo_camera.py` determines this mapping as well; afterwards the lines lie on average
  0.2 pixels (3 to 4 cm on the ground) from the model. Veo gives positions as a fraction of a quadrilateral of
  four clicked corners (y = 0 on the camera side) and assumes a length of 105 m. In the match of 2026-11-01,
  one of these corners lay 7 m beside the real one; the pitch is 90.0 × 55.0 m. After conversion,
  Veo's positions lie on average 0.2 m from our foot points.
- `veo_scene.py` measures the positions itself (foot point on the ground). Veo there only supplies shirt numbers
  and fills gaps. The file is now only the sequence; the stages are in their own modules:
  `scene_boxes.py` (boxes to players), `scene_keypoints.py` (joint points, search without a box, ground phases),
  `scene_positions.py` (match state and positions), `scene_poses.py` (pose), `scene_output.py` (output),
  plus `scene_context.py` (inputs) and `scene_util.py` (array helpers). Result bit-identical to before.
- `track_limits.py` keeps running paths within what is possible: Where a path would be faster than 12 m/s (Veo
  swaps players), it is interrupted instead of letting the figure fly across the pitch. Otherwise it is
  smoothed just enough that nobody runs faster than 8.7 m/s or accelerates with more than 8 m/s². In the match of 2026-11-01,
  Veo's path previously reached up to 166 m/s.
- `check_motion.py MATCH_DIR` counts frames with impossible movements (speed, acceleration, jumps,
  bone lengths, joint limits, turn rate, floating, balance, body part in body part) and names the worst spots with
  player and second. Feature 027 adds three rules: "Joint range" (any joint beyond the human range of the shared table
  `web/app/lib/scene/joint-ranges.json`, listed per joint, direction and side), "Crouch" and "Gait range" (walking and
  running against published gait norms per speed band, `tools/gait_nature.py`), and, for what the eye sees on the clothed
  figure, "Legs crossed", "Arm in shirt" and "Gliding" (`tools/visible_faults.py`). The motion report prints the same as
  "joint range", "natural gait" and "visible faults" sections. `veo_scene.py` calls it at the end. Current state: scenes 0.5 % and 0.9 % of the player frames
  with at least one violation (almost only balance at the start of the scene), whole match 1.2 %.
- Pose (`pose_fit.py`): A camera measures where the joints are in the image, not the depth. For each player,
  the movement is therefore searched that lies on the detected joint points in the camera image (ViTPose,
  `veo_keypoints.py`) and, in everything the image leaves open, follows a natural movement: standing,
  walking, running matching speed and direction (`motion_clips.py`, recorded movements from the
  body model), in the rhythm of the steps visible in the video. Where a player is occluded or joints
  are missing, this movement continues in rhythm; gaps are bridged this way from both sides.
  The detection often confuses left and right for such small players; for arms and legs, the reading that matches the movement is taken
  per frame.
- Body measurements: The height per player comes from the joint points (leg plus trunk), the proportions are
  measured on all players (`pose_limits.SHARE`). A skeleton that is too large would "make itself small" and
  in doing so bend its knees or lean towards the camera.
- A player's distance to the camera is much less accurate than his lateral position (one pixel is a few centimetres
  laterally, about 0.3 m in depth). It is determined from the standing foot and
  smoothed more strongly.
- `pose_limits.py` keeps poses in the range a body allows (joint limits, fixed
  bone lengths, maximum rotation speed per bone, nothing below the ground); `foot_planting.py`
  holds standing feet in place on the grass and plans steps where no gait is visible.
  The joint limits apply as the last step, after smoothing and after fixing the feet. Every
  figure has a skeleton in every frame.
- Joint ranges and gait (feature 027): one table of human joint ranges for the whole body (`web/app/lib/scene/joint-ranges.json`, read by
  `joint_ranges.py` and by the viewer, with sources) is used both to build and to check. `range_projection.py` moves every bone beyond
  it onto the border (hip, knee and the thigh's turn, ankle, spine, shoulder and elbow, neck); an angle inside its range stays as it is. Feet are a few pixels in the video, so `foot_pose.py` sets
  heel and toe from the step phase: toes up at landing, flat in stance, the heel rising at push-off, toes a little down in the swing.
  Where the video does not show how far a knee bends or how the arms swing (players a few dozen pixels high), `gait_shape.py` shapes
  walking and running into the published ranges of `gait_nature.py` by speed band, weighted by how well the frame shows the limbs:
  stance and swing knee, the leg in the trunk's forward plane, arms opposite to the legs, trunk lean with speed, the head in line.
  Joints are stored relative to the rounded ground position (`scene_poses.relative_to_stored`), so a standing foot does not slide.
  Numbers per story: `specs/027-natural-body/checks.md`.
- Body parts not through each other (`body_collision.py`, feature 026): each preset's template figure carries a body
  model, chains of tapered capsules fitted to the figure (`template_body.py`, `body_model.py`). At the end of the scene build
  every player's motion is corrected to reduce overlaps below 1 cm (leg against leg, hand in the thigh, arm through the trunk or head).
  This is a target, not a guarantee: unresolved overlaps may remain; inspect `meta.bodyCollision.after` and `left`. The correction is one
  smooth least-squares problem per stretch of frames with an overlap (`collision_solver.py`): smallest change, smooth over time, bone lengths
  and joint limits are correction objectives; inspect `meta.bodyCollision.limitsHit` for the measured joint-limit interventions,
  a standing foot moves only as a whole for its whole stand. Frames away from an overlap stay exactly as they were.
  `meta.bodyCollision` reports before and after; `check_motion.py` checks the result (rule "Body part in body part").
  Run it on a built scene with `python tools/body_collision.py SCENE` (`--measure` only measures, `--dry-run` writes nothing).
  It runs again for the players whose figure `body_girth.py` or `motion_update.py` changes. The viewer draws these poses without a
  correction of its own and counts the same overlaps in its figure check (`viewer_shot.py --penetration`). The body model's trunk is
  fitted to the skin, the drawn shirt is wider: the viewer targets a 2 mm gap between forearm and hand and the drawn trunk
  (`trunk-clearance.ts`), with at most five turns or 0.8 radians per arm and frame. Remaining penetration is recorded in
  `specs/027-natural-body/checks.md`. It lets the hand hang relaxed with the palm to the body (`hand-pose.ts`) and measures "arm in trunk"
  and its own joint angles against the same range table (`joint-range-check.ts`).
- Balance: How far a player leans towards the camera or away from it, a camera cannot see.
  This lean is chosen so that he does not fall over: centre of mass above the standing feet, shifted by
  what acceleration and cornering require (`pose_limits.balance_depth`). The distance to the camera
  is estimated very calmly for this (fluctuations faster than about 0.3 Hz count as measurement noise); a
  sprint start exactly towards the camera or away from it therefore appears spread over a good second.
- Players on the ground (fouled, fallen, sitting): `veo_scene.py` recognises them by the box (very low
  or wider than tall). Players lying flat are often missed by the person detector; there, joint points are
  searched for anyway at the position carried on by Veo, verified via the
  shirt colour. The pose on the ground is no longer read joint by joint (that produced twisted,
  impossible poses) but composed from fixed, possible poses (`ground_motion.py`): bent forward,
  on hands and knees, face down, on the side, sitting, kneeling. Which one applies is determined by the measured
  height of the body; the fall goes in the direction of running. This is a plausible representation, not a measurement of the
  individual joints. Example: foul in `web/data/veo-scene-722` from second 9.
- Getting up: The lying phase ends as soon as the measured body height has sitting height for a few frames; then
  it goes up via sitting with hands propped, sitting, crouching and bending forward, at most as fast
  as a human gets upright.
- Slow walking and standing: Below 0.5 m/s the template shows no gait. If the body there moves away
  more than 22 cm from a standing foot, the figure takes a single step (lift foot, place anew,
  always only one foot) instead of gliding or overstretching the leg. Slow walking only shortens
  the steps; the knee of the swing leg flexes as in normal walking.
- Ball: `veo_ball.py` searches for it in every frame itself (YOLO "sports ball", including uncertain hits), without Veo:
  Hits that lie at the same pixel again and again over more than 2 s (spare balls) do not count; from the
  rest, the temporal chain is chosen in which the ball covers every path at no more than 35 m/s. Found
  in 29 % (scene 722) and 60 % (scene 705) of the frames, at a median of 0.24–0.35 m from Veo's ball track.
  `veo_scene.py` bridges gaps up to 2 s in a straight line and pulls the ball to the toe when it is closer than
  0.9 m. The flight height comes from `ball_motion.py` (rolling and ballistic flight fitted to the viewing rays, `ball_physics.py`; `ball_output.py` turns the fit into the output track and closes its gaps); the
  figures do not kick towards the ball yet.
- Own player tracking (`track_players.py`, in `veo_scene.py` with "-" instead of Veo data): People are tracked
  on the ground in metres, both lenses together (Kalman filter, less accurate along the viewing direction than across,
  assignment per frame with shirt colour, duplicate tracks of the same person merged, pieces bridged across gaps up to
  3 s). Only tracks that mostly lie within the lines count; tracks without a shirt colour only
  if they lie at least 1.5 m inside and are on the pitch for a long time (goalkeeper). Bibs of
  substitutes are recognised by `split_bibs` by hue (for example orange versus red), without a fixed threshold.
  Checked against Veo's identities: Veo players covered in 91–95 % of their frames, tracks about 90 % pure.
  Limits: one player falls apart into about two tracks on average (the figure then briefly disappears and reappears
  as another track); the shirt colour classes in `veo_colors.py` are still fixed to red, green and yellow.
- Shirt numbers without Veo (`jersey_reader.py`, `jersey_identity.py`, decision in
  `docs/adr/0001-shirt-numbers-without-third-party-data.md`):
  - **Reading**: If a player shows the camera his back (left shoulder in the image to the left of the right one), the
    back is cut out from the joint points (shoulder line to hip, from 18 pixels of trunk height). A small
    network reads it: no number or 1–99.
  - **Training**: only artificial shirt backs (`jersey_synth.py`) and front views from our own
    videos, then retraining on our own very confident readings. Veo does not feed in anywhere. Model
    and readings (`*.det.json.numbers.npz`, only probabilities) stay local; no image leaves the
    machine.
  - **Assignment**: Per track, the readings vote. A number is given only for a clear reading repeated over at least five
    time windows and one second with 70 % agreement; otherwise the player stays unknown
    (viewer: `?`, in the selection `Own ? (T4)`).
  - **Unique**: Per team, a number never belongs to two players at the same time; pieces with the same number
    become one player if the switch is physically feasible.
  - **Measured against Veo**:
    - In scenes 705 and 722, 7 players each carry a number, none wrong.
    - Of the players with a clearly visible back (from 28 pixels), 4 of 6 are right in scene 705, 4 of 6 in scene
      722 as well; the rest are unknown.
    - Reading costs about 6 s per scene.
  - **Limits**:
    - Opponent 15 and 11 still waver between similar readings (75, 71, 37) and therefore stay
      unknown.
    - Distant players and pure front views get no number.
    - Numbers alone do not fix the fragmentation into tracks: Most pieces never show a legible
      back (see next point).
- Identity without Veo (`identity_link.py`, `appearance.py`, decision in
  `docs/adr/0002-identity-without-third-party-data.md`):
  - **Finding**: Real gaps are rare. Mostly a track in a crowd first follows one player and then
    another, often across the team boundary.
  - **Splitting**: If a track wears the shirt of the other team for at least 1 s, it is split
    there; the section becomes a piece of the other team, unless a track of that team is already running there. Different confident shirt numbers before and after a contact between two teammates
    also split.
  - **Merging**: Pieces are merged by running path (reachable, close to the expected position);
    the same confident number counts strongly, different ones forbid. Appearance (image features from DINOv2-small,
    local under `models/hf`, only feature vectors in `*.det.json.appearance.npz`) and body height only
    contribute to the decision. In a second pass, appearance is learned within the match (`appearance.learn_fingerprint`: teammates
    in the same shirt are separated much better this way). Pieces are merged only if the best candidate is clearly
    better than the second best.
  - **Numbers per player**: Afterwards the readings of all pieces of a player vote together.
  - **Checking**: `.venv/bin/python tools/identity_link.py $W/scene_705.mp4 $W/scene_705.det.json $W/camera.json`
    lists contacts, split pieces, merges and ends that were narrowly left split.
  - **Measured against Veo** (feature 002, still with the depth offset factored out; the position check later
    showed that the offset is mostly Veo's error):
    - Wrongly assigned player time in scene 705 from 6.9 % to 5.8 %, in scene 722 from 5.7 % to 2.9 %.
    - Switches of the person within a player from 9 to 7 and from 5 to 1.
    - Identities per player unchanged at about 2.2: The figure prefers to end rather than jump to the wrong person.
    - Numbers as before (7 each, none wrong); about 30 s more computing time per scene, plus about
      55 s for the image features the first time.
  - **Limits**: Switches between two teammates without a legible number stay undetected. Only sharper images
    and several viewpoints (own cameras) will help.
- Own reference instead of Veo (`review_spots.py`, `review_server.py`, `reference.py`, `jersey_eval.py`, decision
  in `docs/adr/0003-own-reference.md`):
  - **Disputed spots**: occlusions, track ends in the middle of the pitch, splits and merges, numbers,
    contradictions with Veo; plus 5 random control spots. At most 3 people per question; 77 and 103 spots per 25-second scene, mostly 3 s of video.
  - **Review tool**: local (`127.0.0.1`), without external resources. For each spot a clip runs in a loop, the
    participants carry letters. `Enter` confirms, `V` swaps, `N` other person, `U` unclear, type in numbers.
    Every answer is saved immediately (`*.det.json.reference.json`, without images and names).
  - **Measuring**: per detection against the people of the reference. Veo only with `--veo` as a second column and a list of
    contradictions. Inconspicuous spots follow the own evaluation; the control spots estimate what remains
    undetected there.
- Ground position without Veo (`line_check.py`): If a foot stands on a pitch line, the true position is known.
  - **Result**: The finished scene is accurate to 0.1–0.4 m at the central lines. Box bottom edge and Veo
    place the players about 1 m too close to the camera, because the box extends 4–5 pixels below the foot.
  - **Far touchline**: 1 pixel there corresponds to about 0.5 m in depth.
- Dependence on Veo: In operation without Veo, no Veo file is read any more (`no_veo_check.py` proves this).
  - **Match folder**: Match periods, clock and teams come from `match.json` (`own_match.py`).
  - **Calibration**: It starts from a grid of possible camera positions and needs only hand-picked points.
  - **Remains**: The lens data of the camera (`camera_alignment.json`) are properties of the camera and remain
    an input. Own cameras need their own lens calibration.
- `veo_looks.py` takes the appearance of each player from the video: Every spot of the body surface is
  laid into the camera image with the calculated pose (each body part
  realigned to its detected joint points, occlusion via a depth buffer of all players) and its colour is averaged
  over all frames of the scene. Grass does not count (not even in shadow); pixels that stand out clearly from the empty pitch
  count more. Spots never seen come from the opposite side or from the team; players
  who cannot be seen in the video wear the mean of their team. Result: `looks.png` (one tile
  of 128 × 128 texels per player) and `looks` in `meta.json`. Coarse, because the players in the video are only 50 to 120
  pixels tall: faces and shirt numbers cannot be recognised in the texture (the viewer prints the number that was read on top),
  the light of the match day is in the colours.
- Image AI views (`looks_ai.py`, sequence see step 9 above; report with attempts and an image comparison of the models in
  `docs/texture-alignment/README.md`): `photo_candidates.py` chooses the best video frames per player (back, chest, sides),
  `team_detect.py` detects team colours and long sleeves itself (the back lettering only if it is confidently legible, otherwise the back stays plain),
  `photo_ai.py` has an image AI (default GPT Image 2.5 via OpenRouter, Meta Muse as a fallback; comparison in `photo_ai_bench.py`) generate a straight view from crop,
  colours and number (the front view gets the back view as a reference), `looks_from_photo.py` lays the views over the joint points
  onto trunk, head, legs and arms of the avatar. `kit_sheet.py` has a sheet drawn per team with shirt (front, back, without number), shorts and socks individually on a neutral background (about 0.04 to 0.08 USD per sheet), `kit_player.py` reads per player base layer and boot colour from the video texture; `web/app/lib/scene/garments.js` uses these to put on own clothing shells by default (`?kit=0` shows the old body texture). The face is a plausible substitute, not a likeness. The images go to a third-party service (youth players): decide deliberately.
- Template figure (feature 017, `tools/template_build.py PRESET`; MakeHuman/MPFB in Blender, CC0): one body per preset with
  face, hair styles and modelled garments. Per player from the image-AI views: `hair_style.py SCENE --ai-dir AI_DIR` measures hair
  length and colour (`looks.hair`), `face_atlas.py SCENE --ai-dir AI_DIR` lays the face of the front view onto the template's skin
  texture by facial landmarks (`faces/<player>.png`, `looks.face`). `face_atlas.py` needs MediaPipe and its Face Landmarker model:
  `uv pip install --python .venv/bin/python mediapipe==1.2.3` and
  `curl -L -o models/face_landmarker.task https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task`
  (sha256 `64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff`; MediaPipe and the model are Apache-2.0).
- Controlling a player (preview): `/play?match=SCENE&player=own-6` (http://127.0.0.1:8765), W A S D, Shift, Space, E. Values per player in `web/app/lib/play/profile.ts`, rating from the paths with `tools/player_rating.py`; see `docs/play/README.md`.
- Intermediate results are stored next to the detections: `*.det.json.keypoints.npz` (joint points per box),
  `*.det.json.virtual.npz` (search for players without a box) and `*.det.json.players.npz` (joint points,
  body height and lying per player, for `veo_looks.py`). They stay local with the raw data.
- Backdrop and aerial image: `veo_ground.py` computes the grass with its lines from the video into the top view,
  `veo_backdrop.py` puts the background image onto vertical surfaces behind the far side and the goals. The
  backdrop is accurate only from the camera location; the camera side is missing. The lines come from the
  photo, not from standard dimensions.
- Limits: one viewpoint, players about 55 pixels tall. What happens across the viewing direction is
  measured; the depth of the pose is inferred. Jumps are lost (feet always stand on the
  grass). The identification of the teams (red, green, yellow for referees) is fixed
  for the detection; the appearance of the figures comes from the video.
- Computing time per 25 seconds of video (RTX A2000): joint points about 2 minutes, `veo_scene.py` about 80 seconds,
  plus the person detection. `veo_keypoints.py` with `--camera` computes only people on the pitch (up to 2 m
  beside it) and uses the small ViTPose model. With `--model models/vitpose-plus-huge` it takes about
  five times longer; the points of both models lie on average 0.5 pixels apart, the finished poses
  on average 2 cm (every tenth joint more than 10 cm). `veo_scene.py` is built for short scenes; a whole
  half would have to be computed in sections and assembled, which does not exist yet.
- Detector comparison (`detector_bench.py`, building blocks in `detector_fusion.py`): pits YOLO11m (today), YOLO26m/x, SAHI tiles
  and RF-DETR against each other on the same scenes and measures via the own tracking and the ball search respectively, with Veo only as a second
  opinion. SAHI and RF-DETR need an environment of their own (see the head of the file). State as of 2026-11-28 on scenes 705 and 722
  of the Veo panorama (coverage / purity / identity switches against Veo): YOLO11m 94/93/7 and 91/90/7; YOLO26m (threshold 0.3)
  95/94/1 and 92/88/5; SAHI + YOLO11m 93/94/1 and 90/91/2, but seven times slower; RF-DETR with tiles 95/94/3 and 92/89/3
  (Apache-2.0, but clearly more tracks per player); RF-DETR on the whole lens and the x sizes are not better.
  Ball: YOLO26m finds it more often (71 % and 47 % instead of 64 % and 33 %), but with more outliers; filling gaps of the YOLO11m track
  with YOLO26m (`ball-merge`) gives the coverage of YOLO26m with fewer outliers. SAHI brings nothing for the ball, RF-DETR
  many false hits. Two scenes with 18 players each: differences of one to two points are noise, and the ranking
  applies only to the panorama; measure again with the individual cameras.
- Library evaluation, feature 029: results in `specs/029-library-evaluation/summary.md` (register, one record per candidate, decision table).
- three r187 upgrade, feature 030: viewer on three 0.187.0, look judged blind by the owner (`specs/030-three-r187-upgrade/look-decision.md`).
  58 candidates were tracked; earlier detector measurements are reused, and licence is recorded, not a filter. One measured
  COMPLEMENT remains (Spark splat stadium); three r187, Poly Haven HDRI, glTF-Transform and SoccerTrack v2 stay KEEP OWN under the registered
  criteria. `detector_bench.py measure --tracker NAME` scores another tracker (ByteTrack, BoT-SORT, OC-SORT) by the
  same numbers. Nothing was added to the project dependencies.
- Check licences before passing anything on: Ultralytics YOLO (people and ball, `veo_detect.py`, `veo_ball.py`)
  is under AGPL-3.0; anyone who passes the tool on or offers it as a service must disclose the source code.
  ViTPose and DINOv2 (appearance, `appearance.py`) are under Apache-2.0. The body model of the figures (`web/models/player/player.glb`, Quaternius "Universal Base
  Characters") is CC0. The movement templates (standing, walking, running) are still read by `motion_clips.py` from
  `web/models/Xbot.glb`; they come from the three.js examples and originally from Mixamo (Adobe);
  the terms for passing them on have not been checked.

## Photorealistic players (feature 034)

A finished scene from the Veo panorama can be shown with photorealistic figures: Gaussian splats made from two pictures per player, moved by
what the video shows. It needs a CUDA graphics card with 8 GB and three models from other projects. Their setup and licences (some allow only
non-commercial use) are in [docs/photoreal-models.md](docs/photoreal-models.md).

```bash
# SCENE.json names scene, camera, video, detections and teams (specs/034-photoreal-pipeline/contracts/build.md)
.venv/bin/python tools/figures/build.py data/work/figures/SCENE.json
# then http://127.0.0.1:8765/photoreal?match=SCENE
```

The command can be stopped and started again, and `--only STEP,...` or `--players ID,...` limit it. For ten seconds of play expect about eight minutes per
player. A player whose pictures were used in an earlier scene brings the figure along and takes about a minute and a half. It never orders pictures: for players without
any, `data/work/figures/SCENE/logs/who.log` holds the command of the image AI, which costs money and is started by a person. Until every player
has a figure, the page says who is missing. Pictures, figures and the pictures of the surroundings show real people and stay in the git-ignored
`data/work/`.

## How close is the scene to the video (feature 019)

The fidelity report renders a scene with the real viewer from the video's lens and measures it against the raw clip at chosen moments
(position, overlap, colour per body region, pitch). Each tool below measures one more attribute from the video and records where every
attribute comes from (`looks.origin`: measured, image-AI or default). Footage, crops and reports show minors and stay under the
git-ignored `web/data/<scene>/fidelity/` and `data/work/`. Run them in the devShell (`nix develop`), after `pnpm -C web generate` when the
viewer changed: the report refuses an outdated build.

```bash
C=$W/camera.json; V=data/raw/veo/2026-11-01/scenes/nah_1466.mp4; D=$W/nah/nah.det.json; S=web/data/veo-szene-nah-ki
python tools/fidelity_report.py veo-szene-nah-ki --camera $C --video $V --detections $D --set-baseline   # first run: the baseline
python tools/fidelity_report.py veo-szene-nah-ki --against baseline        # every later step; the page is /fidelity?match=…
python tools/body_girth.py $S $C $V $D                # girth class (slim | average | broad) and the matching template figure
python tools/keeper_role.py $S $C $V $D               # kits of their own (goalkeepers), goalkeeper role, the team that defends the goal
python tools/looks_calibrate.py veo-szene-nah-ki      # hair and boot tints matched to the video on frames away from the moments
python tools/player_samples.py veo-szene-nah-ki       # every player every 0.5 s: cut-out + skin and kit colours (data/work/samples/)
python tools/skin_video.py veo-szene-nah-ki --level 0.175  # skin per player: face against turf, pitch level, natural hue (docs/calibration-cube/)
python tools/team_text.py data/work/team-text --scene $V $D $C $W/background.png $S --number   # the team's number print
python tools/kit_sheet.py --check data/work/kit/own_kit.png      # blotches and specks of a kit sheet (exit 1: needs a new one)
python tools/light_estimate.py $S $C $V $D $W/background.png [--fit-grade]   # sun or overcast from the players' shadows
python tools/face_video.py $S $C $V $D                # skin, head shape and hairline from frontal frames
python tools/provenance.py $S --derive                # origins for a scene built before; --summary prints the shares
```

Each tool has `--dry-run` (or prints before it writes) and its tests under `tests/` (`.venv/bin/python -m unittest discover -s tests -t .`; without `-t .` the tests under
`tests/live` cannot import the `live` package). CI (`.github/workflows/ci.yml`) runs them with the packages of `requirements-test.txt`
and a CPU build of torch, next to the code checks and `pnpm lint|typecheck|test`.
Image-AI pictures (kit sheets, views, faces) are not recoloured: these tools only read them. Details: `specs/019-photoreal-recreation/`.

## Data format `matchspace-track` (version 1)

Interface between reconstruction and viewer. A match is a folder.

**`meta.json`**

| Field | Meaning |
|---|---|
| `fps`, `frames` | Sampling rate and number of frames |
| `pitch` | `length` and `width` in metres; optionally `texture` (`file`: aerial image of the pitch, row 0 = far side; `margin`: border around the field in metres, a number or `{left, right, far, near}`; `fade`: width of the transition into the surroundings per side) and `backdrop` (`sky`: colour, `walls`: images on vertical surfaces with `file`, `from` and `to` in field coordinates, `base`, `height`, optionally `open` for the freely ending end) |
| `teams` | Name and colour per team |
| `periods` | Halves with `startFrame` and `endFrame` |
| `entities` | Players and ball in the order in which they appear in `tracks.bin` |
| `tracks` | File name, data type, `scale` (metres per unit), `missing` (value for "not captured") |
| `poses` | optional: skeleton definition and location of the pose files |

**`tracks.bin`**: Position per object on the ground. `int16` little-endian, order
frame → object → `x, y, z`, unit centimetres.

Coordinates: origin at the kick-off spot, `x` along the length, `y` along the width, `z` up.

**`poses/000.bin`, `poses/001.bin`, …**: 3D joint positions in blocks of
`chunkFrames` frames, which the viewer reloads on demand. `int16` little-endian,
order frame → player → joint → `x, y, z`, unit millimetres, relative to the
ground position of the player from `tracks.bin`, axes like the field. Players in the
order of `entities` (without the ball).

`poses.skeleton` defines joints and bones, the viewer draws whatever is stated there.
Currently 20 joints: pelvis, neck, head, nose, shoulders, elbows, wrists,
hips, knees, ankles, heels, toes. The chest frame and the clavicle lift of the
viewer are derived from the shoulder joints and the neck; no further joints are
stored. If a block or a player in it is missing,
the viewer shows the simple figure.

Not yet included: uncertainty per measurement, ball height from real data, freely
definable field markings, joint rotations for textured avatars.

## Scene service

`tools/scene_service.py` delivers finished scenes to another application, today vereinsfunk, over byte ranges and only with a short-lived
signed token of that application. It needs the Python standard library alone and no graphics card; run it behind a reverse proxy that
speaks HTTPS. Settings, data folder and requests are described at the top of the file.

On a server it runs from the image `ghcr.io/haexor/matchspace-scene-service` (port 8770, data folder mounted at `/data`, with
`MATCHSPACE_SECRET` and `MATCHSPACE_ORIGIN`,
the latter a comma-separated list of the addresses that may read, including those of an installed app). A finished scene gets there from the computer that built it:

```bash
python tools/scene_upload.py web/data/SCENE --team TEAM_ID --opponent "SV Gäste" --date 2026-11-01 --minute 14 --to USER@HOST:/path/to/data
```
