# Research: Photorealistic, measurable reconstruction of the videos

Findings were read from the code and the local data of the demo scene on 2026-12-01 (main at `a720fb7`). Scene data, footage and
derived images show minors and stay local; this file holds paths, numbers and decisions only.

## R0: What exists today (inventory)

- **Camera**: one static calibration per match (`data/work/veo-2026-11-01/camera.json`, `tools/veo_camera.py`): world → camera rotation
  and position, per lens a pinhole `K` with rational distortion (k1..k6) on the sensor image, and a mapping sensor → image half (offset,
  scale, a kink row below which `v` is compressed). Line fit: median 0.30 px, P90 0.97 px. `project`, `rays`, `to_ground` exist. The
  panorama does not pan or zoom, so "the camera of each frame" is the same calibration for every frame of a match.
- **Demo scene** `web/data/veo-szene-nah-ki`: 250 frames at 25 fps (video seconds 1480-1490), 20 figures + ball, built from the run
  `data/work/veo-2026-11-01/nah` (clip `data/raw/veo/2026-11-01/scenes/nah_1466.mp4`, 2048 × 2048 panorama, 29.97 fps, 300 frames;
  detections `nah.det.json` with `players_own.npz` (`<id>.kp` 17 keypoints, `.lens`, `.down`, `.lying`, `.share` per scene frame),
  `ball.npz` (`pos`, `pixel` per video frame), `body.npz`). `original.mp4` (`tools/scene_reference.py`) is a fixed 16:9 crop of one lens,
  resized to 1280 × 720 and re-encoded: good for the eye, not for measuring.
- **Frame correspondence**: scene frame `f` ↔ video frame `round(f · 29.97/25)` (`tools/looks_observe.frames`,
  `tools/scene_reference.render`). One video frame in six is not used by the scene.
- **Comparison tools**: `tools/scene_overlay.py` draws the skeletons and the ball onto the video (visual only). `tools/looks_observe.py`
  places the body surface into the camera image with a depth buffer (for textures). `tools/looks_eval.py` measures texture colour against
  held-out frames (`is_test`: every fifth 25-frame block). `tools/person_masks.py` (YOLO `models/yolo11x-seg.pt`) gives person masks.
  `tools/overlap.py.covered_share` measures box overlap. `tools/ball_eval.py` / `ball_reference.py` measure ball contacts against a
  hand-made reference. Nothing compares a rendered image with the video.
- **Viewer**: `/` (match page, `match-scene.ts`) has orbit, follow and first-person cameras and no camera from the video; `window.__bake`
  (with `bake=1`) exposes `setTime` and the figures for `tools/avatar_bake.py`; `/compare` exposes `window.__compare` for clips.
  `tools/viewer_shot.py` serves the built viewer with `web/data` and `web/models`, drives Chromium via Playwright (Mesa llvmpipe in the
  devShell), waits for `<html data-viewer-state>` and reads `<html data-frame-ms>` (`--frame-time`).
- **Light**: `lighting.ts` uses a fixed sun direction (−0.42, 0.8, 0.43), "overcast" intensities when the scene has a backdrop (hemisphere
  3.6, sun 0.8), and `groundLight` to make unlit photos match. Pitch: the aerial photo `ground.jpg` (median of the panorama over time, so
  the real mowing stripes are in it where the camera sees them) on a Lambert material times a seeded turf-noise detail texture
  (`stadium.js`); backdrop walls from the video (`tools/veo_backdrop.py`), exact from the camera position.
- **Post-processing** (`postfx.ts`, `fx=1`): MSAA 4, GTAO, OutputPass (Neutral tone mapping), SMAA. Frame time on llvmpipe: 2.1 s per frame
  with `fx=0`, 6.4 s with `fx=1` (017 checks); the owner-laptop measurement (017 SC-006 / T043) is still open.
