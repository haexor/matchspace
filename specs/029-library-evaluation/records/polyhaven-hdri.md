# Evaluation record: polyhaven-hdri

## Candidate

- Source: https://polyhaven.com/hdris (API https://api.polyhaven.com), two 2k Radiance `.hdr` files: `autumn_hockey` (Greg Zaal, 7,286,880 bytes,
  https://dl.polyhaven.com/file/ph-assets/HDRIs/hdr/2k/autumn_hockey_2k.hdr) and `belfast_open_field` (6,496,680 bytes,
  https://dl.polyhaven.com/file/ph-assets/HDRIs/hdr/2k/belfast_open_field_2k.hdr); both overcast outdoor skies.
- Pinned version: the files as downloaded on 2026-12-11 (stored with their source URLs in `data/work/eval/polyhaven-hdri/`), three 0.187.0.
- Environment: throwaway worktree (branch `029-eval-web`, deleted afterwards), software WebGL (Mesa), no graphics card used.

## Question

Own component: the procedural sky and environment lighting (`web/app/lib/scene/sky-light.ts`, `lighting.ts`). Deciding measure (register, group R):
match to the video lighting, judged with the fidelity colour measure on one scene.

## Method

- `web/app/lib/scene/hdri-eval.ts` (38 lines, evaluation only) loads the HDRI with `RGBELoader`, scales it per colour channel so that a surface
  facing up receives exactly what the procedural sky gives it (this keeps the pitch colours and changes only the shape of the light on tilted
  and vertical surfaces, such as players), filters it with `PMREMGenerator` and puts it in `scene.environment` in place of the procedural
  environment (12 lines hooked into `lighting.ts`).
- Images: scene `veo-szene-nah-ki` at 3.2 s, same query and pixel comparison as record `three-r187`.
- Fidelity: `tools/fidelity_report.py veo-szene-nah-ki --moments 80 --quality standard` (frame 80, which is 3.2 s; 19 players measured, the
  colour difference in CIE Delta E of shirt, shorts, socks, skin, hair and the pitch against the raw video, `report.json` also gives the item
  and mean tolerances), run on the three-r187 build without HDRI, with `autumn_hockey` and with `belfast_open_field`. One moment, one scene.

## Results

Fidelity colour measure against the video (mean Delta E over measured players, lower is better; "score" 0-100 is the report's own summary,
higher is better; the report's tolerance for a change of a mean is in the last column):

| Measure | procedural sky (own) | `autumn_hockey` | `belfast_open_field` | tolerance of the mean |
|---|---|---|---|---|
| all colours | 17.92 | 13.56 | 16.43 | 1.63 |
| shirt | 12.20 | 9.70 | 10.96 | 1.02 |
| shorts | 24.25 | 15.12 | 22.36 | 3.40 |
| socks | 20.18 | 14.99 | 18.35 | 5.35 |
| skin | 21.30 | 17.85 | 19.55 | 3.39 |
| hair | 10.96 | 10.73 | 10.87 | 2.64 |
| pitch | 2.80 | 2.72 | 2.75 | 0.00 (floor 0.002) |
| score | 26.84 | 28.14 | 27.21 | |

The report flags no measure as worse for `autumn_hockey`; for `belfast_open_field` it compares against the `autumn_hockey` run and flags
all colours, shirt, shorts and pitch as worse than that. Positions and masks are unchanged (same data).

Visual difference against the own look (no HDRI, same build): `autumn_hockey` 56.2 % of pixels identical, 8.7 % changed by more than 8 levels,
5.9 % by more than 24, mean 2.39 of 255 (noise floor 0.09); `belfast_open_field` 64.3 % identical, 4.6 % above 8, 0.17 % above 24, mean 0.68.
Described: the ground is unchanged by construction, the players are darker and shaded more from above with the sky colour on their
shoulders; the video shows darker, less saturated shirts than our render, and `autumn_hockey` moves the figures toward that, `belfast_open_field`
only slightly. Images: `data/work/eval/polyhaven-hdri/side-by-side-video-r187-autumn-belfast.png` (video, own, `autumn_hockey`, `belfast_open_field`,
players of frame 80 enlarged), `side-by-side-r187-autumn-belfast-nah.png` (the three renders at full view), `diff-r187-hdri-autumn-nah.png`,
`diff-r187-hdri-belfast-nah.png`, fidelity reports and crops in `fidelity-*/`.

Judgement: the `autumn_hockey` environment is closer to the lighting of the video on every colour measure of the figures by more than the report's
tolerance (all colours -4.36, shirt -2.50, shorts -9.13; skin -3.44 against 3.39 and socks -5.19 against 5.35 are at the tolerance); the pitch is
not affected. Limits: one scene, one moment, 19 players; the HDRI is scaled to our sky's up-facing level on purpose, so whether an unscaled
HDRI would match better was not tested; the second HDRI is clearly weaker, so the result depends on the choice of image.

## Migration cost

- Files: `sky-light.ts`/`lighting.ts` take an optional environment texture (about 12 lines in `lighting.ts` plus the loader and scaling,
  38 lines here); per scene a choice of HDRI, ideally from the weather of the recording (a small set of overcast, sun and dusk skies).
- Tests: the scaling (`cosineMean`) is covered by `sky-light` tests; the loader has none.
- Assets: one 2k HDR is 6.5-7.3 MB (a 1k version or a PMREM cache would be smaller); no runtime dependency added (`RGBELoader` is in three).

## Decision

ADOPT: with `autumn_hockey` the figures' colour difference to the video falls from 17.92 to 13.56 (score 26.84 to 28.14), beyond the report's
tolerance on all colours, shirt and shorts, with the pitch unchanged, for 38 lines and one asset; adopt as an option per scene (the choice of
image matters: `belfast_open_field` only reaches 16.43), confirm on more scenes and moments before it becomes the default.

## Licence

CC0 1.0 (Poly Haven states on https://polyhaven.com/license that all its HDRIs are CC0; the download has no LICENSE file, and the asset record from the API does not carry a licence field, so the licence page is the source). Free for any use, no attribution required; the author of `autumn_hockey` is Greg Zaal.
