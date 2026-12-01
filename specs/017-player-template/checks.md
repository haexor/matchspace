# Checks: feature 017

Results of the image and measurement checks of the tasks, newest last. Screenshots show minors and stay local.

## T014 – squad page with the previous figure (2026-11-29)

- `tools/viewer_shot.py veo-szene-nah-ki … --page squad --query "turn=0&figure=legacy"` (front) and `side=back` (back),
  1600×900, scene data from the main checkout (`--web`).
- 20 of 20 figures of `veo-szene-nah-ki` shown (`meta.json`: 8 own, 11 opponent, 1 referee): rows own 6 + 2,
  opponent 6 + 5, referee 1; number tags in team colours, `?` for unknown numbers; back view shows the printed back
  numbers 5, 6, 15 (own) and 7, 15 (opponent).
- Time to the ready signal (SC-001, software WebGL in the headless browser): 5.7 s cold, 2.4 s warm (target ≤ 10 s).
- Click on a figure opens `/player?match=…&player=<id>&tpose=1` (picking against invisible cylinders; a drag of more
  than 5 px counts as orbiting, not as a click).

## T055 / T056 – owner findings (2026-11-29)

- Sleeves: close-ups (`/player?…&tpose=1&turn=0&figure=legacy&cam=1.25,2.4,0|180`, scale 2) of referee-1001 (plain shirt)
  and own-6 (kit sheet) show straight sleeve ends front and back after the fix; before, both zigzagged along the
  triangles.
- Head: forearm or hand inside the head (sphere 0.095 m + 0.04 m arm radius around the middle of the ears), frames
  with more than 1 cm: referee-1001 6 → 0 (max 4.7 cm at frame 248). `pose_selfcontact.py` on the scene: frames with
  an arm more than 3 cm in trunk or head 7 → 0. Frames 240 and 248: the hand rests on the back of the head.
- Owner: the arm still passed through the drawn head (the pose fix works on the middle of the ears; the figure's skull and
  hair are larger and the head is scaled for small players). After the viewer-side clearance, referee-1001 frame 248 from
  four sides: arm and hand outside the head; the hand hovers a few cm above the hair (ellipsoid from the bounding box of
  head and hair is generous) – to be tuned on the template figure.

## T019–T024 – first template figure (2026-11-29)

