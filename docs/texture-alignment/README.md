# Experiment report: Why the shirt number is distorted and smeared

As of 2026-11-26, close scene `nah_1466.mp4`.
The images (`*.png`) are stored locally under `data/work/doku-bilder/textur-ausrichtung/` and are not checked in: they show video footage of youth players, and the repository is public. Measurements with the back print of own-6, opponent-15, own-15 (white number).

## Starting point

The views texture (`veo_looks.py --views 4 --mask`) takes the back print from a single video frame.
In the viewer, however, the number is narrow, stretched in length and washed out ("6" looks like "8").

*Image (local, not checked in): `00-viewer-vorher-nachher-ansichten.png` – viewer before/after*

## Experiment 1: Lay the grid of torso points over the photo

For each video frame the model lays a grid of torso points on the player (red = back). Two almost adjacent frames (21 and 23):
The "6" lies once on the left and once in the middle of the grid, although the player has hardly moved.

*Image (local, not checked in): `01-raster-auf-foto-bild21-23.png` – grid, frames 21 and 23*
*Image (local, not checked in): `02-raster-auf-foto-bild22.png` – grid, frame 22*

Measured (white pixels of the print, position in the model): spread of the angle 16° (own-6), 33° (opponent-15), 29° (own-15).
Important for putting this into perspective: The tile has 64 texels around the torso, i.e. 5.6° per texel. 16° is about 3 texels, the number is about 8 texels wide.
That is a fifth of the number's width, not as wide as the number. (My first estimate was too large there.)

## Experiment 2: Track the torso rotation per frame (`--rotation`)

Per frame and player, search a rotation of ±40° at which the torso fits the mean best; two rounds. Off by default.

| | Spread before | after |
|---|---|---|
| own-6, angle of the number | 16.0° | 13.8° |
| Jump to neighbouring frame | 12.3° | 10.1° |

Almost no effect.

## Experiment 3: Alignment to a single sharp back frame

Frame 22 as the reference; for each other back frame, a rotation of ±40° and a shift of ±4 px were searched (118 frames).

| | before | after |
|---|---|---|
| Spread of the angle | 16.7° | 17.0° |
| Spread of the row | 5.3 texels | 6.0 texels |

No improvement, the fit stays poor (colour distance 50 to 60). The error is not rigid (rotation/shift), but noisy from frame to frame.

*Image (local, not checked in): `03-rueckenkachel-referenz-vorher-nachher.png` – back tile: reference, mean unaligned, aligned*

## Experiment 4: Smooth the pose over time (measuring tool: `harness.py`, scratchpad)

Smooth the joint-point offset and/or world joints with a Gaussian over time (σ = 1.5 and 3 frames). Measurement: spread of the number angle / jump to neighbouring frame (degrees):

| Variant | own-6 | opponent-15 | own-15 | own-5 | opponent-7 |
|---|---|---|---|---|---|
| Current state | 16.8 / 9.6 | 18.9 / 13.7 | 18.2 / 11.8 | 4.1 / 3.7 | 26.4 / 13.0 |
| without offset to the joint points | 27.5 / 11.9 | 28.5 / 16.0 | 37.5 / 13.8 | 6.3 / 4.4 | 14.9 / 8.9 |
| offset smoothed σ=3 | 16.4 / 9.7 | 18.5 / 12.5 | 15.8 / 14.6 | 4.2 / 4.0 | 27.8 / 17.2 |
| world joints smoothed σ=3 | 15.7 / 9.9 | 19.9 / 11.6 | 18.2 / 14.8 | 3.4 / 3.2 | 30.5 / 14.6 |
| both σ=3 | 16.9 / 9.5 | 18.1 / 11.2 | 15.3 / 12.9 | 3.9 / 3.4 | 26.6 / 11.9 |

Smoothing changes nothing. So the noise is not a high-frequency jitter of the joints. The offset to the detected joint points helps (without it, it is worse for 4 of 5 players).
Side observation: The row spread (5 to 7 texels) is larger than the angle spread (3 texels). Vertically the position is less certain than laterally.
Raw: [exp1-glaettung.log.txt](exp1-glaettung.log.txt). The white number detection is coarse (lettering, occlusion): differences below about 3° are not reliable.

## Experiment 5: Do the capture model and the viewer avatar fit together?

Finding in the code: The viewer (`web/app/lib/scene/avatar-look.js`) reads the texture by the **polar angle** of the mesh points around the torso axis.
`looks_surface.surface()` wrote it by the **ellipse parameter**. With the narrow torso (0.14 m wide, 0.095 m deep), features end up
in the viewer about 30 % closer to the middle of the back than where they sit on the player (e.g. 10° ellipse parameter = 2.4 cm, in the viewer 1.7 cm).
Fixed: `surface()` now uses the polar angle (radius ρ(φ) = 1/√((cos φ/rz)² + (sin φ/rx)²)).
The scenes were recomputed with the fix (`veo-scene-close-polar-views`, `veo-scene-close-polar-mean`).

Left old, right with polar angle (views texture): The number is slightly wider, but stretched further in length. So the error is not fixed.

*Image (local, not checked in): `04-viewer-ansichten-alt-vs-polar.png` – views old vs. polar*
*Image (local, not checked in): `06-rumpfkacheln-alt-vs-polar.png` – torso tiles old vs. polar (per player: left old, right polar)*

For the mean with the cleanly printed viewer number (default route, left old, right polar) hardly any difference is visible:

*Image (local, not checked in): `07-viewer-mittel-alt-vs-polar.png` – mean old vs. polar*

## Experiment 6: Checkerboard on the avatar

Instead of the video texture, a checkerboard (cells of 8 × 8 texels, middle of the back black, front blue, green line every 16 rows) was put into the atlas and viewed in the viewer
(`veo-scene-close-grid`).

*Image (local, not checked in): `05-viewer-schachbrett-auf-avatar.png` – checkerboard on the avatar*

Result: At the middle of the back, the cells are about twice as tall as wide (measured in the image: approx. 28 px × 65 px). The capture model expects for 8 × 8 texels about
7.6 cm × 10.6 cm (aspect ratio 1 : 1.4, at spine length 0.5 m). The avatar shows about 6.7 cm × 13 cm. Two deviations:
- The avatar's back is flatter/narrower than the ellipse in the model (laterally 3.4 instead of 3.8 cm per 22.5°).
- The spine length in the avatar is larger than in the capture model (approx. 0.6 instead of 0.5 m, roughly estimated, not measured).
Together this gives a vertical stretching of the print in the viewer by about 1.3 to 1.4. The numbers are estimated from the image.

