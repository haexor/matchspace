# Data Model: Photorealistic, measurable reconstruction of the videos

All files below live in the git-ignored scene folder `web/data/<scene>/` (footage and derived images of minors stay local). Paths stored
inside them are repository-relative. File formats in detail: [contracts/files.md](contracts/files.md).

## Moment

A scene frame at which render and video are compared.

| Field | Meaning |
|---|---|
| `frame` | scene frame (0 … frames − 1) |
| `videoFrame` | raw frame of the clip used by the scene: `round(frame · videoFps / sceneFps)` |
| `twinFrame` | the other neighbouring raw frame (33 ms away), used for the noise floor (research R5) |
| `time` | scene seconds |

- Default set: 10 frames spread evenly (`fidelity/moments.json`, editable by the owner); `--every N` adds every N-th frame.
- Validation: frames inside the scene, unique, sorted; the twin exists in the clip.

## Comparison view (camera of a moment)

Derived from the scene's calibration (`camera.json`) and the comparison regions (`scene_reference.regions`, one per lens that shows the scene): lens, region box in lens pixels,
and the pinhole render camera (position, orientation, off-axis frustum, render size) plus the remap table region pixel → render pixel.
Static for a match (the panorama does not move); recomputed per run, not stored except as the `camera` fingerprint and the self-check
result (`cameraCheck.lineMedianPx`) in the report.

## Player measurement (per moment and player)

| Field | Type | Meaning |
|---|---|---|
| `id` | string | entity id |
| `status` | `measured` \| `notMeasurable` | |
| `reason` | null \| `cutOff` \| `occluded` \| `noMask` \| `noPose` \| `camera` | why not measurable |
| `uncertain`, `numberUnread` | bool | identity flags (research R4) |
| `positionM` | number | ground distance of the two base points (m) |
| `acrossM`, `alongM` | number | the same split across / along the viewing ray (signed, m) |
| `centroidPx` | [dx, dy] | image offset of the silhouette centroids (information) |
| `iou` | 0..1 | outline overlap |
| `deltaE` | `{ shirt, shorts, socks, skin, hair }` | ΔE00 per region; a region missing or `null` = not measurable (`small`) |
| `crop` | path | `crops/<frame>/<id>.png` |

Invariant: a `notMeasurable` entry has no measures and never enters a mean.

## Ball and pitch measurement (per moment)

- `ball`: `{ status, reason, errorPx, errorM }`; `reason` `notDetected` when the detector has no ball in that video frame.
- `pitch`: `{ deltaE, contrastRatio, stripeCorrelation }` over pitch pixels outside all masks and rendered figures.
- `shadows`: `{ azimuthDeg, lengthRatio }` difference of render and video shadows, or `null` (no shadow in either).

## Fidelity report (per scene and run)

- Header: `version`, `scene`, `inputs` (fingerprints of scene files, camera, clip, detections, YOLO model, viewer build, code version),
  `settings` (moments, smoothing σ, quality level, render scale, shift for trials).
- `cameraCheck`: rendered pitch lines against the video's lines (median px); a run above 1.5 px stops.
- `noiseFloor` and `tolerances`: per measure (and per colour region) the floor, the per-item tolerance and the tolerance of the mean
  (research R5).
- `summary`: per measure `{ mean, median, n }`, colour per region and overall, ball, pitch, shadows, `score` (0-100), counts measured /
  not measurable / uncertain, the origin shares of the scene (from `looks.origin`).
- `moments`: list of moment entries with players, ball, pitch, shadows, `region` (side-by-side image path of the first region) and
  `regions` (one per lens region). Each player comes from the region that measures them; the pitch is the mean of the regions.
- `notMeasurable`: flat list `{ frame, id, reason }`.
- `comparison`: `{ against: "previous" | "baseline", file, change: { <measure>: delta }, worse: [{ measure, change, tolerance }],
  largestDrop: { frame, id, measure, change } }`; absent on the first run.
- `run`: start time, seconds, renderer string (ignored when two reports are compared for repeatability).
- Lifecycle: `report.json` is replaced on every run; the previous one moves to `history/<stamp>.json`; `baseline.json` is written only
  with `--set-baseline` and never overwritten without `--set-baseline --force`. Trial runs (`--shift`) write to `fidelity/trial/` and
  never touch report, history or baseline.

## Light estimate (`meta.light`)