- `python3 tools/template_build.py youth-14-male`: 6.3 MB (budget 15 MB), meshes Body, Eyes, Eyebrows, Eyelashes,
  Hair_short/medium/long, Garment_shirt/baseLayer/shorts/socks/boots/gloves, 53 bones including `Head`; 1.44 m in the
  rest pose (the viewer scales to each player's leg length).
- Blender renders (Cycles, soft light): smooth sleeve hem with rim, eyes with iris, no spikes at the boots (after
  turning off "even thickness"); the light patch on the forehead in the first render was a hard sun shadow, the skin
  textures are clean.
- Viewer (`/squad`, `/player`, `/`): all 20 figures as template, base layer and boot colour per player, poses play.
  Fixed: shadow acne (figures no longer receive shadows, as the previous figure), eyebrow colour.
- Open: kit sheet on the garments (needs texture coordinates, US3), eyebrows still too dark, hairline of the short hair
  cut hard by the alpha test, generated normal and roughness maps (T020), hair style and colour per player (US4).
- Owner: the shirt hem zigzagged and the shirt sank into the cleft of the buttocks; shirt and shorts looked like one piece.
  Causes: garments were a constant offset of the skin (they followed every hollow); the shorts lay 2 mm under the shirt
  and poked through at the hem; the shirt had the thigh weights of the skin, so its hem rose with the thigh. Fixes in
  `tools/template_garments.py`: outward-only smoothing (fabric spans hollows), 9 mm between shirt and shorts, flared
  hems, the shirt hangs from pelvis and spine only, the waistband of the shorts from the pelvis (legs from the thighs,
  blended just under the shirt hem), a shadow of the shirt hem on the shorts. own-6 frame 120 from behind: clean hem,
  the raised thigh moves under the shirt.
- Owner: shirt hem still frayed, a bump over the crotch, the cleft of the buttocks, the collar standing off the neck,
  shorts looking like a skirt. The garments were still copies of the skin. Now (`tools/template_garments.py`): the shirt
  is one piece whose lower part is moved onto a hanging profile (convex hull of horizontal slices, falling straight
  down from chest, shoulder blades and buttocks, smoothed) and evened out on it; its hem lies just above the crotch; the
  collar comes down to 4 mm from the neck. The shorts are one piece cut from the body with a real crotch, moved onto the
  profile of the pelvis above the crotch and onto one profile per leg below it. Blender renders (front, back, side)
  and viewer close-ups of own-6 and opponent-15: clean hem, no bump, no cleft, two separate trouser legs.
  Open: the shorts stretch a lot behind a raised thigh (frame 120 of own-6).

## T031 – kit sheet on the template garments (2026-11-29)

- own-6 (red, number 6), opponent-7 and opponent-15 (green with white collar trim and sleeve stripes, white shorts, white
  socks with the knitted cuff of the sheet, number 15 on the back); squad page: both teams in their kit.
- Boots followed the toes of the foot (toe shoes); now the hull of slices across the foot (heel to toe), faded out at
  the ankle. Open: a small crease at the toe tip.
- The build tool now deletes the old figure first and stops when the Blender script fails (Blender ended with status 0
  after a Python error, so a failed build had left the previous figure in place).

## Football boots and hems (2026-11-29)

- Owner: wants real football boots, not fabric over the feet. The boot is now the modelled sports shoe of the MakeHuman
  asset pack (`shoes06`, CC0; its texture with stripes and logos is not used): its sock part cut off level above the
  ankle, the sole pressed to 11 mm, 20 studs below it (weights of the nearest sole point), our own material with a thin
  plate and laces across the instep. Its mask on the body (up the shin) is removed before the garments are cut, so the
  socks reach into the boot.
- Owner: the hems of shirt and shorts are not smooth, above all at the back. Measured in the built figure: the shirt hem
  rose by 2.3 cm towards the sides and jumped by millimetres from point to point. Cause: the offset along the normals
  also moved the points up and down (under the buttocks the normals point downwards). Where a hanging profile places a
  point, it now keeps its height on the body: hem height spread 0.3 mm (shirt), 0 (shorts). An attempt to snap points
  onto the cut (against sliver triangles) made it slightly worse and was removed.
- Owner: the boots read more like sneakers than football boots; accepted for now. Likely causes: the sneaker last of
  `shoes06` (round, high toe box, padded collar, thick upper). To revisit later: a lower, slimmer and more pointed upper
  hugging the foot, no padded collar, a visible stud plate.
- Owner (close-up, own team from behind): the edges of shorts and shirt are not perfect yet: the shirt hem bulges out
  over the shorts, the shorts hems are slightly wavy, a light spot at the outer corner of a shorts hem. Deferred; the
  owner wants to go on with the hair first.

## T034–T036, T038 – hair per player (2026-11-29)

- `tools/hair_style.py` on the demo scene (AI views of `lauf-auto/ki`): 18 of 19 players measured, 17 from the back view, own-1008
  from the side view (back view: very short dark hair on dark skin, the crown did not separate from the skin); opponent-1011 has
  no AI view (default `short`, reason written). Lengths 0.85–1.05 head heights: 17 × `short`, opponent-1007 `medium` (hair down to
  the collar). Debug image of all heads checked by eye: hair mask, lowest hair and neck row fit every head.
- A side view reads the length about 1.5 × shorter than the back view (median of the 17 players with both views); side lengths
  are scaled by that factor.
- `medium` was `short04` (slicked back, unlike any of the views); now `short03` (side fringe, down to the nape).
- Viewer: hair colour from `looks.hair` (unchanged AI colour) by ratio to the typical colour of the hair texture; the skin tint
  from `looks.skin` had never reached the template figure (it read `kit.skin`, which is not set) – fixed. Eyebrows: the hair colour
  35 % towards the skin, only the alpha of their texture (it is almost black strands on white transparent pixels; a ratio tint
  blew the edges up to white). Hair in two passes: opaque core (alpha ≥ 0.5) and blended strand ends.
- Close-ups (front and back) of own-6, own-15, own-1008, opponent-1004, opponent-15, opponent-1007: brown, black, dark brown,
  light brown hair; skin tones differ. Open: the fringe of `short02` still ends in a hard, ragged line on the forehead (geometry
  of its cards); the eyes look reddish (iris and sclera).

## T039–T041 – post-processing (2026-11-30)

- `fx=1` (default) on all four 3D pages: multisampled scene target (4×, needed by the alpha to coverage of the hair), GTAO,
  OutputPass, SMAA; `fx=0` renders directly as before. Match page from the follow camera: pitch lines and figure edges smoother,
  colours unchanged. Player page: occlusion under the arms and at the sides of the shirt, subtle (intensity 0.85, radius 0.3 m).
- The AO buffer at half resolution showed stair steps along the arms and single dark specks; now at full resolution.
- Hair cards and number labels are left out of the occlusion's depth and normal pass (their whole quads would cast dark halos).
- The composer's OutputPass also tone-maps the cleared background (the direct renderer does not): the dark blue-grey of the
  player page turned almost black. The clear colour is pre-compensated (inverse of the low part of the neutral tone mapping);
  same background with `fx=0` and `fx=1` now.
- Open: frame time on the owner's laptop (T043; the headless software renderer here says nothing about it).

## Sleeves (2026-11-30)

- Owner: the shirt sleeves stand off the arm, as the collar did. The shirt kept its 2 cm distance up to the sleeve end; now it
  comes down to 11 mm (outside the base layer: 6 mm plus 2 mm thickness) over the last 8 cm of the sleeve. Close-ups of own-6
  (posed, front and back) and opponent-15 (T-pose, back): the sleeve ends lie on the arm.

## T042 – physical skin and fabric (2026-11-30)

- `fx=1`: shirt, shorts, socks, base layer and gloves are knitted fabric (`web/app/lib/scene/fabric.ts`): a stitch relief as normal
  map (made in the viewer, 2.5 mm stitches, on coordinates projected from the rest pose, so the kit sheet coordinates stay as they
  are) and sheen; skin `MeshPhysicalMaterial` with a reddish sheen at grazing angles. `fx=0`: the plain materials as before.
- First try: a white sheen over the kit-sheet shirts made the green shirt look milky, and the relief showed moiré at mid distance;
  now a weak grey sheen on sheet garments and a flatter relief. Close-ups of own-6 and opponent-15 with `fx=0` and `fx=1`: same
  colours, fine knit visible up close; squad page from afar: no moiré.

## Eyes, hairline, eyebrows (2026-11-30)

- Eyes looked reddish: the eye material came out of the export as blended (the inside of the eye socket showed through), and the
  brown eye texture of MakeHuman has a red-brown iris and a pinkish white with veins. Now opaque; the iris gets a dark brown
  (keeping its pattern) and the white is desaturated by 85 %. Same iris for every player (eye colour is not measured).
- Fringe ended in a hard, brush-like line on the forehead: the opaque core of the hair began at alpha 0.5. Now 0.85, everything
  below down to 0.02 is blended: the strand ends thin out into the forehead.
- Eyebrows looked like painted bars with hard outlines (cut-out at alpha 0.15): now blended strands, alpha × 2.2, in the hair
  colour 12 % towards the skin.
- Face close-ups (device scale 2) of opponent-1004 and own-15 before and after.

## Hems (2026-11-30)

Owner: the edges of shorts and shirt are not right yet (back view: the shirt stands off over the shorts; slightly wavy hems; a
light spot at a shorts hem). Close-ups of the hips from behind, in front and the side (own-6, opponent-15), measured in the build:

- The hems looked rolled in over their last centimetre. The geometry was straight; the vertices along the hem shared their normal
  with the downward cut edge of the fabric (normal z −0.7 on average), smooth shading rounded the edge. The rim faces of the
  thickness are now flat with sharp edges to the outside.
- The shirt widened by 1.2 cm towards the hem (flare); now 0.4 cm: it no longer stands off over the shorts.
- Smoothing the hanging profiles pulled them in where the body widens fast (hips): the thigh came through the shorts at the hem
  (a skin-coloured wedge). Profiles now stay at most 2 mm inside their unsmoothed form.
- Points that kept their body height could fold over under the buttocks; heights are now evened out under the profile as well
  (the open edges stay put). Folded faces counted in the build log: shirt, shorts 0.
- A dark wedge with stepped edges above the shirt hem at both sides, red and green shirt alike: not geometry (normal and vertex
  colour renders were clean) but the kit-sheet mapping. Triangles further out than the shoulder joint took the sleeve mapping,
  and the hips of the shirt reach that far. Sleeves now only down to 12 cm below the shoulder joint. Also: front or back of the
  sheet is chosen by the middle of the garment at each height instead of the triangle normal (straight side seam), and the
  shading of the previous figure's hem rim is no longer applied to the template's garments.
- The light spot at the front of a shorts hem is a small white mark the image AI drew into the kit sheet; kept (AI views are used
  unchanged).
- Open: gloves have 248 folded faces (only worn by players with gloves; not seen in this scene).

## T044–T049 – face from the image-AI front view (2026-11-30)

- MediaPipe 1.2.3 added to `.venv` with uv (five new packages, nothing replaced; numpy 2 stays); Face Landmarker model pinned by
  sha256 in README.
- Template: the head of the GLB rasterised from the front in Python (Blender's renderers crash headless here); 468 points found,
  mapped to texture coordinates. Players: on the whole 1152 × 1536 view the face (about 110 px) was too small for the
  landmarker; on a head crop (person mask, upscaled to 512 px) all 18 players with a front view gave 478 points, also on dark skin.
  opponent-1011 has no front view (reason written).
- The face lies rotated by 90° in the MakeHuman texture; the warp works in texture pixels, so it does not matter.
- First run: the views have the fringe down to the brows and its shadow above them; painted on the forehead it gave a dark band,
  and the template's eyebrows doubled those of the view. Now the face fades out from the upper edge of the brows to 22 % of the
  way to the top of the forehead, the template's eyebrows are left out when a face is used, the mask edge is 8 % of the face width.
- With a face, the rest of the skin takes the skin colour of the face (median of the cheeks of the view) instead of the video's,
  so face and neck meet without a seam.
- Close-ups (device scale 2, front) of own-6, opponent-15, own-1008, opponent-1004 next to their views: features in place, no
  double features, no visible seam. Limits: the face of the view is about 110 px wide, so it is soft up close; its light is that
  of the view (front light) on top of the viewer's.

## T030, T037, T038, T043, T024, T050, T051 – presets per team, frame time, final checks (2026-11-30)

- `adult-male` and `adult-female` built with the same command (5.7 and 5.8 MB). The viewer loads only the presets the scene's teams
  wear (`web/app/lib/scene/presets.ts`): default for the teams, `adult-male` for the referee, `teams.<team>.figure` where the scene
  names one (`tools/kit_sheet.py ... --scene SCENE --figure PRESET`, unknown preset → exit with the list). Shown on the opponents with
  `adult-female` (a copy of the meta, restored afterwards): adult proportions, bust, longer legs; referee taller in `adult-male`. Not
  tuned (FR-006a only asks for the proof): on both adult presets skin shows through the side of the shorts, the shirt is tight at
  the bust of `adult-female` (31 folded faces).
- Hair per player (T038): see the hair entry above; squad page pairs: own-15 (black hair) next to opponent-1004 (light brown),
  own-1008 (dark skin) next to opponent-15 (light skin): they differ in hair and skin and not otherwise.
- Frame time: every stage writes its mean over 5 s to `<html data-frame-ms>`, `viewer_shot.py --frame-time` prints it. Here only
  software WebGL (llvmpipe): demo scene 2.1 s per frame with `fx=0`, 6.4 s with `fx=1`; says nothing about a GPU. The measurement
  on the owner's laptop (SC-006, ≥ 30 fps) is open.
- Playback of the demo scene at 2, 5 and 8 s (follow camera on own-6): no console errors, feet on the grass, no stray limbs.
- All checks: `pnpm -C web lint`, `typecheck`, `test` (229), `generate`; `python -m unittest discover tests` (943). One network test
  (review server) failed once with a broken pipe and passed on the next run.
- Not done in this feature: skin normal and roughness maps (T020), the automatic penetration check (T032); owner acceptance (T052)
  and with it the removal of the previous figure (T053) are still to come. `graphify-out/` is git-ignored and refreshed on `main`
  after the merge (constitution: not on a feature worktree).

## Neckline and patches on the shirt (2026-11-30)

- Owner: the shirts still have patches, and the neckline looks double. The collar drawn in the kit sheet lay about 2 cm below the real
  neckline: the mapping used one top height for the whole torso, the shoulder top of the mesh against the top of the sheet's silhouette in
  its middle column, and that is the inside of the back collar seen through the neck opening, not the front neckline. Now
  `tools/kit_sheet.py` measures the front neckline (the lowest strong change of brightness down the middle: own 0.143, opponent 0.113 of
  the shirt height, `shape.neck`; tests in `tests/test_kit_sheet.py`) and the viewer maps the torso column by column: the top edge of
  the mesh in each column (neckline, shoulders; front and back apart) meets the top edge of the sheet's shirt there, along a curve
  through the neckline in front. Both sheets were put into the demo scene again (only `shape.neck` added; boxes and the rest unchanged).
- The dark patches at the armpits: the underside of the sleeve is clamped to the edge of the drawn sleeve, where the sheet has the
  sleeve's outline and shadow; the sleeve mapping now stays within 75 % of the sleeve's half width.
- Close-ups (device scale 2) of own-6 and opponent-15 from the front and the side: one neckline with the collar rib at the edge, no
  patches at the armpits. Open: the lower edge of the opponents' white collar rib is slightly ragged (the band is narrower than the
  triangles there).

## Long sleeves (2026-11-30)

- FR-009 asks for both sleeve lengths; there was only the short-sleeved shirt, and the base layer (coloured per player) could not carry
  a kit's sleeve design. `tools/template_garments.py` now also builds `Garment_shirtLong`: the same shirt (collar, hem, hanging profile,
  the short shirt's 11 mm distance from the arm) with the sleeve going on to 4 mm before the wrist joint, coming down to 8 mm over 6 cm
  and lying on the wrist as a 3 cm cuff (outside the gloves). `youth-14-male`: 7.2 MB (was 5.8), long shirt 0 folded faces.
- The sleeve length is a fact of the team (`sleeves` in TEAMS.json → `looks.kit.teams.<team>.sleeves`); a guess from the sheet's shape
  was tried on synthetic silhouettes and dropped: long sleeves hanging down reach the rows in which `shirt_shape` reads the torso. The
  torso edges are now read on the run through the middle of each row, and the prompt asks for long sleeves stretched out sideways.
- No long-sleeved kit sheet exists yet (no paid call made): the checks used the opponent's short-sleeve sheet with `sleeves: "long"` set
  in a local copy of `veo-szene-nah-ki`, so the drawn short sleeve (green with a white band before the cuff) is stretched from the shoulder
  to the wrist. opponent-15 in the T-pose (front, along the arm), posed (front, both sides), opponent-7 posed from behind, close-ups of
  both cuffs at device scale 2: the sleeve runs to the wrist with the sheet's sleeve design and its cuff, the end is a smooth ring with
  visible fabric thickness lying on the wrist, it bends with the elbow; the base layer is hidden. Because the short sheet sleeve is
  stretched to about three times its length, the white band is soft at its edges; a real long-sleeve sheet will not have that.
  own-6 (short sleeves, base layer): unchanged. The seam between sleeve and torso mapping at the back of the shoulder is a little
  ragged, as on the short shirt.

## Build fingerprint (2026-11-30)

- `presets.json` listed every `template-*.glb` in the output folder, also figures built from older inputs. Each figure now carries the
  fingerprint of its inputs in the GLB, and the listing keeps only the current ones. Built `adult-male`, `youth-14-male` and
  `adult-female` in that order into a fresh folder holding the old `youth-14-male`: the first build named the stale `youth-14-male`
  with its rebuild command and removed the old listing; after `youth-14-male` the listing had both, after `adult-female` all three
  (7.1, 7.2 and 7.1 MB with the long shirt); `--check` reports `current: true` for each and fails on the old figure.
- Viewer with the three rebuilt figures: squad page (own team short sleeves with base layer, opponents long sleeves, referee in
  `adult-male`) and match page at 5 s load and show every figure. opponent-15 in `adult-female` with long sleeves (a local copy of the
  meta): the sleeves and cuffs sit as on the youth; the forearm hanging at the hip cuts into the side of the shirt, and skin shows at the
  side of the shorts, as noted before for the adult presets (not tuned; T032 penetration check still open).

## Header of the single-player page (2026-11-30)

- `/player?match=veo-szene-nah-ki&player=opponent-15` at 1000×800: the layer select sat in an unclosed `w-56` box that also held both
  links and the status line, so "Steuern (W A S D) →" broke before its arrow onto "Kader" and the status ran down a 220 px column.
  The box is closed after the select, the links stay together on one line, and the status fills the rest of its row (at least 240 px,
  otherwise a row of its own). Checked at 400×800, 1000×800 and 1600×900: no overlap; at 1600 everything but the links and the status
  fits one row, at 400 each control takes a row and the status wraps in full width.

## T032 – automatic penetration check (2026-12-01)

- `tools/viewer_shot.py veo-szene-nah-ki … --no-ui --penetration RESULT.json` opens the match viewer with `check=1` and runs
  `window.__figureCheck(5)` (`web/app/lib/scene/figure-check.ts`, geometry in `penetration.ts`). Each player gets a figure of their own from
  the page's factory and looks (preset by team, kit sheet, sleeve length, base layer, boots), posed by the viewer's `setPose` and skinned on
  the CPU with three's `SkinnedMesh.applyBoneTransform` (the shader's skinning; normals with the same blend).