**Correction (after experiment 7):** Measured directly on the mesh, the cells are 1.1 cm tall and 1.4 cm wide per texel, i.e. almost square. The estimate from the image was too coarse (perspective, scale), and this explanation of the distortion was wrong.

## Experiment 7: Capture directly on the real avatar mesh (as in video games)

I answered the question of whether the capture model deviates from the viewer mesh in such a way that it no longer exists:
- `tools/avatar_bake.py` reads from the running viewer (hook `?bake=1` in `web/app/pages/index.vue`) the mesh in the rest pose and, per frame, the bone matrices of all figures (250 frames, 20 figures, about 100 s).
- `tools/avatar_mesh.py` computes for each texel of the tile the triangle of the mesh (from the viewer's texture coordinates) and from it, per frame, world point and normal with the viewer's skin weights.
- `veo_looks.py --mesh PKL` lays the video frames onto exactly these points. Where the mesh has no surface (below the hip, above the shoulders), the old model remains.
- Check: Hip (t=0) and shoulder (t=1) of the mesh lie within 2 cm of the joint points of the data; the spine is 0.389 m in the mesh, 0.414 m in the data.
- Row spacing in the mesh 1.1 cm, column spacing at the back 1.4 cm (ratio 0.8; a print 15 texels wide and 18 rows tall is thus about 1 : 1 wide to tall).

Result: The number looks almost the same (left cylinder with polar angle, right real mesh). So the difference between model and mesh was **not** the main cause.

*Image (local, not checked in): `08-viewer-netzaufnahme-vs-zylinder.png` – mesh capture vs. cylinder*

## Experiment 8: What really made the number narrow

A single frame (frame 22, own-6) laid into the tile, cylinder on top, mesh below: The number there is 15 texels wide and 18 rows tall, i.e. normally proportioned.
In the finished views texture it was only about 7 texels wide. The reason is in the filter of `view_texture`: Values that deviate more than `VIEW_OUTLIER` from the blurred mean do not count.
White print on a red shirt is 150 to 300 away from the mean (the mean is pink at that spot). With 110, only the middle of the number remained: narrow and tall.

*Image (local, not checked in): `09-einzelbild-atlas-zylinder-oben-netz-unten.png` – single frame in the atlas*

Filter for the torso practically off (400): The number becomes wide and connected, the sponsor lettering above it legible (right):

*Image (local, not checked in): `10-viewer-filter-110-vs-aus.png` – filter 110 vs. off*

Side effect: Without the filter, foreign colours tint the head (green player with a red face, left). Therefore now per part: torso 400, head 110 (right).

*Image (local, not checked in): `11-viewer-kopf-ohne-filter-vs-kopf-gefiltert.png` – head without filter vs. head filtered*

## Experiment 9: Only one frame for the back (`--depth 1`)

Up to two further frames were allowed to fill gaps of the best frame (`--depth 3`). With `--depth 1`, the back comes only from the best frame. The result in the viewer is the same:
The number already comes from a single frame at depth 3. So the blur is not due to blending, but to the source frame.

*Image (local, not checked in): `13-viewer-tiefe3-vs-tiefe1.png` – depth 3 vs. depth 1*

Orbit around own-6 with the texture from one frame (rotation −90° to 225°): From behind, the number is seen as a white block with dark spots; from oblique angles it looks narrow because of perspective.

*Image (local, not checked in): `12-viewer-umlauf-eins-ansichten.png` – orbit*

## Experiment 10: Sharp photo instead of video frames (image AI)

The user prepared the small Veo crop of opponent-15 (148 × 166 px, [23](23-eingabe-veo-ausschnitt-opponent-15.png)) with Nano Banana into a sharp back view ([22](22-eingabe-ki-rueckansicht-opponent-15.png)).
The lettering above is invented, the number is right. `tools/looks_from_photo.py` puts this photo onto the avatar:
- Find person and shirt in the photo (`models/yolo11x-seg.pt`, green pixels in the person mask). Hem and collar determine the height, the width at half torso height determines the width: the shirt in the photo is laid onto the avatar's shirt (like a UV unwrap laid by hand).
- Each texel of the back (mesh in the rest pose, `AvatarMesh.rest_points`) reads the colour at its position in the photo (tile at four times the size).
- Match the colours to the video texture (quantiles per channel), shirt area only, up to 75° around the middle of the back, faded softly into the video texture.

*Image (local, not checked in): `18-foto-abbildung-auf-avatar.png` – mapping on the photo*
*Image (local, not checked in): `19-foto-rumpfkachel-vorher-nachher.png` – torso tile: video (left), photo (right)*

In the viewer (left video, right photo; green player = opponent-15):

*Image (local, not checked in): `20-viewer-video-vs-foto.png` – video vs. photo*
*Image (local, not checked in): `21-viewer-umlauf-foto.png` – orbit*

Result: Back sharp, "15" and lettering legible, stable from all sides.

Open with this route: only the back of the torso; front, sides, arms, shorts, head each from a photo of their own; the lettering is invented by the AI (sponsor); neck and transition to the video texture at the sides slightly visible.

## Experiment 11: Automation (status)

Goal: automatically pick suitable photos out of the video per player, have an image AI turn them into sharp views (with known number and known shirt text in the prompt) and put them onto the avatar.
- `tools/photo_candidates.py` (done): picks from the scene data, per player, the best crops for back/front/left/right (frontality, size in pixels, unobstructed, fully in frame, sharpest among the best) and cuts them out of the video. Close scene: 8 of 19 players have a usable back view or more, the rest stand too far away (under 60 px). Over the whole match (player assignment across scenes) there will be more.
- `tools/looks_from_photo.py` (done for torso back): puts a photo onto the avatar.
- `/player` page (`web/app/pages/player.vue`, done): a single player as a 3D model with turntable, free camera, pose from a selectable frame.
- Open: AI connection (swappable provider, cache, dry run without a call), prompt from facts (number, colours, shirt text per team, hair and face from the crop), putting on front, shorts, arms and head (face, hair).

## Experiment 12: Image AI comparison via OpenRouter (6 cases × 6 models)

`tools/photo_ai_bench.py` (key from `.env`), results under `data/work/ai-bench/` (not in the repo, children's images), images per case: `ki-vergleich-*.png` in this folder.
Prompt from facts (view, number, shirt colours, lettering per team), with a note to ignore the pose and rotation of the crop and to stand exactly facing away/towards/sideways.
Judgement: Claude Sonnet 5.5 as judge (judges very leniently, hardly any differences in photo and errors). Costs: from OpenRouter (`costs.jsonl`).

| Model | USD/image | Number/lettering correct (of 6) | Remark |
|---|---|---|---|
| meta/muse-image | 0.010 | 5/5, 5/5 | cheapest; upright after prompt addition; faces and backgrounds natural |
| openai/gpt-image-2.5-flare | 0.010–0.054 (mean 0.020) | 5/6, 5/6 | cost varies per call |
| openai/gpt-image-2.5-sunburst | 0.010–0.054 (mean 0.026) | 6/6, 6/6 | |
| google/gemini-nano-banana-2.1 | 0.039 | 6/6, 6/6 | fastest (11 s); for own-5 the figure walks instead of standing |
| black-forest-labs/flux-3-image | 0.048 | 5/6, 6/6 | puts a wrong number on the chest for opponent-7 |
| x-ai/grok-imagine-image-2.0 | 0.070 | 4/6, 4/6 | most expensive, more often wrong number/lettering |
| microsoft/mai-image-2.7 | – | – | content moderation blocks (child in the input image) |

Important: With small crops (own-5: 80 px tall, opponent-7 front view: 108 px), every model invents face, hair colour and skin tone, and the models invent different people. Shirt colour, number and lettering are reliable (they are in the prompt), the person is not.

## What remains

- **Fixed:** The number is no longer too narrow. That was the filter, not the pose and not the mesh.
- **Still blurry:** A "6" is only a white block with dark spots. The player is 85 to 140 px tall, the number in the video about 8 × 12 px. More sharpness is only possible via several frames, and these are, because of the torso position, ±3 texels apart laterally and ±5 texels vertically (experiments 1 to 4).
- **Pragmatic solution:** Lettering and fabric from the video, number printed as clean type by the viewer (number is known). For that, `looks_clean.py` only has to cover the number field and not the whole back.
- **Not solved:** Forearm blotches (arm pose); torso position per frame (twisting, not rigid).
- **Usable as a tool:** `avatar_bake.py` and `avatar_mesh.py` are now there and can later also be used for arms and legs (`--mesh`), same texture coordinates as in the viewer.

## Note on checking

Port 8765 is currently occupied by another session (`matchspace.worktrees/main-view/web`, without my changes to `web/app/lib/scene/avatar.js`/`web/app/lib/scene/looks.js`).
There the viewer additionally shows the printed number for views scenes. For this report a separate server is running: `cd web && python3 -m http.server 8777`,
comparison page: `http://localhost:8777/data/vergleich.html?a=SCENE&b=SCENE`.

## Experiment 13: Image AI connection (`tools/photo_ai.py`)

Ranking of the comparison (6 cases, judgement of the language model + your stars): 1. GPT Image 2.5 Sunburst (92.5; 5.0 stars), 2. Nano Banana 2.1 (90.0), 3. GPT Image 2.5 Flare (87.3), 4. Meta Muse (86.3; cheapest at 0.010 USD per image), 5. FLUX 3 (81.6), 6. Grok Imagine 2.0 (77.8; most expensive, number/lettering often wrong).

The connection uses Sunburst, Muse as a fallback on refusal/outage. Results are cached per player and view (checksum of prompt and crop): a second run costs nothing, a changed prompt regenerates only the affected images.

Run on the close scene (11 players, back + front, 17 images + 8 repeats of the front after a prompt change): 0.32 + 0.12 USD, on average 0.019 USD per image (Sunburst fluctuates between 0.010 / 0.017 / 0.054 per call).
Result: `ki-pipeline-uebersicht.png` (backs, number and lettering are right), `ki-pipeline-vorn.png` (fronts).
First front views invented chest logos and a wrong number on the chest (opponent-1001: back 42, front 14); since then the prompt says what is on the front of the shirt (`front` in teams.json, default: plain, no print).
Consistency: The front view gets the finished back view as a second image (hair, skin tone, build as there; `ki-pipeline-hinten-vorn.png`). Cost of this pass 0.12 USD for 6 front views (mean 0.020).
Open: The face remains a plausible substitute from a 40 px face, no likeness. For players without a known number (id from 1000), the model reads the number from the crop and prints it in part despite the instruction (own-1006: 7, own-1007: 9, opponent-1001: 42); this is not checked and may be wrong. The number must come from the squad or a digit recogniser. The back lettering in teams.json is still test text.

## Experiment 14: Back and front view from the image AI onto the avatar (`tools/looks_from_photo.py`)

Instead of lettering/shirt masks (which only worked for green shirts), the pose (`yolo11x-pose`: shoulders, hips, knees, ankles; plus crown from the person mask) lays the avatar mesh into the photo: vertically piecewise linear, the width per level from the distance of the left/right joints. The AI views stand upright, the joints are found with confidence 1.0. Torso, head, thighs and lower legs read their colour in the photo (only within the person mask); the blend angle chooses back or front view per texel (soft up to 75°, at the sides the video texture remains). Arms remain from the video (the avatar's rest pose is a T-pose).
Stumbling blocks: The person mask breaks off at the shorts at `imgsz=1280` (legs were missing, weight 0), at 640 it is complete; team colour must not go into the code (the old version only worked for green).
Call for all players of an AI folder: `looks_from_photo.py SCENE MESH.pkl --ai-dir data/work/ai-views --output web/data/veo-scene-close-ai`.
Result: `ki-viewer-vergleich.png` (rows: video texture / AI texture; players opponent-7 and own-1006 at six rotation angles): back lettering, number, hair and face sharp, collar and legs without video blur. In the viewer: `/player?match=veo-scene-close-ai&player=own-5`.
Limits: Arms (forearm blotches) unchanged; feet/boots from the video; seam between torso/legs possibly visible; numbers of players without a squad number are AI readings.

## Experiment 15: One command per scene (`tools/looks_ai.py`)

`looks_ai.py VIDEO DETECTIONS CAMERA BACKGROUND SCENE MESH.pkl TEAMS.json --work-dir WORK_DIR --output OUTPUT_SCENE [--dry-run]` ties the three steps together: choose crops (`photo_candidates`), image AI (`photo_ai`, with cache and cost limit), views onto the avatars (`looks_from_photo --ai-dir`). `--dry-run` only chooses the crops and states the number of images and cost (here: 17 images, mean 0.56 USD, upper limit 0.92 USD), without an AI call. Checked: A run from the cache produces the same `looks.png` as the individual steps (byte-identical), cost 0.

## Experiment 16: Detect team data yourself (`tools/team_detect.py`, `tools/team_text.py`)

Veo's export only supplies age group and colours (`ownColor`, `opponentColor`), no club names. `team_detect.py` therefore detects from the video:
- **Colours** (shirt, shorts, socks) named from the video texture by hue/saturation (video makes white bluish and dark, the hue remains). Result: opponent green/white/white, us red/red/red.
- **Long black sleeves** from the real crops (dark share at the torso sides, median over the players), not from the texture (forearms there contaminated by the arm blotches).
- **Back lettering:** `team_text.py` rectifies the back area from many frames (`team-text-stapel.png`, shoulders/hip from the pose, ECC alignment); an image model reads only what can be seen (`?` for illegible). Result here: opponent "SV E…" (confidence 0.3–0.35), us "?E??A" (0.15–0.2): not legible (lettering 3 px thick, only 8 back views, the pose is slightly twisted per frame, averaging becomes blurry). The text is only adopted from confidence 0.7 and without `?`, otherwise the back stays without lettering (`backTextRead` records the reading).
The test lettering ("SV Eilendorf", "SV Beispiel") was freely invented and did not match the real print ("SV E…").

Prompt correction: With an unknown number and no lettering, the prompt now says "Rücken völlig glatt, nichts drucken" (back completely plain, print nothing); before, the model printed a number (8, 0, 9) despite "no number" and for opponent-1001 even "SC Leipzig". Result: `ki-ruecken-ohne-text.png`.
`looks_ai.py` no longer needs a `teams.json` (WORK_DIR/teams.json is detected and can be corrected there).

## Experiment 17: Back lettering from more frames of the same camera (`team_text.py --scene` several times)

Question: Does the lettering become legible if more observations from the same camera are combined? All existing scenes (close scene, panorama 705 and 722), per team 67–79 rectified back areas from 13–14 players, aligned together (shift, ECC) and averaged. Result (`team-text-alle-szenen.png`): no.
- The mean is blurrier than the best single frames (pose and perspective differ per frame, a pure shift is not enough for alignment).
- The image model reads nothing at all from the stack (confidence 0.05); from the individual crops of the close scene came "SV E…" (0.3). More frames bring no new information with this camera: the lettering is 2–4 px tall, the limit lies in the resolution.
- The panorama scenes contain players up to 115 px tall, but without recognisable lettering.
Consequence: More resolution (close camera, second perspective) is the lever, not more frames. A mean from several cameras can only help after real registration (perspective per frame, not just shift); with shift alone it stays blurry.
Stumbling block: For panorama scenes, the video comes from `det["video"]` (e.g. `data/work/.../scene_705.mp4`), not the whole panorama; otherwise the frame numbers are wrong (grass instead of back).

## Experiment 18: Veo `standard` video as a second perspective?

The export (`export.json`, `videos[0].url`) contains the public address of the `standard` video (1920×1080, 30 fps, 3.4 GB, follows the action). A 25 s section around the close scene (second 1470) can be cut directly from the stream without login (`ffmpeg -ss 1470 -i URL -t 25 -c copy`, 19 MB).
Measurement (every 15th frame, persons filtered by shirt colour green/red): players 67 px tall at the median, >100 px in at least one in 45 of 50 frames, >120 px in 26 of 50. That corresponds to our close scene from the panorama (120–131 px), i.e. no better resolution. For 3 px lettering that is not enough. The `standard` video is thus a second, independent view (other angles, other moments), but no gain in resolution.

## Experiment 19: Arms from the AI views (`looks_from_photo.py`)

The avatar stands in a T-pose, the arms in the photo hang down. Each arm bone (shoulder–elbow, elbow–wrist) is rotated in the image plane (rotation about the depth axis, the front stays in front) from the T position into the direction of the pose points and scaled to their length (`project_arm`). Result: `ki-arme-vergleich.png`: short sleeve, black lower sleeve, hands, instead of the arm blotches from the video.
What was necessary (order of the errors):
1. Colour correction not from the arm's video texture: It is itself contaminated (arm blotches); with it, the opponent's arms turned green. The curve from the torso (almost only red/green) also discolours black and skin. A single brightness factor now applies (ratio video/photo at the torso).
2. Blend angle up to 115° (arm sides that neither front nor back photo sees frontally are almost uniform in colour).
3. Thin arms: edge of the mask removed, edge texels read the nearest point inside the sleeve (`snap_inside`).
4. Yellow-green stripes on the arm: The person mask fills the gap between arm and body, where grass is. Everything in grass colour (Lab distance < 22 from the median outside the person) does not count as part of the person for the arms.
Open: Feet/boots from the video; side views not integrated.

## Experiment 20: Side views and feet

`photo_ai.py` now also generates left/right (in stages: back, front with the back as reference, sides with front and back as references; the prompt names the viewing direction: from the left the figure looks towards image left). 18 side views cost 0.41 USD (mean 0.023). Hair, face, build and clothing match the other views.
`photo_mapping.py` (`fit_side`): In the side view, the image width carries the depth (z of the avatar): `u = u_plane + direction · (z − z_plane) · scale`. The viewing direction (nose towards hip) decides which side the photo really shows. The hanging arm covers the torso side in the side view: nothing is read there (arm band from the pose points). Feet now also come from the photos.
Errors until it was right:
1. Side view produced green spots on shorts and socks: The person mask fills the gap between the legs. The same grass mask as for the arms (`snap_inside`) now applies to arms, legs, feet and all side views.
2. Grass colour from the whole background was a mean of sky, trees and grass (own-1006): only the lower part of the image counts.
3. Quantile curve per part from the contaminated video texture pulled knee pads into the green, a channel factor coloured the skin at the knee bright green. Legs, feet and side views therefore get only a brightness factor; the head keeps the quantile curve (otherwise yellow faces).

## Experiment 21: Use the AI images unchanged, average nothing, no video as filler

Feedback on experiment 20: Arms and boots did not fit, the black base layer blurred with the red shirt, and the textures looked spongy again. Cause: The transfer step again computed means and matchings (colour curves and factors against the video texture, weighted blending with the video, filling from neighbours). In addition, the brightness factor of the arms was computed wrongly (median over all channel values together is almost zero for red, the front of every arm turned black).
Now (`looks_from_photo.py`):
- Each texel reads its colour unchanged from the one photo that sees it most frontally (front/back photo preferred, `FRONTAL_BIAS`); blending only at a narrow seam (`SEAM`). No colour matching to the video, no video texture in between.
- Arms from one photo (otherwise jaggies, because the sleeve length in the photos deviates slightly); the torso covered by the hanging arms is filled from the median of the photo texels of the same rows, the neck via the edge fix (nearest body point without grass colour).
And the photos themselves (`photo_ai.py`, `photo_candidates.py`):
- Views without a video crop are generated by GPT Image from the finished views of the same player (back/front, one side); the second side is the mirrored first (free).
- Lower thresholds for the crops (`--min-height 36 --min-frontal 0.7`): 18 of 19 players of the close scene get four AI views (before 11 with sometimes only one view). Cost of this pass 1.18 USD (of which 0.42 USD from regenerating the sides after their reference images had been added).
- Result: Head, arms, legs and feet 100 %, torso 92 to 95 % from the photos (the rest covered by the arm, filled from the photo texels). Only players with no crop at all (1 of 19) and soles/top of the head do not come from photos.
Open: Faces of players with a very small crop are invented (plausible, no likeness); on the opponent a greenish remainder stays at the neck; knee (skin between shorts and socks) looks blotchy in places; the hem has small dark spots.

## Experiment 22: Head, neck and edges (follow-up to experiment 21)

Feedback: Neck and head looked wrong, partly "two noses, four eyes", and the shirts had holes. What the close-ups in the viewer showed and what was changed (`looks_from_photo.py`):
1. **Two noses**: The side photos put eyes and nose offset next to the face. The head now reads them only in the narrow lateral strip (`HEAD_SIDE_NZ`, ears, temples), the face comes from the front photo alone. In addition, the head read dark hair/grass pixels into the face via `snap_inside` (spots under the eyes): The head now reads directly (only pixels in the mask).
2. **Crown green/white**: The crown lies in the photo at the edge of the mask, where grass or sky stands between the hairs. The last head rows continue the hair row below (`CROWN_T`).
3. **Neck**: It reads the nearest pixel with skin tone (hue a/b in Lab close to the face skin of the same player, `skin_reference`, `skin_like`); shirt, collar and hair drop out. The sides of the neck tube also read the front/back photo (before gaps, filled from the shirt: jagged ring).
4. **Sky as background**: In front of sky, trees or fence (instead of grass), gaps between arm and torso read white spots. `grass_mask` now also determines the background row by row from the photo (pixels right/left of the person).
5. **Arms**: Only the bone axis is mapped (the tube has its colour along the axis): no more jagged edge.
6. **Torso gaps** (covered by the arm) are filled by the median of the direct neighbours, not of the whole row (the back number pulled white into the sides).
Discarded: Neck skin already from `t > 1.05` or with a radius condition (green/pink spots at the shoulders).
Open (geometry, not texture): At elbow, hip, shoulder edge and between head and neck, the avatar's tubes penetrate each other (arm in torso, neck in head); the parts show through each other there (black/red jaggies, pink stripes at the hem). This can only be fixed in the mesh or in the pose. The face occupies only about 40 pixels of the head tile.

## Experiment 23: Clean part boundaries in the mesh and larger head area

The jaggies at elbow, knee and neck (experiment 22, "open") did not come from the texture, but from the division of the viewer mesh (`web/app/lib/scene/avatar-look.js`): Each mesh point belongs to a part of the texture by its largest skin weight, the shader gets part and coordinates (angle, t) of the three points of a triangle and interpolates them. Points at the joint computed their coordinates for the neighbouring part: two axes mixed in the triangle, the edge between sock band and skin or sleeve and lower sleeve ran as a sawtooth the size of a triangle.
Now (`splitSeams`):
- At joints (upper arm/lower arm, thigh/lower leg) the boundary is a plane perpendicular to the axis of the upper part. Triangles that cut it are split at the plane (new points per side, position and normal interpolated, skin weights from the nearer point). The boundary is a smooth ring.
- At the other part boundaries (torso/thigh, neck/head) a triangle belongs to the part of the majority of its points; the foreign points get copies with the coordinates of this part.
- The mesh then has more points; `tools/avatar_bake.py` reads it unchanged (re-bake: `avatar_bake.py SCENE OUTPUT.pkl --from 0 --to 1`, for player photos one frame is enough).
Larger head: The face occupied only about 32 pixels of the head tile. The head area now lies in the free lower right corner of the tile (`looks_surface.SEGMENTS`, 256 × 256 instead of 128 × 128 pixels at tile 512), the face gets about 64 pixels. Scenes in the old layout are converted by `looks_from_photo.migrate_layout` during transfer (head area copied scaled up, meta adjusted); the viewer reads the rectangles from the meta.
Remains: Penetrations where parts really pierce each other (lower arm behind the torso at the hip).

## Experiment 24: Hairstyle sits close to the head

Feedback: On some players the hair looked like a tall beehive. The cause is the geometry, not the texture: The model's hairstyles (`Hair_SimpleParted`, `Hair_Buzzed`) stand off the head of the body mesh by up to 4 cm at the crown (at 1.78 m height hair ±9 cm wide, head ±6.5 cm) and form a cap with a ledge above the ears.
Now (`hugHead` in `web/app/lib/scene/avatar.js`, when loading the model): Every hair point that lies further than `HAIR_THICKNESS` (1.2 cm) from the nearest head point of the body mesh is pulled onto this thickness, then new normals. Hairline and sides of the hairstyle remain, the overhang disappears; texture and colour unchanged (from the photo, as before).
Discarded: Compress the hairstyle from above (hairline moves up, but the cap stays wide); 2.5 cm thickness (beehive remains visible).
Open: The hairstyle shape is still that of the model (two styles), not the player's; curls or long hair only come as colour.

## Experiment 25: Lay the photo's eyes and ears onto those of the mesh, slimmer neck

Feedback on experiment 24: The head had four ears, four eyebrows and a bull neck. The cause was the mapping (`photo_mapping.fit`), not the hair: The top level of the head mapping was the crown of the person mask, i.e. the hair tip of the photo, and this was laid onto the crown of the skull mesh. The photo shows the hair with volume (here about 4 to 5 cm above the skull); everything below, eyes, brows and ears, thereby slipped downwards on the avatar. The mesh has its eye sockets and ears at the right place (1.70 m at head joint 1.60 m) and showed forehead and hair there: a second pair of eyes, a second pair of brows and an ear from the photo next to the mesh's ear.
Now: The eye points of the pose detection (`eye_line`) are a further mapping level at the eye height of the mesh (`EYE_ABOVE_HEAD`). From the front only with confident eyes (both ≥ 0.5), from the side one confident eye is enough (≥ 0.3); from behind it stays with the crown (the eye points would be guessed). Face, brows and ears thus sit on those of the mesh.
Bull neck: `NECK_T` from 1.15 to 1.22. The shoulder edge of the mesh (±19 cm width at 1.52 m, neck ±6 cm) was read as skin and looked like a wide neck; now the shirt covers it. With 1.3 a red stripe appears at the side of the neck.
Remains: small dark spots at the ear (side photo), hairline at the nape as a jagged line, the hairstyle shape is still that of the model.

## Experiment 26: Ears fitting, no black lines at the ear

Feedback on experiment 25: The ears still do not fit quite right, black jaggies in front of the ear. Two causes:
1. **Ear height**: The ear sits in the photo about 2.4 cm below the eye line, on the mesh only 1.3 cm; with eye height alone, the photo ear lay a good 1 cm below the mesh ear. In the side photo the ear now counts as the mapping level (`ear_point`, ear points of the pose detection ≥ 0.4, ear centre of the mesh `EAR_Y`/`EAR_Z`); without a confident ear the eye height remains.
2. **Black lines** (hair strands, ear rim, earring of the side photo, stretched onto the cheek in front of the ear): `remove_ear_specks` fills small dark spots (under 150 texels connected, brightness under 60) in the ear region from the surroundings; the ear region is defined via the mesh points of the head (`EAR_ZONE`), eyes and brows lie outside. Large dark areas (hair) remain.
Result in the close scene: one ear each from the photo on the mesh ear, clean cheek; both sides and eight further players looked at.
Addendum (second ear): Even afterwards an ear-shaped structure remained next to the ear, seen obliquely from behind. Two causes: (1) The hairstyle (`Hair_SimpleParted`) reaches at the sides at |x| 0.07 to 0.078 m and height 1.69 to 1.75 m over the upper part of the ear (strand edge at the ear); `clearEars` in `web/app/lib/scene/avatar.js` omits hair triangles whose centre lies in the ear area. (2) The mesh ear got dark hair ridges from front and back photo stretched over its back; texels of the mesh ear (`EAR_MESH_X`, `EAR_MESH_Y`) now read only the side photos.
Addendum (ears in hair colour): The mesh ear continued to show a dark, ribbed-striped structure. The texels of the mesh ear saw no photo cleanly (front/back photo excluded, in the side photo hair covers the ear) and were filled by the gap filling with the hair colour of the neighbours. Now `paint_ear` paints them last in the skin colour of the cheek (median of the texels at the front of the head next to the ear, `CHEEK_*`), then `remove_ear_specks` removes single dark points at the edge. The ear shape comes from the mesh. The hairstyle omits triangles with a point in the ear area (`EAR_CLEAR`). Discarded: Wider ear mask (colours hair above the ear as a skin block).
`remove_ear_specks` additionally removes thin dark lines (under about 5 texels wide) that hang on the hair and therefore belong to a large dark connected region (for own-15 black lines in front of the ear).

## Experiment 27: The face comes from the model

Feedback: Better all faces the same, but complete and not creepy, than four eyes and six ears. Later, when a good image of the face is available, the face will be modelled and coloured accordingly.
The avatar mesh already is this figure (two ears, two eyes, nose, mouth); doubles arose only because the photo brought eyes, brows, mouth and ears along as colour and laid them next to those of the mesh. Now (`model_face` in `tools/tile_repair.py`):
- The face area (front of the head from the forehead to the chin, `FACE_*`) gets the player's skin colour (median of the cheek in the photo), with a soft transition to hair and ears.
- The lips (`LIPS_*`) get a tone on top (`LIP_TINT`).
- The viewer shows the model's eyes and brows again: The scene carries `looks.faceFromModel`, `web/app/lib/scene/looks.js` then does not set `photo` (the viewer only hides the model eyes if the face comes from the photo, so older scenes remain unchanged).
The photo thus supplies skin tone, hair colour and the texture outside the face. Later expansion: shape the face to landmarks of the photo (eye distance, nose width, chin) and colour it.
Addendum (neck): The neck looked stuck on and the nape disproportionate: The photo gave neck and shoulder edge in a different, blotchy (pink) skin tone than the face. Now the whole neck carries the same skin colour as the face, the `skin_reference` from nose and cheek of the front photo (`skin_bgr`): at the torso from `MODEL_NECK_T` (1.53 m, base of the neck, `model_neck`), at the head all around under the hairline (`NECK_LOW`, in `model_face`). The shape of the neck (steep shoulder edge at 1.52 m) is that of the model.

## Experiment 28: Neck as a soft transition from shoulder to head

Feedback: Neck and nape looked creepy, without a flowing transition. Three causes and measures:
1. **Shape** (`web/app/lib/scene/avatar-body.js`, `NECK_TAPER`): The torso did not taper from the base of the shoulders (1.47 m) to the chin (1.62 m), the neck stood as a cylinder on a flat shoulder edge. Now the torso tapers softly there to 82 % of its width and depth.
2. **Colour** (`tile_repair.model_neck`): Only the tube of the neck (ellipse around the neck axis, from 1.505 m) has the player's skin colour; the shoulder edge all around remains shirt, the collar runs as a ring around the neck (before: skin over the whole shoulder edge, like a funnel). The photo-read pink at nape and shoulder also drops out.
3. **Jagged line at the nape** (seam between head and torso tile): At the edge of the mesh surface, the viewer reads texels next to it (filter, triangle seams); there the colour of the fill stood as a dark stripe. `spread_into_gaps` pulls the skin colour 17 texels beyond the edge of the mesh surface (head and neck).
In addition: The hairstyle is cut off straight at the nape at 1.675 m (`HAIR_BOTTOM`; before jaggies of the hair strands).
Important: The shape of the mesh has changed; the mesh for the transfer must be re-baked (`tools/avatar_bake.py SCENE OUTPUT.pkl --from 0 --to 1`), otherwise photos and mesh lie slightly off at the neck.
Addendum (step at the neckline): A V-shaped ridge (jump) ran across the neck. The cause was not the neck, but the shirt: In the mesh it adds 1.6 cm (`dress`, `PAD.shirt`), and abruptly from the neckline on (V-shaped, `fields` in `web/app/lib/scene/avatar.js`); the skin in front stayed flat, the shirt points stood 1.6 cm higher. Now the padding tapers off via `PAD_RAMP` (3 cm) towards the edge, at the neckline, at the sleeves and at the hem. The skin at the neck (`model_neck`) ends at exactly the same neckline as the shirt in the viewer (`NECKLINE`), instead of at a height of its own: The collar ring lies where the geometry ends. Mesh re-baked (shape changed).

## Experiment 29: Back area with a sharp number as a separate image

Feedback: The shirt texture is spongy, the number blurry. Cause: The torso tile has 256 texels around the whole body; the back number (about 20 cm wide) gets about 40 texels from it, but the photo offers about 150 pixels. At the same time the viewer filters the tile bilinearly.
Now (`back_patch` in `tools/photo_mapping.py`, layer in the body shader in `web/app/lib/scene/avatar.js`): From the back photo, the back area (30 × 30 cm around the height between shoulder and hip, `BACK_*`) is stored with the same mapping as the tile in 256 × 256 pixels as an image of its own (`backs.png`, one field per player, `looks.backPatch` in the meta with height, field size and scale). The viewer lays it on the back of the shirt (same planar mapping as the generated number, soft edge of 3 cm, only on the back and only on the shirt); the tile underneath remains. Scenes without `backPatch` remain as before.
Result: The number has sharp edges (own-15). Open for the shirt: jaggies and dark spots at the shoulder, holes at hem and hip, soft shirt area outside the back area.

## Experiment 30: Holes, jaggies and spots in shirt and shorts

Feedback: Shirt and shorts still have holes. Jaggies at the hem, a skin stripe at the hip, tears at the knee. With coloured tiles: They do not arise in one tile, but everywhere the photo does not hit hem, hip and knee exactly or the arm covers something, and then skin or black stands in the fabric.
Now (`garment_cleanup` in `tools/tile_repair.py`, `GARMENT_*`): The mesh knows per texel what is worn there (`wear` of the viewer, now included in the baked mesh: `avatar_bake.py` reads the attribute, `AvatarMesh.texel_wear` exists per texel). For torso, thighs and calves:
1. Texels of shirt, shorts and socks that are skin-coloured or much darker than the fabric (under 70 % of its brightness, only for light fabric) get the fabric colour (median of the other texels of the piece). Patterns (stripes, number, collar) are neither skin-coloured nor dark and remain; neckline and collar (from 1.49 m) remain entirely.
2. At the seam of shirt and shorts (±12 cm around the hip, 0.954 m), texels whose colour is closer to that of the other piece get the colour of their piece: the hem becomes a straight line.
3. Texels without clothing (legs between shorts and socks, knee) altogether get the player's skin colour (flat: The photo gives only shadow, dirt, remains of shorts and socks there).
With the results from experiment 29 (sharp back number), shirt and shorts are clean, but flatter. Open: The hem hangs a bit frayed on the photo (mixed colours in the seam), thin lines in the shorts, boots.

## Experiment 31: Clothing as separate shells, one kit sheet per team

Feedback: The shirt does not look good, spongy, shirt not separated from the shorts, the socks merge into the boots. Wish: The image AI first draws a proper image of the clothing, and the figure wears it in the T-pose as a part of its own. The kit is the same per team; it differs only by size, shirt number (and back lettering) and what a player additionally wears.
Implementation:
1. `tools/kit_sheet.py TEAM ...` (default model like `photo_ai.py`, about 0.04 to 0.08 USD per team): from the four views of a player of the team, a sheet with six pieces on a light background: shirt front/back (without number), shorts front/back, socks left/right. `--scene web/data/SCENE` stores the sheet (with edges continued outwards, `extend_edges`), the rectangles of the pieces (`boxes_of`: six connected regions against the background, otherwise error) and the shape of the shirt (`shirt_shape`: torso edges, sleeve base and cuff from the silhouette) in the scene (`looks.kit.teams` in `meta.json`).
2. `tools/kit_player.py SCENE_DIR --source SCENEVIDEO`: What a player additionally wears, read from his texture: dark base layer with long sleeves (lower arm not skin-coloured and dark), boot colour; gloves only with an option (in the video tile the hand is a few pixels in size, the detection unreliable). The video tile is read, not that of the AI views (which shows what the model makes of the team information: the same sleeves for everyone, invented boots). The skin colour (`looks.skin`) is written by `looks_from_photo.py`. Result `looks.kit.players.SPIELER` with `baseLayer`, `gloves`, `boots`.
3. `web/app/lib/scene/garments.js`: Each piece is a mesh on the body's skeleton: the body's triangles are cut cleanly (`clip`) at the zero line of the clothing field (shirt, shorts, socks, boot from `fields` in `web/app/lib/scene/avatar.js`), lifted by 0.6 to 1.8 cm along the normal. Shirt, shorts and socks get the texture of the team sheet via the position in the rest pose (front/back by the normal; sleeves along their axis by the measured shirt shape); base layer, gloves and boots are single-coloured.
4. `web/app/lib/scene/looks.js` (`kitFor`): per player a canvas from the team sheet with his shirt number (light on dark, dark on light fabric, measured from the middle of the back). The back lettering is in the sheet if the team has one (`backText`); the video does not provide names per player.
5. Viewer: `/player?...&kit=1` (switch "Kit aus KI-Blatt" (kit from AI sheet)), together with `&tpose=1` and `&layer=skin|cloth`. The body stays unpadded under the shells.
Result: Shirt (number per player), shorts, socks, boots and base layer separate, without jaggies at the hem and without a transition socks/boot; both teams with one sheet each.
Open: Seams at the sides of the body (front/back by the normal), shoulder cap, boots only single-coloured (the video tile mixes grass and sock into the colour), gloves, movement (shells follow the skin weights of the body, no cloth physics).
Addendum (fewer muscles): In kit mode (`&kit=1`) the padding of the body under shirt and shorts is dropped (`dress(..., padded=false)`, the shells add thickness themselves); the muscle relief is smoothed further. The upper body under the shirt thereby looks slimmer and smoother. Arms and legs keep the relief of the model (`SLIM` in `web/app/lib/scene/avatar-body.js`).

## Experiment 32: Kit sharpened (sleeves, hem, boots), slimmer arms

Feedback: Arms still clearly too muscular ("footballers, not bodybuilders"), shirt and shorts blur, the sleeves do not look nice, the boots look like socks. Measures:
1. **Arms and legs** (`web/app/lib/scene/avatar-body.js`): `SLIM` for upper arm 0.66, lower arm 0.76, thigh 0.82, calf 0.86. In addition `FLATTEN`: The cross-section of a limb is pulled by a fraction onto the mean radius of its height (twelve sections from joint to joint); biceps and calf become smooth tubes, lower arm less than upper arm.
2. **Sleeves**: Torso or sleeve mapping applies per triangle (by the centre), not per vertex. Triangles at the sleeve seam with both mappings spanned parts of the sheet and pulled light slivers over the shoulder. The base of the sleeve in the sheet was wrong according to the mean of the edge rows (outliers at the hem pulled it downwards, `shirt_shape`); now the middle of the connected region (`_run_around`), plus `sleeveW` (sleeve height at the base and at the cuff): The viewer keeps the mapping within the sleeve area.
3. **Front/back per triangle**: The choice of front or back of the sheet also applies per triangle (side seam was a stripe). The torso samples 4 % inside the edge of the sheet (the edge is a light hem).
4. **Shorts**: The outline of the shorts is measured per height from the sheet (`shorts_shape`, `shape.shortsFront/shortsBack`); the shell samples inside this outline and neither the gap between the legs nor the background (light spot at the waistband). `remove_specks` takes small compact light or dark spots (label on the shorts) out of the sheet; stripes and cuffs remain (fill ratio, aspect ratio).
5. **Hem**: The shirt stands off 1.2 cm at the bottom (`HEM_FLARE`) and has a darker hem edge; the shorts underneath are darker (`shade`, vertex colour, shadow of the overhang). Shirt and shorts in the same colour thereby separate.
6. **Boots**: The boot ends 2.5 cm lower than the boot field (`BOOT_DROP`; the sock runs correspondingly lower), has a protruding sole (`SOLE`), a dark studded plate and slightly lighter lacing. The zones arise in the fragment shader from height and normal of the rest pose (colour change per vertex jagged, because the mesh of the foot is coarse). Sole light for a dark boot, dark for a light one.
7. **Checking**: `/player?...&cam=height,distance,direction` points the camera at a section of the body (for checking hem, sleeves, boots).
Open: Between sleeve and torso a step in tone remains (sleeve slightly darker than the torso in the sheet), boots only single-coloured with zones, no boot per player from a sheet; the arms change the mesh: The mesh for the transfer was not re-baked (skin colour at arms and hands is therefore up to about 1 cm off).

## Experiment 33: Every figure wears the team kit

Feedback: The kit exists once per team, so a player without a video texture does not have to look blurry. Before, the kit was only on with `&kit=1`, the sheet was in the scene for which it was generated, and figures without a video texture only got single-coloured areas.
Now:
- **Default** (`web/app/lib/scene/avatar.js`): Clothing as shells is always on, `?kit=0` shows the old body texture.
- **Every figure** (`outfitOf` in `web/app/lib/scene/looks.js`): Kit sheet of the team, with shirt number only if it has been read from the video (never invented). Goalkeeper, referee and teams without a sheet wear single-coloured shells (team colour, same shape and hem shadow, `kit.flat` in `web/app/lib/scene/garments.js`). Video textures now only supply face and skin.
- **One sheet per team for all scenes of a match**: `tools/kit_sheet.py TEAM ... --scene web/data/SCENE` copies the sheet including measurements into every scene (without new image generation); scenes without `looks` (4928) get the entry newly created.
Open: The goalkeeper wears a different colour than his team; without a sheet per goalkeeper he stays in the team colour. Default skin and hair for figures without a photo are those of the model.

## Experiment 34: Smooth edges at hem, socks and boot, skin stripes under the hem

The edges of shorts, socks and boot ran as a zigzag: The body's mesh is coarse, and the zero line of the clothing field followed the triangle edges. `smoothField` (`web/app/lib/scene/garments.js`) smooths the four clothing fields (`wear`) over the neighbours in the mesh (points at the same place count as one, `EDGE_SMOOTHING` passes); `web/app/lib/scene/avatar.js` does this once on the body before texture and shells read the fields. Thus shells and body colour have the same smooth edge, and socks and boot stay congruent (the boot's field is the negated one of the sock, the smoothing is linear).
In addition:
- **Skin stripes** (shader in `web/app/lib/scene/avatar.js`, `looks.skin` from `web/app/lib/scene/looks.js`): Under shorts hem and sleeve edge lay a pink stripe on the skin, because the video mixes clothing colour into the skin there (and the shells end a little higher than the video area). Between 7 and 1.5 cm below the clothing edge the body gets the player's skin colour (only in kit mode and with a known skin colour).
- A thin light label on the shorts remained in the sheet because its bounding rectangle was filled too loosely (`SPECK_FILL` 0.6 → 0.4); the principal-axis check keeps diagonal stripes out of the speck removal.
- `tools/avatar_bake.py` skips the kit shells (`Kit_*`) that are not indexed and have over 4000 points: Otherwise it read a shell as the body. Mesh re-baked (thinner arms, smoothed fields) and the transfer for the close scene repeated.
The difference in tone between sleeve and torso on our own shirt is not a sheet error: The colours in the sheet are the same (229/15/31 against 230/14/30), it was shadow under the arm. On the opponents' shirt the sleeve in the sheet is darker green, that is the design of the shirt.
In `remove_specks` the loop over the specks overwrote the corner of the shorts field (`x`, `y`); filling then hit the wrong place in the sheet and the tests on the labels failed. Fixed.
Open: isolated small light points at the shorts hem.

## Experiment 35: Sleeve axis in the kit sheet perpendicular to the cuff

The sleeve hem was blurred, the cuff only a sliver. Cause: `shirt_shape` took the outermost 6 % of the sheet width as the cuff centre. But the sleeve lies at a slant in the sheet (30 to 40° below the horizontal), the outermost columns only hit the corner of the cuff, and the axis from the sleeve root to the cuff was far too flat (about 8°). The mapping of the shell therefore ran at a slant across the cuff and partly sampled the ground outside the sleeve.
Now: sleeve area = connected part left of the torso edge; cuff edge = the shorter of the two edges at the outermost corner of the simplified outline; axis = perpendicular from the sleeve root onto this edge (cuff centre = foot of the perpendicular); `sleeveW` = width perpendicular to the axis. The shell (web/app/lib/scene/garments.js) stayed unchanged. Checked in T-pose on the opponent (green, white cuff): a closed white band all round instead of a sliver. When recomputing the scenes: `kit_sheet.py TEAM x x --reference x --output data/work/kit --scene web/data/SCENE` (without an AI call).
Open: At the sleeve root (armpit) a sawtooth edge remains between the light torso and the dark raglan sleeve, because the mapping switches per triangle between torso and sleeve (idea: compute both mappings per corner and blend them in the fragment shader).

## Experiment 36: Nothing may vanish (`tools/scene_fill.py`)

Reason: In `veo-scene-close2-photo` the ball vanished at times (detected in only 49 % of the frames; gaps 0 to 2.3 s and 7.7 to 9.9 s) and single players appeared and vanished (`own-1001`, `opponent-1001`). That is an exclusion criterion: figures and ball must never suddenly vanish and reappear; where a track is missing, it is interpolated and marked as an assumption.
`scene_fill.py` closes a finished scene (it also runs at the end of `veo_scene.py`): join fragments of the same person (e.g. `own-1011` filled exactly the gap of `own-1001`; `own-1012` started where `own-1002` ended, with a hand-over in the overlap), remove noise tracks (under 20 % of the scene), close gaps inside a track with a Hermite curve, let the start and the end run out with a decaying speed, create poses for filled frames from the path and blend them to the real poses in bone directions (blending the joint positions shortened foot bones by up to 76 %). `meta.json` gets `filled` (figure -> frame ranges).
Result (`close2-photo`): before 8 figures with gaps, afterwards no figure with a gap and the ball in every frame; motion check 0.97 % of the player frames conspicuous (before 0.77 %). The data was overwritten in place, the old files are kept as `tracks.bin.pre-fill` and `poses.pre-fill/`.
Open: The ball in filled stretches is only a smooth assumption (Hermite or rolling out), no physics; players who were not seen for a very long time (`opponent-1013` in `wurf`, 5.6 s) stand at their first detected position meanwhile.