- **Figure** (feature 017, `template.ts`): one preset per team (`teams.<team>.figure`), bone lengths fitted per player to the joints
  (`pose-driver.ts fit`: uniform scale from the leg, hip width from the joints, shoulder half width clamped to ±3 cm of the template,
  spine stretched). Girth (slim/broad) is the preset's and the same for every player. Skin: tint of the template skin to `looks.skin`
  (cheeks of the image-AI views) or to `looks.face.skin`. Hair: `looks.hair` from the image-AI back/side view (`tools/hair_style.py`,
  `source: ai-back|ai-side|default`). Face: `looks.face` warps the image-AI front face into the skin atlas (`tools/face_atlas.py`,
  `source: ai-front`). Kit: team sheet from the image AI (`tools/kit_sheet.py`), mapped at run time (`garments.js garmentUv`); number
  printed by `looks.js kitFor` at a fixed size (0.34 of the back box height) and place (0.46), light or dark by a luminance threshold;
  `looks.kit.players` (base layer, gloves, boots) read from the video texture (`tools/kit_player.py`).
- **Origins recorded today**: `looks.hair.<p>.source`, `looks.face.<p>.source`, `meta.filled`, `poses.estimatedShare`. No origin for skin,
  build, kit colours, number print, boots, light.
- **Work in other worktrees** (read-only): `kit-collar-and-patches` (uncommitted, on `a720fb7`): `kit_sheet.py collar_of` and
  `top_profile` (front and back rib band, the outer edge of the front collar ring, the shoulder line per column), `garments.js`
  (`CUFF_INSET`, top edge interpolated between 5 mm columns instead of a 64-bin staircase, width bands). `penetration-check`
  (`7fa99f5`, not merged): garment penetration check of the template and `viewer_shot.py --penetration` (017 T032).

## R1: Where the comparison render comes from

- **Decision**: the real viewer renders it, headless, on the match page with a new page hook (`fidelity=1`, `window.__fidelity`) that puts
  the stage camera at the video lens and renders a pinhole image covering the scene's comparison region; Python then resamples the
  pinhole image into the lens-image geometry (per pixel of the region: `veo_camera.rays` → render camera → pixel, `cv2.remap`, bilinear).
  The render camera looks along the ray of the region's centre (no roll against the lens' up), its off-axis frustum is fitted to the
  rays of the region's border plus 2 %, and its pixel density is 1.25 × the lens pixels so the resampling does not soften the render.
  The region is the scene's fixed comparison crop (`tools/scene_reference.region`: one lens, all players and the ball, 16:9).
- **Rationale**: the measure must judge what the owner sees: template figures, garments, hair cards, faces, materials, light and
  post-processing exist only in the viewer. The lens model (rational distortion plus the kink row) cannot be done exactly by a projection
  matrix; resampling an undistorted render with the calibrated `rays` is exact up to resampling and needs no shader change.
- **Self-check**: each run renders the pitch markings alone (`pass: background` already contains them) and measures the distance of the
  rendered lines to the video's lines in the region (same tracer as `veo_camera.trace`); above 1.5 px median the run stops with
  "render camera does not match the video" instead of reporting misleading numbers.
- **Alternatives considered**: a Python rasteriser of the figures (`avatar_mesh.py` + `looks_observe`): measures a different figure than
  the viewer (no garments, hair, materials, light); distortion in a vertex shader: wrong along large triangles (the pitch is one quad) and
  across the kink; a free viewer camera placed by eye (`viewer_shot.py --mode`): no pixel correspondence.

## R2: Render passes and silhouettes

- **Decision**: per moment the hook renders (a) `beauty`: the normal picture at the chosen quality level (canvas screenshot, PNG);
  (b) `ids`: every figure and the ball in a flat, unlit colour encoding entity slot and body region (skin, hair, shirt, shorts, socks,
  boots, other) into a non-multisampled RGBA8 target, returned as raw bytes (no antialiasing, tone mapping or colour-space conversion, so
  every pixel decodes exactly); (c) `background`: the beauty pass with all players and the ball hidden (pitch, backdrop, goals, light);
  (d) `solo` for a player whose projected box overlaps another figure's: the `ids` pass with only that player, for its unoccluded outline.
  Regions come from mesh names (`Body` → skin, `Hair_*`/`Eyebrows` → hair, `Garment_shirt*` → shirt, `Garment_shorts`, `Garment_socks`,
  `Garment_boots`, rest → other); the `ids` material is a clone of the figure's material with its colour output replaced, so alpha
  test (hair cards) and the body's `cover` discard stay as drawn.
