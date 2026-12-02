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

2026-12-02, demo scene, viewer of main plus the readout (no rendering change), 2560 × 1600 (native panel), headed Chromium 1248
(Playwright 1.64.1), no vsync, 1 warm-up window dropped, median of 4 windows of 5 s per run, median of 3 runs:

| Level | Intel UHD 770 (default GPU of the browser) | NVIDIA RTX A2000 8 GB Laptop (PRIME offload via XWayland) |
|---|---|---|
| low | 29.0 ms | 6.1 ms |
| standard | 77.5 ms | 13.9 ms |
| high | 122.0 ms | 19.5 ms |

- Runs agree within ±3 % (Intel high ±5 %).
- The browser lands on the Intel GPU by default (also the system Chromium). The NVIDIA GPU needs PRIME offload and
  `--ozone-platform=x11`.
- With vsync on, the NVIDIA runs sit at the panel's 16.7 ms.
- Target GPU (owner, 2026-12-02): NVIDIA. The browser has to be started on it (PRIME offload). On the Intel GPU the viewer suggests low.
- Owner's own browser (T011): _pending_

## Before (T012)

2026-12-02:
- Build: main 4201da8 (copy of its `web/.output/public`).
- Quality standard, rendered in the devShell (software WebGL). This is the same for before and after, so only the comparison counts.
- Moments, proposed and to be confirmed by the owner: frames 12, 36, 66, 76, 112, 136, 162, 192, 224, 232.
- Close-up players: own-15, own-5, own-1003, own-6.
- 10 moment sheets (both lenses) and 4 close-up sheets under `data/work/look/veo-szene-nah-ki/before/`. They took 12 min.

Render skin, median Lab over the moments (the SC-003 reference):

| Player | L* | a* | b* |
|---|---|---|---|
| own-15 | 27.9 | 13.7 | 23.8 |
| own-5 | 32.7 | 12.1 | 22.0 |
| own-1003 | 45.8 | 10.2 | 17.6 |
| own-6 | 45.8 | 8.5 | 16.6 |

## US1 sky light

2026-12-02, branch `022-sky-light`:

| Gate | Result |
|---|---|
| Frame time NVIDIA, median of 3 | standard 14.2 ms (baseline 13.9), high 20.4 ms (baseline 19.5) |
| Fidelity report against baseline | worse: none. ΔE all 16.85, pitch ΔE 2.79 (main 2.90), skin 21.69 (main 21.44, tolerance 0.90), shirt 11.90, socks 22.07 |
| Skin vs before (SC-003) | ΔE own-15 0.99, own-5 0.94, own-1003 1.19, own-6 1.44 (limit 3); order kept (own-1003 and own-6 were within 0.02 L* before, a swap below 1 L* counts as equal) |
| Sheets | `data/work/look/veo-szene-nah-ki/after-sky/` |

- T020 (environment reflection on boots and shirt fabric): the physical materials reflect the environment at the default strength 1. No
  extra tuning was needed for this story.
- Owner verdict (2026-12-02): "kann ehrlich gesagt keinen großen Unterschied erkennen, aber es ist offenbar auch nicht schlechter geworden".
  Accepted as the groundwork for the following stories. The owner's screenshot shows two players interpenetrating (head in shoulder);
  that is position and motion, out of scope here, and becomes feature 023 after the rendering stories.

## US2 skin

2026-12-03, branch `022-skin-light` (on top of `022-sky-light`):

| Gate | Result |
|---|---|
| Frame time NVIDIA, median of 3 | standard 14.4 ms (sky light 14.2), high 19.9 ms (sky light 20.4): within the runs' spread |
| Fidelity report against baseline | worse: none. ΔE all 16.88, pitch ΔE 2.79, skin 21.82 (change +0.66, tolerance 0.90), shirt 11.89, socks 22.07 |
| Skin vs before (SC-003) | ΔE own-15 1.02, own-5 1.36, own-1003 1.26, own-6 1.51 (limit 3); order kept |
| Sheets | `data/work/look/veo-szene-nah-ki/after-skin/` |

- Player page, side view (studio light): the difference map changes exactly face, neck, ears and hands; the shadow side at neck and jaw
  gets softer and warmer. From the front hardly any difference.
- Owner verdict (2026-12-02): the effect is subtle, like the sky light, because both only change the direct sun light and the scene is
  overcast. Submit it as the groundwork (it costs nothing and pays off in sunny scenes); the camera look (US4) moves before hair and eyes.

## US3 hair and eyes

_pending_

## US4 camera look

_pending_

## US5 soft shadows

_pending_