- Definition: a body vertex is checked for a garment the figure wears when, in the rest pose, the ray outwards along its normal meets that
  garment within 6 cm, or the vertex already pokes through it (the ray inwards meets its outer side within 2 cm). Because the build removes
  the body faces deep under shirt, shorts, socks and boots, these are the bands along neckline, sleeve ends and hems, the arm under the base
  layer and the feet under the boots (youth: shirt 259, shorts 96, socks 294, boots 182, base layer 840 vertices). Posed, the vertex is
  hidden when the ray outwards along its posed normal enters one of its garments (or leaves it: within the fabric); otherwise it is outside
  by the distance along the ray inwards to the garment's outer side. Only the part of the garment that covered the vertex at rest counts:
  triangles within 6 cm of the rest hit point and not wholly more than 3 mm behind the vertex at rest. A frame fails for a figure when any
  vertex is more than 2 mm outside all of its garments.
- Why rays: FR-011 measures along the body normal; rays of at most 8 cm in a hashed 2 cm grid of the garment triangles near the covered
  body. 50 frames × 20 figures in 19–20 s in the headless browser here (about 32 s with page load).
- Demo scene (`youth-14-male` for both teams, `adult-male` for the referee): **verdict FAIL, 2 of 20 figures at or above 1 %.**
  - referee-1001 (adult-male): 50 of 50 frames (100 %), deepest 5.5 mm at frame 65 (shorts, left thigh, vertex 8705). T-pose
    close-ups from the side: a skin-coloured wedge through the side of the trouser leg above the hem. Present at rest already, so in every
    frame; it is the "skin at the side of the shorts on adult presets" noted before (the leg profiles of the shorts on adult proportions).
  - own-15 (youth): 3 of 50 frames (6 %), deepest 6.1 mm at frame 150 (base layer, left forearm next to the elbow, vertex 8175). Close-up
    of frame 150: with the elbow strongly bent a skin-coloured sliver comes through the black base layer at the point of the elbow.
  - The other 18: 0 of 50 frames; their deepest points (1.1–1.8 mm, tolerated) are all at the instep under the boots.
  - Not tuned in this task (as asked); the check only reports.