- **Video side**: person masks from `person_masks.segmenter()` on the region crop (`imgsz` 1280, CPU, for identical numbers on every
  machine). A mask belongs to the player whose confident keypoints (`players_own.npz <id>.kp`, confidence ≥ 0.5) it contains most; ties by
  overlap with the keypoint hull. The render is not used for the assignment (it would pick the best-fitting mask and flatter the score).
- **Rationale**: exact decoding needs an unfiltered target; reading the target avoids device-pixel-ratio and canvas antialiasing effects.

## R3: Measures

- **Outline overlap** (FR-002): intersection over union of the player's rendered silhouette (visible part in `ids`) and his video mask.
- **Position error** (metres): the base point of each silhouette (column mean of the lowest 6 % of its rows, at its lowest row) is put
  on the ground with `veo_camera.to_ground(z = 0)`; error = ground distance, split into the component across the viewing ray (well
  measured) and along it (depth: at 5.5 m camera height and 20-40 m distance one pixel is 0.1-0.3 m). Both components are reported; the
  scene summary uses the distance. The image offset of the silhouette centroids (pixels) is reported for information.
- **Colour difference** (ΔE CIEDE2000 on smoothed images): both images Gaussian-smoothed (σ 1.0 px) before measuring (compression blocks,
  colour noise); per region the rendered region mask, eroded by 1 px and intersected with the video mask, selects pixels in both images;
  the measure is ΔE00 between the median Lab colours of the two pixel sets. A region with fewer than 12 pixels after erosion is not
  measurable. CIEDE2000 is implemented in numpy (about 30 lines; scikit-image is not in `.venv`) and tested against the published
  reference pairs (Sharma, Wu, Dalal 2005).
- **Ball**: the scene's ball position projected into the lens (`veo_camera.project`) against the detected ball pixel of that video frame
  (`ball.npz pixel`); error in pixels and in metres at the ball's distance (`appearance.metres_per_pixel`). Not measurable when the
  detector has no ball in that frame.
- **Pitch and light** (FR-012/013, for US3): over the region's pitch pixels outside every mask and every rendered figure: ΔE00 of the
  median colour, ratio of lightness standard deviations (contrast), and the correlation of the lightness profile along the pitch length
  (mowing stripes). Shadows: the same shadow finder as R11 run on render and video, comparing azimuth (degrees) and length ratio.
- **Circularity, stated in the report**: positions, poses and the ball path were computed from this same video (keypoints, foot points,
  ball detections), and the mask assignment uses the same keypoints. Position and ball errors therefore measure the consistency of the
  chain and the figure with the video, not truth on the pitch; depth along the viewing ray is weakly constrained by one camera. A truth
  reference would need hand-marked samples (as `tools/reference.py`, `ball_reference.py`); out of scope here.
- **Alternatives considered**: pixelwise colour difference over the silhouette (dominated by a few pixels of pose offset; the owner
  already found that pose, not texture, causes forearm patches); ΔE76 (less perceptual, same cost); comparing against detection boxes
  (boxes from the same detector, coarser than masks).

## R4: Moments, not measurable, uncertain identity

- **Moments**: default 10 frames spread evenly over the scene (`f = round((k + 0.5) · frames / 10)`), stored in
  `fidelity/moments.json`; the owner can replace them (SC-005 uses 10 chosen by him) or add every n-th frame (`--every N`).
- **Not measurable** (FR-003), with a reason per player and moment: `cutOff` (the render silhouette touches the region border or leaves
  the lens), `occluded` (visible share of the solo silhouette in the `ids` pass < 0.8, or another person's video mask covers more than
  0.25 of the player's keypoint box, `overlap.covered_share`), `noMask` (no video mask assigned), `noPose` (figure without a pose at that
  frame), `camera` (lens seam, point behind the lens). Per region: `small`. Such entries are listed and do not enter any mean.
- **Uncertain identity**: the scene data has no explicit "identity uncertain" marker today (`{det}.identity.json` holds players,
  events and numbers; entities without a read number carry a `label` such as `S3`). The report copies an entity flag `uncertain: true`
  where a scene has one (none in the demo scene) and lists players without a read number as `numberUnread`; both are measured normally and
  listed separately in the summary.

