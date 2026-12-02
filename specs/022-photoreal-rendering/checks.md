# Checks: Photorealistic Rendering

Numbers only. Pictures stay under `data/work/look/` (git-ignored, they show minors).

## Graphify outcome (T001, 2026-12-02)

Graph `graphify-out/2026-12-02/graph.json`, 6336 nodes, searched for each planned name:

| Planned | Existing candidates | Decision |
|---|---|---|
| sky-light.ts | `sky_colour()` (Python: the backdrop's sky colour, an input) | new module; reads `meta.pitch.backdrop.sky` |
| skin-light.ts | none | new module |
| hair-shading.ts | none | new module |
| eye-shading.ts | `eyeMaterial()` in `template.ts` | new module for the shader parts, called from `eyeMaterial()` (extended, not replaced) |
| camera-look.ts, motion-blur.ts, soft-shadows.ts | none | new modules |
| gpu-name.ts, `meter=1` readout | `createFrameMeter()`, `read_frame_time()` | extend: the readout reads the meter's `data-frame-ms`; `read_frame_time()` also returns the GPU string |
| `camera_look.py`, `look_compare.py`, `CameraLookPanel.vue` | none | new |

## Frame-time baseline (T010, T011)

_pending_

## Before (T012)

_pending_

## US1 sky light

_pending_

## US2 skin

_pending_

## US3 hair and eyes

_pending_

## US4 camera look

_pending_

## US5 soft shadows

_pending_
