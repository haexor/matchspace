# Data Model: Practice Scenes from Broadcast Footage (032)

All files live in the git-ignored `data/work/broadcast/<match>/` (work) and `web/data/<scene>/` (viewer); none is committed. Formats are in [contracts/](contracts/).

## Shot list (`shots.json`, per video)

| Field | Meaning |
|---|---|
| `video` | path of the video, relative to the repository |
| `fps`, `frames`, `size` | read from the file |
| `shots[]` | `start`, `end` (frame, end exclusive), `startS`, `endS` (seconds), `kind` (`main`, `closeup`, `replay`, `other`), `cut` (`hard` or `soft` at its start), `green`, `personPx` (median height) |

Rules: shots cover the video without gap or overlap; a scene (below) lies inside one shot of kind `main`.

## Scene definition (`scenes.json`, per video)

`name` (viewer folder, e.g. `broadcast-den-nor-51`), `start`, `end` (frames inside one main shot), `shot` (index). State: *defined* → *camera located* → *built* → *looks* → *measured*.

## Broadcast camera (`camera.json`, per scene)

The existing camera format (`veo_camera.load`), with:

| Field | Meaning |
|---|---|
| `kind` | `"broadcast"` (absent = Veo panorama) |
| `pitch` | `length`, `width`, `assumed` (true when 105 × 68 was used) |
| `position` | camera centre in pitch metres, one per shot |
| `lensSize` | `[1280, 720]` |
| `frames[]` | per frame of the scene clip: `R` (world → camera, 3 × 3), `K` (fx, fy, cx, cy), `dist` (k1, 0…), `inferred` (true when carried over from image motion), `fitPx` (median distance of the projected lines to the line mask) |
| `firstFrame` | video frame of `frames[0]` in the whole highlight video |

Validation: every scene frame has an entry; `position` equal for all lenses; focal length changes by at most 8 % between neighbouring frames (otherwise the frame is refitted or marked inferred).

## Detections (`det.json`)

Unchanged format; `kind: "broadcast"` for a broadcast clip, whose frame entries carry the one lens `main` (Veo: `left`/`right`). `lensSize` is the whole frame.

## Graphics mask (`overlay.png`, per shot)

Grey image of the video size: 255 = graphics (static while the camera moves), used to drop detections and line pixels.

## Close-up sighting (`closeups.json`, per video)

`items[]`: `id` (`<shot>-<person>`), `shot`, `kind`, `frames` (first and last sampled frame), `box` (largest), `sightings` (sampled frames), `face` (box, `frontal` score 0–1, `widthPx`, `frame`, `landmarks`, `crop`), `back` (box, `frame`, `crop`), `number`, `numberConf`, `name`, `nameConf` (weight share of the winning reading; empty below one half), `shirtLab`, `team` and `teamDistance` (nearest colour cluster of the scene), `crop` (`face`/`back`: local files in `<OUT>-crops/`). A number counts only where TrOCR and the digit network agree. Links: `links[]` with `scene`, `player` (scene entity id), `items`, `confidence`, `confirmed` (owner).

## Scene player (existing `meta.json` entities)

Existing fields (`id`, `team`, `role`, `number`, `kit`, `looks`) plus `looks.face.source`: `"closeup-ai"`, `"closeup-video"` or `"standard"`, and `inferred` spans as today (`filled`).

## Camera path (`web/data/<scene>/camera-path.bin` + `meta.cameraPath`)

`meta.cameraPath = {file, frames, fps, format: "pos3-quat4-fovy1-f32"}`; per scene frame 8 float32: position x, y, z (viewer world), quaternion x, y, z, w, vertical field of view in degrees.

## Scene report (`web/data/<scene>/fidelity/report.json`, existing)

Adds `camera.fitPxMedian`, `camera.fitPxMax`, `camera.inferredShare`; existing coverage, overlap and colour measures; `compare` with the same measures of the best panorama scene.