## R5: Noise floor and tolerances (FR-007)

- **Decision**: the "second independent frame of the same moment" is the twin video frame: of the two raw frames neighbouring
  `f · 29.97/25`, the one not used by the scene (33 ms apart; the scene uses five of six frames, so a twin always exists). Every
  video-side measure is also computed between the video frame and its twin (masks, base points, region colours with the twin's own mask,
  pitch statistics; twin silhouettes are aligned by their centroid first so that 33 ms of motion is not counted). Per measure:
  - noise floor = median of the twin values over all measured (moment, player) pairs (what a perfect render could score);
  - per-item tolerance = P90 of the twin values;
  - tolerance of a scene mean = 2 · (standard deviation of the twin values) / √n.
  All three are written into the report. A change of a mean is "worse" when it exceeds the mean's tolerance in the bad direction.
- **Rationale**: compression noise, segmentation jitter and sub-frame motion are exactly the noise the measures see; a render that
  differs from the video by less than that is as good as the video can show.
- **Alternatives**: the two lenses' overlap (a truly simultaneous second view, but only a thin strip at the edge); a fixed tolerance per
  measure (not derived from the material, rejected by FR-007).

## R6: Scores

- Per measure the scene summary is the mean (and median, n) over measurable items; colour per region and over all regions.
- One scene score 0-100 for the owner: mean of per-measure scores, each `100 · floor / max(floor, value)` for errors (position, ΔE, ball)
  and `100 · min(1, value / floor)` for overlap; 100 means "as close as the video itself". The per-measure numbers stay the reference
  for SC-003; the score is a summary, never a gate (spec edge case: the owner decides).

## R7: Repeatability (FR-004, SC-001)

- The report renders with Mesa llvmpipe in the devShell (deterministic software rasteriser); YOLO runs on the CPU; the video-side results
  (masks, twin values, region pixels) are cached in `fidelity/video.npz` keyed by a fingerprint of clip, detections, model file and
  moments, so a second run reuses identical inputs; numbers are rounded to 4 decimals; timings and the renderer string go to a `run`
  block that the comparison ignores.
- The fidelity mode makes every rendered frame a pure function of (frame, camera, pass): playback paused, controls off, ball spin reset
  (`createBallRoller` accumulates rotation over the frames drawn), follow-camera blending and the ball trail off, shadow camera fitted to
  the region's ground centre, all face textures loaded before `setFrame` resolves.
- Budget: ~10 moments × (beauty 6.4 s + ids/background/solo ≈ 6 s) on llvmpipe plus YOLO ≈ 3-5 min; under SC-001's 10 minutes. `--every`
  can exceed it and says so.
- Limit: llvmpipe is what is measured; a GPU picture can differ slightly (precision, MSAA). Accepted; the owner judges on his GPU.

## R8: Storage, history and diff (FR-005, FR-006)

- **Decision**: everything under `web/data/<scene>/fidelity/` (git-ignored, served by the viewer like the other scene files): `report.json`
  (latest), `history/<stamp>.json` (every run), `baseline.json` (copy made with `--set-baseline` at the start of the feature, SC-003),
  `moments.json`, `inputs.json` (repository-relative paths of camera, clip and detections, so later runs need only the scene),
  `video.npz` (cache), `crops/<frame>/<player>.png` (video | render | difference, one strip per measured player) and
  `crops/<frame>/region.jpg` (video and render side by side). A run compares with the previous history entry by default
  (`--against baseline` for SC-003): change per measure, the worse list with tolerance, and the moment, player and measure of the
  largest drop.
- **Owner view**: a new page `/fidelity?match=<scene>` reads the report: summary with changes, the moments with their side-by-side,
  per moment the players sorted worst first, each with its strip (video crop, render, difference as ΔE heat map with the two outlines).
- **Alternatives**: a contact sheet image only (no sorting, no diff); writing into `meta.json` (would rewrite the scene on every run).

## R9: Body build per player (US2, FR-008)

- **Height and limb lengths**: already measured (joints from the video; `pose-driver.ts fit`); origin measured. The shoulder clamp of
  ±3 cm stays (it protects the garments); the report lists players whose measured shoulder width hits the clamp.