- All teams in adult presets (a local copy of the scene with `teams.opponent.figure = adult-female`, `teams.own.figure = adult-male`): 20 of 20
  fail with 100 %: adult-female 16.0–18.4 mm, adult-male 5.2–6.0 mm, all at the side of the shorts (T-pose of opponent-15 in adult-female:
  a stepped skin wedge through the side of the trouser leg); own-15's elbow fails there too (5.7 mm).
- Artefacts of the measure found on the screenshots and fixed in the check: (1) the far wall of a sleeve taken for its outer side: on
  own-1003 and own-1007 the end of the base layer at the wrist slid past a body vertex and the ray inwards met the inner wall on the other
  side of the wrist (37–39 mm, every frame); only the part of the garment over the vertex at rest counts now. (2) Body poking through a
  garment at rest was not checked at all (the referee's and the adult shorts' wedges passed); vertices through a garment at rest are now
  covered. (3) The modelled boot dips up to about 1 cm into the foot at its opening (instep, lining): counting those parts as over the
  vertex or not changed the right instep between 1.3 and 14 mm on several youth figures; parts wholly more than 3 mm behind the vertex at
  rest do not count, and the instep stays under 2 mm. Close-ups of opponent-15 at frame 10 (right foot, the worst instep before): the boot
  opening gapes at the instep and the white sock and a few skin specks show; the sock is a garment, which the check does not measure.