| Field | Meaning |
|---|---|
| `source` | `measured` \| `default` |
| `sun` | `{ azimuthDeg, elevationDeg, spreadDeg, samples }` in pitch coordinates (azimuth from +x towards +y), or `null` when overcast |
| `ambient` | `{ colour: [r, g, b], share }`: sky light colour (linear) and its share of the ground irradiance (from shadow contrast) |
| `sunColour` | `[r, g, b]` linear |
| `softness` | `{ penumbraM, contrast }` |
| `grade` | `{ matrix: 3 × 3, offset: [3] }` or `null` (not needed, or not applied): the viewer applies it to the whole picture |
| `gradeCandidate` | the fitted grade kept for the owner's decision (`light_estimate.py --fit-grade`; `--apply-grade` copies it to `grade`) |
| `evidence` | `{ playerShadows, goalShadow, frames }` |
| `reason` | text when `source` is `default` (for example "no shadows found: overcast") |

Validation: azimuth in [0, 360), elevation in (0, 90); shares in [0, 1]; the viewer falls back to today's lighting for a missing or invalid
block and reports it as default.

## Body build additions (`entities[].build`, `entities[].figure`)

- `build.girth`: factor against the median of all players (1 = average), `build.girthClass`: `slim | average | broad`,
  `build.girthFrames`: `{ front, side }` counts. Existing `shoulder`, `hip`, `thigh`, `shank`, `torso`, `upperArm`, `foreArm` unchanged.
- `figure`: preset id of the player's class (`youth-14-male-slim`, …), overriding `teams.<team>.figure`; absent = team preset.
- Presets: `tools/template_presets.json` gains the two classes per default preset (MakeHuman `weight` / `muscle` macros); built with
  `tools/template_build.py` as today.

## Number print per team (`looks.kit.teams.<team>.number`)

`{ colour: "#rrggbb", centre: 0.46, height: 0.34, frames: 61, source: "video" }`: centre and height as shares of the sheet's back box
(the units `looks.js kitFor` uses today), measured by `tools/team_text.py --number`. Missing → today's constants, origin default.

## Video face (`looks.faceVideo.<player>`)

`{ skin: [r, g, b], shape: 0.82, hairline: 0.31, frames: 14, source: "video" | "default", reason }`: skin as seen (RGB 0..255),
shape = head width/height, hairline = share of the head height from the crown. Values whose split halves disagree are `null`.

## Attribute origin (`looks.origin`)

```json
{
  "version": 1,
  "players": {
    "own-6": {
      "height": { "origin": "measured", "source": "joints" },
      "skin": { "origin": "measured", "source": "video-calibration" },
      "faceDetail": { "origin": "image-ai", "source": "ai-front" },
      "lettering": { "origin": "default", "source": "unreadable" }
    }
  },
  "scene": { "light": { "origin": "measured", "source": "player-shadows" }, "pitch": { "origin": "measured", "source": "aerial-median" } }
}
```

- Attributes per player (fixed list, `tools/provenance.py ATTRIBUTES` = `web/app/lib/scene/provenance.ts ATTRIBUTES`): `height`,
  `proportions`, `girth`, `hairStyle`, `hairColour`, `skin`, `shirt`, `shorts`, `socks`, `sleeves`, `baseLayer`, `gloves`, `boots`,
  `number`, `numberPrint`, `lettering`, `faceSkin`, `faceShape`, `hairline`, `faceDetail`. Scene attributes: `light`, `pitch`.
- `origin` is one of three values; `source` is a short English token naming the producer (`joints`, `video-mask`, `video-texture`,
  `video-calibration`, `ai-back`, `ai-front`, `kit-sheet`, `team-stack`, `template`, `unreadable`, …).
- A visible attribute without an entry counts as `default` with source `unrecorded`, and the squad page lists it so (never silently
  "measured").
- Scene summary: shares of the three origins over all (player, attribute) pairs plus the scene attributes; computed in the viewer from
  this block, so it adds up to 100 % by construction (SC-006).

## State of the new and changed pages (URL)

- `/fidelity?match=<scene>&moment=<frame>&player=<id>&run=latest|baseline|<stamp>`
- `/squad?…&face=ai|video&origins=1`, `/player?…&face=ai|video`, `/?…&face=ai|video`
- `quality=high|standard|low` on every 3D page (`fx=0` = `low`, `fx=1` = `high` for old links)
- `/?…&fidelity=1`: page hook for the report tool (no visible change)
