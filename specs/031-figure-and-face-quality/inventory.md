# Inventory: what looks wrong on the players (feature 031)

Status: written 2026-12-18 from my own reading of the gallery. Owner reply 2026-12-18 to the list and the proposed ranking: "mach das" (go ahead). No per-weakness marks were given, so every "Owner mark" stays pending and the proposed ranking below is used as the working order; the blind rounds are what decide each step. Every weakness below is **my observation offered for the owner to confirm**; it makes no claim of quality. The column "Owner mark" is empty until the owner has looked (seen / not seen / seen but different, in the owner's words).

## Method

- Build: the start build (viewer as it was before this feature, frozen under `data/work/figure-face-031/builds/start`).
- Scenes: `veo-szene-nah-ki` (21 players, 18 with an AI face image, moment 3.2 s) and `veo-szene-722` (95 entities, standard faces only, moment 8.0 s).
- Players: nah-ki `own-15`, `own-6`, `own-1003`, `own-1008`, `opponent-1001`, `opponent-7`, `opponent-1004`, `opponent-1008` (dark to light skin, with and without face image); 722 `own-6`, `own-9`, `own-1`, `own-2`, `opponent-5`, `opponent-7`, `opponent-17` (two goalkeepers).
- Distances (shot id suffix): **D0** match viewer, wide, players moving; **D1** follow camera, zoom 6; **D2** follow camera, zoom 12, high quality, moving; **D2n** player page, whole body, neutral T-pose, high; **D3** player page, face from the front; **D3q** face from 35 degrees. Shot ids are `g-<nahki|p722>-<player>-<distance>`; 90 shots plus a contact sheet per scene and distance, all under `data/work/figure-face-031/gallery/` (local only, images of minors, never committed).
- GPU: Intel iGPU (the NVIDIA card was busy). Frame time on NVIDIA is not measured yet (task T011).
- Not measured, only looked at: no automatic realism score exists; the owner's eye is the measure.

## Measurements

Template figure `template-youth-14-male.glb` (8.4 MB), one shared figure for every player:

| Part | Vertices | Triangles | Maps |
|------|---------:|----------:|------|
| Body incl. head | 10225 | 18576 | colour 2048², normal 2048², metal/rough 1024² |
| Eyes | 96 | 172 | colour 1024² |
| Eyebrows / eyelashes | 124 / 250 | 192 / 368 | colour 512² each |
| Hair short / medium / long (cards) | 1794 / 1034 / 3312 | 3344 / 1922 / 4108 | colour 1024², alpha |
| Garment shells (shirt, long sleeve, shorts, socks, boots, gloves, base layer) | about 98000 | about 176000 | none (colour set in code) |
| Whole file | 120684 | 214526 | 17 meshes |

The head is part of the body mesh; no separate head with its own density. The skin normal map is synthetic (high-pass of the colour map plus a tiled pore pattern); roughness is one value per region.

Per-player appearance in the viewer:

| Scene | Video look tile per player | Face image | Face image size |
|-------|---------------------------|------------|-----------------|
| nah-ki | 512 px (4096×1536 sheet, 19 players) | 18 players | 330×509 px |
| 722 | 128 px (1024×384 sheet, 18 players) | none | none |

Visual estimates from the gallery pictures, not per-shot pixel measurements (1200×800 frame, approximately ±10 %):

| Distance | Player height | Head height |
|----------|--------------:|------------:|
| D0 | about 80 px | about 10 px |
| D1 | about 270 px | about 40 px |
| D2 | about 590 px | about 95 px |
| D2n | about 580 px | about 85 px |
| D3 | head fills the frame | face (brows to chin) about 450 px |

Per-shot player and head pixel heights are still unmeasured. `gallery.json` marks these fields as pending; do not use the estimates above as measured gate data.

## What the video can supply

From the detection boxes in the video (lens 2048×1024) and the render-next-to-video sheets (`tools/look_compare.py`, label `031-start`, local under `data/work/look/veo-szene-nah-ki/031-start/`):

| Scene | Player height in video, median (p10 to p90) | Head height at share 0.176 |
|-------|---------------------------------------------|---------------------------|
| nah-ki | 77 px (32 to 129) | about 13 px (6 to 23) |
| 722 | 58 px (34 to 88) | about 10 px (6 to 15) |

- A face in the video is 6 to 12 px wide: eyes, mouth and hair line cannot be read at the panorama. Everything a face shows at D2 and D3 therefore comes from the template and the AI face image, not from the video.
- What the video does show at D0 and in the close-up crops: shirt colour (darker and less saturated than the render), long dark sleeves, the shirt number and a print on the chest, orange boots, and body build. The render has the number, the dark sleeves and boot colour, but not the chest print and not the shading of cloth.
- Skin tone per player: available as one colour (7 players in nah-ki have it), not as texture.

## Weaknesses

Effort: S under a day, M a few days, L open-ended. Gain: how many of the distances and players it touches and how visible it is to me. All are to be judged by the owner in a blind round, and by a clip where motion matters.

### W01 Face patch has a visible edge
- Seen in: `g-nahki-own-6-D3`, `g-nahki-own-1003-D3q`, `g-nahki-opponent-1001-D3`, `g-nahki-own-15-D3`, contact sheet nah-ki D3 and D3q. Distances: D2, D3, D3q. Players with an AI face image only (not 722, not `own-1008`, `opponent-1004`, `opponent-1008`).
- What: a rectangular patch with a hard edge at the forehead below the hair and at the cheeks, different in tone and sharpness from the skin around it; ears and neck keep the base skin tone.
- Cause: the warped AI face is blended over the base skin map with a feathered mask (`tools/face_atlas.py`, `FEATHER = 0.08`). A visible rectangular edge remains in the gallery; its source is not established yet. The skin tone shift depends on `skinVideo` and is absent when no measured video tone is available. Place: `web/app/lib/scene/template-materials.ts` (`withFace`), `web/app/lib/scene/looks.js` and `web/app/lib/scene/face.ts`.
- Gain: high at close distances; effort S to M. Judged: blind pairs at D2 and D3 on the 18 players with a face image.
- Owner mark: pending.

### W02 Skin is flat and waxy
- Seen in: all D3 and D3q shots, for example `g-p722-own-6-D3`, `g-nahki-opponent-1004-D3`. Distances: D2, D3.
- What: smooth, even skin with no visible pores, no shine variation on forehead, nose and cheeks, no fine colour variation (redness, shadow under the eyes), nose reads very bright.
- Cause: synthetic normal map, one roughness per region, wrapped diffuse without detail. Place: `web/app/lib/scene/skin-light.ts`, `tools/template_skin.py`, template skin maps.
- Gain: high at D3, medium at D2; effort M. Judged: blind pairs at D2 and D3.
- Owner mark: pending.

### W03 Eyes look painted on
- Seen in: all D3 and D3q shots, for example `g-p722-own-9-D3`, `g-nahki-own-1003-D3q`. Distances: D3, D3q, partly D2.
- What: dark flat pits without a catchlight or wet shine, a hard dark rim, a grey sclera; the eyes of every player look at the same point and look the same.
- Cause: the eye mesh uses the template eye texture recoloured, opaque, no gloss or depth. This is the never-built part of feature 022 (tasks T031 to T038). Place: `eyeMaterial` in `web/app/lib/scene/template-materials.ts`.
- Gain: high at D3, low at D2 and below; effort S to M.
- Owner mark: pending.

### W04 Hair is a solid cap
- Seen in: `g-nahki-own-15-D3`, `g-nahki-opponent-1004-D3q`, `g-nahki-opponent-7-D2`, `g-nahki-own-6-D1`. Distances: D1 to D3.
- What: one smooth mass with a hard cut-out hairline at the forehead and sideburn, no strand highlight, no loose strands at the edge; from the side it looks like a helmet. Few hair shapes, so many players have the same head of hair.
- Cause: alpha cards (1034 to 3312 vertices) with one texture each, no anisotropic highlight, no per-strand variation. Place: `hairLayers` in `template-materials.ts`, hair meshes in the template.
- Gain: medium to high at D1 to D3; effort M. More hair shapes without new assets is a closed dead end.
- Owner mark: pending.

### W05 Skin tone differs between face, ears and neck
- Seen in: `g-nahki-own-6-D3`, `g-nahki-opponent-1001-D3`, `g-nahki-own-1003-D3q`. Distances: D2, D3.
- What: face lighter or more yellow than the pale ears and neck, so the face looks like a mask.
- Cause: skin tone per player is shifted from the video when `skinVideo` is available; the AI face keeps its source colours when no measured tone is available. The overlap between the 18 face-image players and the 7 players with `skinVideo` needs to be identified before planning a tone adjustment. Related to W01.
- Gain: medium; effort S. Judged together with W01.
- Owner mark: pending.

### W06 Brows and lashes look stuck on
- Seen in: `g-nahki-own-1008-D3`, `g-nahki-opponent-1004-D3`, `g-nahki-opponent-1008-D3`. Distances: D3, D3q.
- What: thin, dark, hard-edged brow lines lying on the skin, identical shape for everyone; lashes only visible in profile.
- Cause: brow and lash cards with a flat colour map. Place: `eyebrowMaterial` in `template-materials.ts`.
- Gain: low to medium at D3; effort S.
- Owner mark: pending.

### W07 Everyone has the same face
- Seen in: `sheet-p722-D3` (seven players, one face), `g-nahki-own-1008-D3`, `g-nahki-opponent-1004-D3`, `g-nahki-opponent-1008-D3`. Distances: D2, D3.
- What: without an AI face image all players share the standard face and head shape, and the same body; only skin tone, hair colour and shirt differ.
- Cause: by decision (default faces unless the video has enough information, memory "gesichter-standard-und-ablage"); the face shape per player is a closed dead end. This may be what the owner means by "computer graphics" at the panorama, or not: the mark decides.
- Gain: unknown, depends on the owner's mark; effort L. Judged: not as a blind pair of renders, a question to the owner.
- Owner mark: pending.

### W08 Clothing is flat colour
- Seen in: `g-nahki-opponent-1001-D2`, `g-nahki-own-1003-D2n`, `sheet-p722-D2n`, `g-nahki-own-15-D0`; compare `closeup-own-6.png` next to the video. Distances: D0 to D2n.
- What: saturated flat red or green, bright where the video shows darker, muted cloth with creases and a chest print; no folds, no wear, no sponsor print; shorts and socks like plastic; shoes plain.
- Cause: shirt colour is one value per team with a knit normal map; folds only from the cloth step on moving players. Place: `numberOnShirt` and `cloth` in `template.ts`, `template-materials.ts`.
- Gain: medium to high at D0 to D2 because it covers most of the pixels of a player; effort M. Judged: blind pairs at D1 and D2 and a clip.
- Owner mark: pending.

### W09 Body reads as smooth tubes
- Seen in: `g-nahki-own-1003-D2n`, `sheet-p722-D2n`, `g-nahki-opponent-7-D2`. Distances: D1, D2, D2n.
- What: limbs without muscle or bone shape, blocky mitten hands, long dark sleeves as flat black tubes, the same build for all players, T-pose chest with a seam of the shirt.
- Cause: one MakeHuman youth preset for everyone, generic hands, base layer garment as plain shell. Place: template figure; body build per player is not measured from the video.
- Gain: medium; effort L (needs per-player build from the video or new body variants).
- Owner mark: pending.

### W10 Figure looks lit separately from the pitch
- Seen in: `g-nahki-own-6-D1`, `g-nahki-opponent-1001-D2`. Distances: D0 to D2.
- What: clean, bright figures on a darker, noisier pitch; the video player has a muted colour range and soft edges, the render has crisp edges and saturation.
- Cause: colour grade and light are global; the figures are not matched to the video's tone. Related to W08. Place: scene light and grade.
- Gain: medium at D0, where faces cannot show anything; effort S to M. Careful: global colour grade is allowed (constitution VII), the fidelity colour measure must not get worse.
- Owner mark: pending.

### W11 Neck is too thick (added after round S01)
- Owner's words in the S01 round: "Stiernacken" (bull neck), seen at D3 and D3q.
- Cause: not yet looked at; the neck is part of the body mesh of the template and the garment collar sits over it. To be checked in the mesh and the shirt collar before a step is designed.
- Owner mark: seen (S01 notes on pairs p02 and p06).

### W12 Forehead reads as one dark brow (added after round S01)
- Owner's words: the eyebrows are not recognisable, the whole forehead is dark, it looks like a monobrow; D3.
- Cause (hypothesis): the AI face image carries a dark band over the brows and the template brows are dropped for face-image players (`Eyebrows` is removed when a face exists), so no brow shape separates from the shadow band. Related to W06 and W05. Place: `template.ts` (brows drop), face image.
- Owner mark: seen (pairs p02, p04, p05).

Owner marks from the S01 round (notes, not a full marking): W03 eyes: seen ("gruselig"); W05: seen as a slight green cast in the face; W01 hard edge: not named by the owner, and softening it was not seen at all (S01 dropped).

### W13 Gaze looks slightly cross-eyed on one player (added after S02b)
- Owner's words: one player "looks as if squinting"; seen in one pair of the S02b round (a close-up). Cause not yet looked at (eye mesh orientation per figure, standard face morph). Owner mark: seen once.

## Ranking (working order: the proposal, accepted by the owner's "mach das"; replaced if marks arrive)

Order by gain over effort, ties to faces (research R4), before any mark:
1. W03 eyes, now first because the owner named them unprompted (S to M, the feature 022 plan exists); then W12 forehead/brow band with W06 and W05 green cast.
2. W11 neck (cause still to be found).
(W01 edge softening: tried as S01, dropped, not seen.)
3. W02 skin surface (M, wide effect on faces).
4. W04 hair (M).
5. W08 clothing and W10 figure against the pitch (M, wide effect at D0 to D2).
6. W06 brows and lashes (S, small).
7. W07 same face and W09 body build: decision for the owner, large effort.

## Open from the start (look resolution-bound)

- Faces at D0 and D1 of the panorama: 6 to 15 px of head in the video, so nothing can be read there; whatever the render shows is invented. No step improves what the video does not contain; W01 to W06 show at D2 and D3 only, and then only for players the viewer is brought close to.
- Chest print, sponsor logos, shirt wear: 5 to 15 px in the video; at most a colour and a darkness match (W08, W10).
- Individual face and build for players without a face image: not supplied by the video; open for a closer or second camera. No AI up-scaling (closed dead end).
- This judgement holds for the Veo panorama only; with another camera the supply per player changes and the measurements need repeating.

## Left open (outside this feature's scope)

- Posture "like a T-rex" in moving shots (arms bent in front of the chest), named by the owner in the S01 round: a pose matter (pose estimation is out of scope here); to be checked against the 027 and 028 body work and raised as its own item.