- Limits: body parts that no garment covers are not measured (the hand or forearm of opponent-15 in adult-female passing into the shirt at
  the hip, a forearm at the hip in general), nor garments through garments (sock through the boot) or body through body; vertices only, not
  the faces between them; normals of the skinned vertices; bone lengths fitted on the first posed frame, as in the viewer from the start;
  every 5th frame. Vertex checks in which no garment was met in either direction: at most 0.4 % per figure.
- Review follow-ups (PR #46): (1) the fit no longer depends on `step`: each figure is fitted on the player's first posed frame of the
  scene (position and pose in the data, as the match viewer fits it played from the start) before the sampled frames are measured, and the
  result records it per figure (`fitFrame`; `web/app/lib/scene/figure-frames.ts`). On the demo scene every player is posed from frame 0,
  so the fit frame is 0 for all 20 and the numbers above are unchanged (identical JSON before and after at step 5 and at step 10).
  Step 5 / 10 / 1 per figure (failing frames, deepest point): referee-1001 50/50, 25/25, 250/250, 5.46 mm at frames 65, 70, 82; own-15
  3/50, 1/25, 11/250 (4.4 %), 6.14 mm at frame 150 at steps 5 and 10, 9.70 mm at frame 148 at step 1; the other 18 pass at every step
  (deepest 1.05–1.85 mm, instep under the boots); a frame sampled at two steps gives the same depth (e.g. own-15 frame 150, opponent-15
  frame 30, own-1005 frame 20). (2) A pose chunk that cannot be loaded no longer passes silently: `track.loadPoses` says whether the chunk
  loaded, failed or does not exist; frames whose chunk failed count per figure as `unloaded` (a player without a pose in a loaded chunk as
  `noPose`), and a figure with unloaded frames, an uncertain fit frame or no checked frame makes the verdict `incomplete`, exit status 3 of
  `viewer_shot.py --penetration` (1 stays "target missed"). Checked with the pose chunk removed from a copy of the scene: 20 of 20 figures
  incomplete, exit 3.
- SC-004 was unmet on the demo scene at this point because referee-1001 and own-15 exceeded the 1 % target; fixed by T057 (next section).

## T057 – garment fixes for the demo-scene failures (2026-12-01)

- referee-1001 (`adult-male`), shorts: the profiles of the shorts (`hanging_profile`, built from the body's triangles) used the shirt's trunk
  filter, which drops every triangle with a vertex beyond 0.95 of the shoulder joint's distance from the middle (about 0.19 m). The hips of the
  adult presets reach 0.20–0.21 m, so the slices of the legs were cut at 0.18 m and the leg profile (hull plus 11 mm) ended inside the trochanter
  (profile slice at z 0.73: hull 0.18 m, body 0.201 m). Diagnosed from the built figure in Blender (body vertices with a ray inwards meeting the
  outer side of the shorts: 10 vertices at x ±0.20, z 0.69–0.73, up to 6.6 mm) and from the profile tables of the build (dumped from `build()`).
  Fix: `shorts_profiles` (`tools/template_garments.py`) builds the pelvis and leg profiles from all triangles (the shorts lie below the arms in
  the T-pose). After it the same ray test finds no body vertex outside the shorts on `adult-male`; the T-pose close-up of referee-1001 from the
  side and from behind shows a smooth trouser leg, no wedge (adult-female: same, opponent-15 in `adult-female` side view checked).
- own-15 (`youth-14-male`), base layer: with the elbow strongly bent the point of the elbow came through (6.1 mm at frame 150, 9.7 mm at step 1,
  frame 148). The skin weights of the base layer are those of the body (nearest face) and unchanged; the garment now stands further off the arm
  around the elbow: `ELBOW = (0.011, 0.07)` (`elbow_pad`: +11 mm over the elbow joint, easing out over 7 cm along the arm, in addition to the 6 mm
  of `PAD["baseLayer"]`). Tried first with +8 mm: 1.5 mm outside at frame 150 at step 5 and 2.0 mm (one frame of 250, above the 2 mm tolerance) at
  step 1; with +11 mm no frame has a body vertex outside the base layer. Cost: a gentle swelling of the sleeve at the elbow in the T-pose (about 1 cm
  in the silhouette, close-up checked); the long shirt over it is at 20 mm there and stays outside. The cause of the sliver was not traced
  down to the individual blend of bones (only that more distance removes it).
- Left over once the shorts passed (referee-1001, boots): the foot came through the wall of the boot at the ankle and instep by up to 2.8 mm at
  rest on the adult presets (the shoe asset is fitted to the body to within a few mm), 2.1 mm in one of 50 frames (2 %, still failing the
  target). `BOOT_INFLATE` (`football_boots`): the boot stands 5 mm further out along its normals above its sole (full from 4 cm above the
  floor, none below 2 cm; 3 mm still left 2.1–2.5 mm in one frame each of four adult-male figures in the all-adult scene). The boots look as before
  in the close-up (T-pose, referee-1001), the studs and the sole are untouched.
- Demo scene (`youth-14-male` and `adult-male` rebuilt from the changed `template_garments.py`, all three presets rebuilt): **verdict PASS, 0 of 20
  figures at or above 1 %.** Step 5: no figure has a checked body vertex (one the rest-pose coverage rule includes) outside its garments in any sampled frame. Step 1 (250 frames, 135 s): 0 failing
  frames for every figure; the only vertices outside any garment are opponent-15 (0.75 mm) and opponent-1008 (1.59 mm) at the sock (below the
  2 mm tolerance); before: 1.05–1.85 mm at the boots. Before T057: referee-1001 50 of 50 frames (5.5 mm), own-15 3 of 50 (6.1 mm).
- All teams in adult presets (the local scene copy of T032, `own` in `adult-male`, `opponent` in `adult-female`): before 20 of 20 figures failing
  (adult-female 16.0–18.4 mm, adult-male 5.2–6.0 mm at the side of the shorts, own-15 elbow 5.7 mm); step 5 now PASS, 0 of 20, no checked body vertex
  outside any garment of any figure (deepest of the step-5 run with `BOOT_INFLATE` 0.003: 2.5 mm at the boots, which led to 0.005). Step 1
  (250 frames): PASS, 0 of 20 at or above 1 %, but not clean: opponent-15 (`adult-female`) has 2 of 250 frames (0.8 %) with 3.2 mm outside at the
  boot (vertex 4963, frame 11 and one more); every other figure stays below 1 mm (boots, own-15's base layer 0.97 mm). Left as is: it is below the
  target and `adult-female` is not in the demo scene.
- Tests: `tests/test_template_garments.py` (numeric functions of `template_garments.py` with Blender stubbed: the leg profile of a box body
  wider than the trunk filter reaches the body plus the pad, which fails with the old filter; `elbow_pad` peak, symmetry, easing out); the
  rest of `tests` unchanged and passing. Built figures carry a new fingerprint (the script is part of it): all presets must be rebuilt.

## Collar and patches on the kit-sheet shirts (2026-12-01)

- Owner: the shirts look good but are partly still blotchy, and the collar is not right. Reproduced on `veo-szene-nah-ki`, own-6 (red)
  and opponent-15 (green with white collar and cuffs), `/player?…&tpose=1&turn=0&cam=1.2,0.9,0|60|180` and posed (`cam=1.1,1.4,0|90|180`),
  device scale 2: a wide flat collar patch of another shade with a stepped edge on one side, lighter specks and streaks on the shoulders
  and along the raglan seams, light rims at the sleeve ends; on the green shirt the white rib lay below the neck opening with green
  between, and the back had no rib at all.
- Causes, checked by rendering the garments offline with a diagnostic sheet (the raw sheet with the background blue and its 2 px
  outline yellow, mapped with the viewer's own `garmentUv` in node):
  - Shoulders: every column of the torso met the top of the drawn shirt at one height (`shape.body[2]`, the top of the neck), but the
    drawn shoulders slope down to the sleeves. The whole shoulder cap from the raglan seam outwards, front and back, read the filled
    background above the drawn shoulders; `extend_edges` smears the outline's light anti-aliased fringe into it, hence the specks and
    light streaks. The dark lines from the collar to the armpits are the raglan seams the sheet draws (the green kit's dark sleeve
    panels), not mapping seams; they now run cleanly from the collar to the armpit.
  - Sleeve ends: the sleeve mapping ran up to 15 % past the cuff, onto the outline and the background (also on the inside of the
    sleeve opening). Shorts and socks read their top rows on the outline too, and a thin sock (opponent) half of its rectangle, of which
    the leg is only a part.
  - Collar: the torso mapping carried the drawn collar ring along. Its column heights came in 64 steps over the chest (the stepped edge),
    the front curve was a parabola narrower than the drawn ring (rib pieces at its sides) and the 3D neck opening is shaped unlike the
    drawn ring, so the rib landed as a patch below the opening; the back used the front's top and showed only a sliver of its rib.
- Fixes (viewer-side, `web/app/lib/scene/garments.js`; measurements in `tools/kit_sheet.py`, tests in `tests/test_kit_sheet.py` and
  `garments.test.ts`):
  - `kit_sheet.py` measures the shoulder line of front and back (`shape.top`, 33 columns between the body edges), the collar
    (`shape.collar`: the front and back rib down the middle between their edge lines, their full heights, and the outer edge of the front
    ring as a lower half ellipse fitted to the colour edges through its bottom; a white rib on green is told from its inner edge by the
    colour outside the ellipse) and the sock legs (`shape.sockL/sockR`). The background fill starts 2 px inside the outline instead of 1,
    so the fringe is no longer smeared out.
  - The torso reads the sheet from the shoulder line (1.2 % inside it) down; its width is matched per height band (the hem width had
    clamped the wider chest to the sheet's edge column); the top edge per column is interpolated between 5 mm columns instead of 64 steps.
    Sleeves stop 7 px before the end of the drawn cuff; shorts start at 3.5 %, socks at 1.5 % of their rectangle and the sock leg inside its
    measured outline.
  - Template figure: the rib is a band of its drawn height along the 3D neck opening (`collarBand`: the opening is the highest point of
    the shirt per angle round the neck, every vertex gets its distance from it). On the band the shader reads a strip around the middle of
    the drawn rib, front rib in front, back rib behind, blended at the sides; the torso starts below the band and leaves the drawn ring
    (widened by 12 %, 2 % margin) and the back rib out. Computing the band costs about 90 ms per shirt and sheet layout, once per preset.
    The previous figure (`figure=legacy`) keeps the old collar on its neckline but gets the shoulder, sleeve, shorts and sock fixes.
- Offline count of vertices whose texture coordinate lies outside the drawn piece (2 px outline excluded; band excluded): own shirt
  5098 → 0, long shirt 9352 → 0, shorts 1753 → 24, socks 2414 → 18; opponent shirt 4278 → 443, long shirt 6354 → 2341, shorts 1582 → 12,
  socks 5710 → 210. The opponent's remaining ones lie on the white cuffs, which are close to the light grey background in the mask (not
  outside the sleeve) and in the armpit notch of the torso (36 vertices).
- Before/after (same views, scale 2): red: shoulders without specks or light streaks front, back and side; the collar is a darker rib band
  following the opening all round instead of a patch with a stepped edge. Green: a clean white rib band along the whole opening, also at
  the back; no green gap between neck and rib; the dark raglan panels reach the collar; sleeve ends without light rims; posed (frame in the
  middle of the scene) the band moves with the neck. A light dotted line along triangle edges below the band in the first version came from
  a placeholder depth far from the neck (the soft band edge mixed rib into the triangles at the jump); the depth is now computed for every
  vertex and the soft edge is at most 2 mm.
- Both team sheets of `veo-szene-nah-ki` were put into the scene again (`tools/kit_sheet.py … --scene`, free and deterministic): adds
  `top`, `collar`, `sockL/sockR`, refreshes the filled `kit/<team>.png`; boxes unchanged; the opponent's body edges moved by up to 0.5 %
  (the current `shirt_shape`). Scenes imported earlier keep working: without `shape.top` the shoulder line is estimated from the sleeve
  root, without `shape.collar` there is no band (the old collar mapping), without sock legs the old half rectangle. No preset rebuild.
- Open: the band's rib is a strip read back and forth, so a print on the collar (none on these kits) would be mirrored; on the green shirt
  the band's lower edge is a little soft at grazing angles; the seam between torso and sleeve mapping at the shoulder joint is still
  visible on close inspection of the green raglan panel; a few vertices in the green shirt's armpit notch read the outline.
