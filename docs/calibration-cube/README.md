# Calibration cube

A box of known colours at the side of the pitch, so the video's exposure, colour cast and light can be measured in every game instead of
guessed. It is the reference for skin tones (`tools/skin_video.py`) and later for every colour taken from the video (kits, dirt, pitch).

## Why

The video alone tells reliably how light one player's skin is compared with another's (same camera, same light), but not how light it is
in absolute terms:

- the video is underexposed and has a colour cast (cyan-green in the demo scene); colours taken straight from it make skin olive or green;
- faces are 12–20 px wide close to the camera; hair, shade under the forehead and background mix in;
- kits and pitch lines differ from pitch to pitch and from game to game (white shorts here, red there; fresh or worn paint).

Until the cube exists, `tools/skin_video.py` can measure the face against the turf of a pitch (artificial turf keeps its colour) and
takes the level from the owner's judgement of a few players on that pitch. Pass that pitch-specific level with `--level`; without it,
the tool keeps the image-AI skin. The cube replaces the judgement with a measurement.

## Build

| What | Proposal | Why |
|---|---|---|
| Shape | cube or box, 50–60 cm edge | the top lies flat like the pitch, the sides stand like faces and bodies: the light on vertical surfaces is measured, sun or overcast |
| Patch size | at least 25–30 cm per patch | close to the camera the video has about 100 px per metre; a patch needs 25 px or more to be measured without its edges |
| Patches (sides) | white, middle grey, black; light, medium and dark skin | grey scale for exposure and contrast, skin patches as a direct comparison for faces |
| Patch (top) | middle grey | light on horizontal surfaces against vertical ones |
| Surface | matte paint or matte print, no gloss, no fabric with a sheen | a glossy patch mirrors the sky |
| Material | foam or a light plastic box, no sharp edges | nobody gets hurt running into it |
| Marking | a small pattern in one corner (e.g. a printed marker) | the software can find and check it in the picture |

Colours: neutral greys of known reflectance (e.g. paint mixed to Munsell N9.5, N5, N2 or printed from a colour-managed file) and three
skin patches like those of a standard colour chart ("light skin", "dark skin"). The exact colours do not have to be standard: they are
measured once.

## Measure once

Photograph the cube in daylight together with a small reference colour chart (a commercial colour checker card) from about 1 m, the chart
next to each side. The chart's known values give the cube's true colours (Lab per patch); they are stored with the software, not per
game. Repeat when the cube is repainted or after a season outdoors (UV fades colours).

## Set up in every game

- Fixed place: on the camera side at the halfway line, 2–3 m behind the touchline, a side facing the camera. The camera calibration
  then knows where to look; the cube stays outside the playing area.
- Not in the shadow of the camera mast, a stand or a fence.
- It stays for the whole game: changing light (clouds, evening) is measured over time.
- Away games: take it along. Without the cube, use turf only with a level measured for that pitch. If no suitable pitch-specific
  level is available, keep the image-AI skin; do not apply the stored home-pitch level to a different pitch.

## Face correction

A face is not a flat patch: forehead and hair shade it, the camera looks down on it. Measure the correction in a training session:
have a few players stand next to the cube close to the camera for a few seconds; their faces against the cube's skin patches give the
correction, stored with the cube's colours. It is valid only for similar lighting and viewing pose; changing sun direction, shade, or
camera angle can change the bias. For recordings without the cube, treat this correction as an estimate and keep the image-AI skin when
the lighting or pose differs materially from the calibration session.

## Home pitch

Once the cube has stood on the home pitch, the turf's luminance is known against the cube. Old home games can then be measured against
the turf with that pitch-specific value instead of the owner's judgement (`tools/skin_video.py --level PITCH_LEVEL`). Artificial turf keeps its colour for years;
measure again when the turf is replaced.