- **Girth (slimness)**: measured from the video masks: in frames where the torso faces the camera (|cos yaw| > 0.8, yaw from the scene's
  shoulder line against the viewing ray) the mask width at chest, waist and mid-thigh along the body axis; in side frames (|sin yaw| >
  0.8) the depth at the chest; each in metres (metres per pixel at the player) divided by the player's shoulder-to-hip length from the
  joints; median per player, relative to the median of all players (as `tools/body_build.py` does for proportions). Split-half check
  (even and odd frames): when the two halves give different classes, the player keeps the default (average) and is marked default.
  Image-AI views (front/side) are used only when the video has too few frames (< 15), and then marked image-AI.
- **Applying girth**: three build classes of the existing template build (`slim`, `average`, `broad` = MakeHuman `weight`/`muscle` macros
  in `tools/template_presets.json`, e.g. `youth-14-male-slim`), chosen per player (`entities[].figure`, read by `presets.ts presetFor`
  before the team's preset). The viewer loads only the presets a scene uses (each ≈ 7 MB local).
- **Rationale**: the garments of feature 017 are generated per preset in Blender and fit only the body they were made from; a preset per
  class reuses that pipeline unchanged. One camera at ~100-140 px player height does not support finer steps than three classes.
- **Alternatives considered**: shape keys on body and garments (the garment build applies subdivision, solidify and data-transfer
  modifiers, which Blender cannot apply to meshes with shape keys; a slim and a broad garment build can differ in topology at the bisected
  hems); inflating vertices along their normals in the vertex shader (cheap, but garments and body drift apart and folds scale wrongly).

## R10: Skin, hair, boots, number print and kit sheet (US2, FR-009, FR-010)

- **Owner rule**: image-AI pictures are used unchanged (no averaging, colour matching or blending with the video). Everything below keeps
  that: kit sheets, AI views and AI faces are never recoloured. Tints of template materials (skin, hair, eyebrows, boots, base layer) are
  not AI images and may be measured from the video.
- **Skin and hair colour from the video**: calibration loop on frames other than the report moments (±2 frames around a moment are left
  out, so the report stays a held-out measurement): render with the current tint, measure the region colour (R3) in render and video for
  each visible frame, multiply the tint by the median ratio of video to render (linear RGB), repeat twice. Origin measured where at least
  8 frames have the region measurable; otherwise the current value stays with its old origin (image-AI or default).
- **Number print**: `tools/team_text.py` already rectifies and aligns the backs of a team from many frames; it is extended to measure the
  print: the number area appears in the team mean (every player has a number at the same place) as a blob of print colour; its vertical
  centre and height relative to shoulder line and hip, and its colour (median of the pixels far from the fabric colour). Written per team
  (`looks.kit.teams.<team>.number`); `looks.js kitFor` places and colours the printed number from it instead of 0.46/0.34 and the
  luminance rule. Lettering stays as the owner decided: read from the video or left out, never invented.
- **Boots, base layer, gloves**: already from the video texture (`tools/kit_player.py`); origin measured, null → default.
- **Kit sheet (FR-010)**: the collar rib, the front ring, the shoulder line and the staircase along the collar are being fixed in the
  `kit-collar-and-patches` worktree (prerequisite, not duplicated here). This feature adds: (1) `kit_sheet.py --check`: flatness of each
  garment area of a sheet (local lightness spread inside the dominant colour, specks as small connected outliers) so blotches baked into
  the AI picture are found before mapping; (2) a prompt line asking for a flat, evenly lit garment without folds, shading or labels, and a
  new paid sheet only where the check fails (plan shown first with `--dry-run`); (3) a long-sleeved sheet where a team wears long
  sleeves; (4) close-ups at device scale 3 of all 20 figures (SC-004) after the prerequisite is merged, with the penetration check of the
  `penetration-check` branch (FR-011).

## R11: Light from the video (US3, FR-012)

- **Shadows of the players**: per frame, around each player's foot point, the ground pixels darker than the median background
  (`background.png` of the run) at the same chromaticity (ratio 0.45-0.9, chroma difference < 0.03) form the shadow; its pixels are put on
  the ground (`to_ground`), the principal axis away from the foot point gives the azimuth, its length L against the player's height h the
  elevation (tan e = h / L). Median over players and frames, with the spread. Softness: the width of the penumbra (10-90 % of the darkening
  across the shadow edge, in metres) and the shadow contrast c = shadow / lit brightness, which gives the share of sky light
  (A / (A + S · sin e) = c).
- **Static shadows**: the goals are at known places (calibration); where a goal is in the image, its shadow on the background median is a
  second estimate of azimuth and elevation (cross-check only).
- **Overcast**: when fewer than 20 player frames show a shadow, the light is diffuse: sun intensity → near 0, direction default and
  marked; no direction is invented. Sun position from date, time and place is not used (no match metadata; the video has no readable clock).
- **Probe of the demo clip (2026-12-01, frames 40, 120, 200, all players)**: the ground around the feet is at most about 17 % darker than
  the background median (median ratio 0.81-0.85), and the darker pixels lie mostly just below the feet in the image with no direction shared
  by the players. That is a soft contact shadow under diffuse light, not a sun shadow: the demo scene is most likely overcast. The
  estimator is still built as above (other scenes and own cameras may have sun), but for the demo scene the expected outcome is "diffuse,
  direction default", and US3's shadow-direction scenario is then checked as "no hard shadow, soft contact shadow of matching darkness"
  (shadow contrast and penumbra measured, azimuth not).
- **Brightness and grading**: the pitch and the backdrop are photos from this video. First the lights are normalised so that a horizontal
  surface of albedo a renders as a (sky + sun irradiance on the ground = π, colours from the estimate), so the pitch photo shows its video
  colours; then a 3 × 3 colour matrix with offset is fitted (least squares, robust) between render and video over the pitch and backdrop
  pixels of the calibration frames; it is applied only if the pitch ΔE after normalisation is above its tolerance. Stored in
  `meta.light` with `source: measured|default`.
- **Viewer**: `createLighting` reads `meta.light` (sun direction in Three coordinates, intensities, colours, `shadow.intensity`, a PCF
  shadow radius from the penumbra); `postfx.ts` gets an optional colour-grade pass after the OutputPass. Without `meta.light` everything
  stays as today (default, marked).
- **Alternatives considered**: sun from the match date and the club's location (metadata, forbidden by the owner); shading on the players
  (12-15 px faces, 100 px bodies: too few pixels); learned inverse rendering (no data, opaque).

## R12: Materials (US3, FR-013)

- **Skin**: the generated normal and roughness maps that 017 deferred (T020) are added to the template build (`tools/template_blender.py`):
  normal from the high-pass of the diffuse plus a tiled pore pattern, roughness by UV region.
- **Fabric folds and creases**: `fabric.ts` keeps the knit; a new module `creases.ts` adds bend-driven crease normals: per figure the
  bend of elbows, shoulders, hips and trunk (from the pose driver) as uniforms; per vertex a weight near those joints (rest pose, computed
  once per preset); crease bands perpendicular to the limb. Synthetic fabric sheen stays (`sheen`); boots get a low-roughness upper.
- **Pitch**: the aerial photo stays the colour source (it holds the mowing stripes); the turf-noise detail is checked against the pitch
  measures (its contrast must not exceed the video's).
- Judged by the owner on close-ups and by the colour and pitch measures; no extra measure for "plastic".

## R13: Frame rate and quality levels (FR-014, SC-008)

- **Decision**: a `quality` query parameter (`high`, `standard` default, `low`) on all 3D pages: `high` = today's `fx=1` (GTAO full
  resolution, MSAA 4, SMAA, shadow map 4096, physical materials, creases); `standard` = GTAO at half resolution, MSAA 2, SMAA, shadow
  2048, physical materials, creases; `low` = `fx=0` (no post-processing, plain materials, shadow 1024). `fx=0` stays as an alias of `low`.
  The page shows the frame time it already measures (`data-frame-ms`) and, after two 5 s windows above 33 ms, a standing hint naming the
  lower level.
- **Measurement**: llvmpipe says nothing about the laptop; SC-008 is measured by the owner on his laptop (`/?match=veo-szene-nah-ki`,
  reading the frame time), the open 017 T043 included.

## R14: Faces (US4, FR-015, FR-016)

- **From the video** (`tools/face_video.py`): frames where the head faces the camera (nose direction against the viewing ray < 45°) and
  the head is at least 12 px wide; head crop from the projected head joint and the person mask; skin = median Lab of the face pixels
  (lower two thirds of the head, hair excluded by distance to the player's hair colour); face shape = width/height of the head mask
  (front frames); hairline = share of the head height from the crown where hair ends at the front. Per value a split-half check; a value
  whose halves disagree beyond its noise stays default.
- **Layers**: `face=video` shows the template's own face tinted with the video skin, the head bone scaled across by the measured shape
  (±6 % at most) and the hair moved by the measured hairline (±1 cm); `face=ai` (default) adds the image-AI face of `tools/face_atlas.py`
  as today. The squad page lists face parts with their origin; with `face=video` no image-AI face texture is loaded.
- **Neutral face** (FR-016): an unreadable face shows the template face in the measured skin tone (or the team's median skin when even
  that is missing), marked default. The template face is MakeHuman's generic face: its eyes, brows and lips are default, not invented
  individual features (owner decision listed in plan.md).

## R14a: Standard faces (owner decision 3, FR-016, FR-016a)

- **Decision (owner, 2026-12-01)**: a player whose face the video does not show well enough gets one of a few standard faces
  (default); an individual face only with enough image information (FR-016a: at least six frontal frames, head at least 12 px wide);
  storing individual faces for other matches is feature 020 (proposed from team and read shirt number, confirmed by the owner).
- **Material (CC0, already pinned for the template build)**: the MakeHuman source holds face shape targets (nose 43, mouth 45, eyes 69,
  chin 16, cheek 17, head 28, ears 45, eyebrows 7, forehead); the MakeHuman asset pack holds 12 eyebrow meshes, 4 eyelash sets, about
  10 eye colours and young skin textures in three base tones. Nothing purchased, no scan of a real person.
- **Plan**: at least six standard faces as fixed, moderate combinations of those targets (no extreme values, none tuned to look like
  anyone); eyebrow variants per face later (invisible at 12-15 px); baked as morph targets of the template head (one GLB, the viewer switches the weights)
  rather than one GLB per face (7 MB each). `tools/face_standard.py` picks per player the face nearest in head shape
  (`looks.faceVideo`, else the team's median), spreading equally near faces over the team so team-mates differ; the viewer tints it
  with the measured skin; origin `faceDetail: default, standard-face`. Skin tone only tints: features are never chosen by it, and the
  targets tied to origin (race macros, epicanthus, nubian forehead) are not used. Eye colour stays the template's default (12-15 px
  faces show none).
- **Built (2026-12-01, youth-14-male, test build under data/work)**: six faces `oval, round, square, long, heart, broad`; head shapes
  0.749-0.857 (base 0.791), the video measured 0.67-0.86; 4202 body vertices carry the morphs; the figure grows from 7.1 to 7.8 MB.

## R15: Provenance (US5, FR-017)

- **Decision**: one block `looks.origin` in `meta.json` holds, per player and attribute, `{ origin: measured | image-ai | default,
  source }`, plus scene-level attributes (light, pitch). The attribute list is fixed in `tools/provenance.py` (`ATTRIBUTES`) and mirrored
  in `web/app/lib/scene/provenance.ts` (a Python test reads the TS list so the two cannot drift). Every tool that writes an attribute
  records its origin through `provenance.record`; `tools/provenance.py SCENE --derive` fills the block for scenes built before (rules from
  the existing fields: hair `source`, face `source`, `looks.fromPhoto`, `kit.players` null, entity `label`, build).
- The scene summary (shares of measured, image-AI and default) is computed in the viewer from the per-figure entries (pure function,
  tested), so it always adds up to the figures (SC-006); the fidelity report copies the same shares.

## R16: Order of work

- Measurement first and its baseline (`--set-baseline`), owner confirms the SC-003 targets, then appearance, light and material, faces,
  provenance UI (spec clarification). The provenance data model comes right after the measurement so that every later tool tags what it
  writes. Each step is measured against the baseline with `--against baseline` and recorded in `checks.md` (numbers only).
