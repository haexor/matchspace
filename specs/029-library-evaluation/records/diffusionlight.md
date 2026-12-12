# Evaluation record: diffusionlight

## Candidate

- Source: https://github.com/DiffusionLight/DiffusionLight (light estimation by inpainting a chrome ball into the image with SDXL and a LoRA, exposure bracketing by
  prompt interpolation)
- Pinned commit: `7130ec43739d6c9fe1e70cf5f0389b8f72f5ddbc` (clone at `data/work/eval/diffusionlight/src`)
- Checkpoints: LoRA `pytorch_lora_weights.safetensors` sha256 `6bf601e30c08ce4f1eea6e09e1780bd8ba2588986eaee8379672350707dcddaa` (23 MB; HF repo
  `DiffusionLight/DiffusionLight`, revision `bda34823e932601b3eb9aff0276f00925cdeea46` at download); SDXL base 1.0 (`stabilityai/stable-diffusion-xl-base-1.0`, fp16)
  unet sha256 `83e012a805b84c7ca28e5646747c90a243c65c8ba4f070e2d7ddc9d74661e139`
- Environment: `data/work/eval/diffusionlight/venv` (Python 3.12, `torch 2.11.0+cu128`, diffusers 0.43)
- Scripts (git-ignored): `data/work/eval/diffusionlight/make_input.py` (one 1024 px frame), `run_dl.py`. The LoRA is saved in an old key format
  (`unet.unet.<module>.lora.down/up.weight`) and is converted to `lora_A/lora_B` names in `run_dl.py` before loading.

## Question

Own component: `tools/light_estimate.py` (sun direction, softness and sky share from the players' shadows; `sun: null` and "overcast" when no shadows are found) and
`tools/light_grade.py`. Deciding measure (register, class I, fidelity colour measure): light estimate error against the own estimate.

## Method

- One scene: `nah` (scene `veo-szene-nah-ki`, the only scene in the repo whose metadata carries a light estimate). Frame 100 of the clip, lens 0, a 1024 x 1024 crop
  around the pitch (`make_input.py`).
- Reduced recipe, stated plainly: single pass, no depth ControlNet, 3 seeds, 25 steps, guidance 5, LoRA scale 0.75, ball radius 128 px (256 px diameter) in the
  frame centre, EV 0 and EV -5 by interpolating the prompt embeddings (the repository's exposure bracket uses more exposures and its default is 2 iterations of 30 balls
  with a ControlNet and a final HDR merge). Median over the 3 balls per exposure.
- Measures from the median balls: mean ball colour (EV 0), peak-to-mean luminance (99.5th percentile over mean, a dominant light source gives a high value), saturated share
  (pixels above 250), and the same at EV -5 (a sun stays saturated or bright at EV -5). Visual review of the balls (`data/work/eval/diffusionlight/sheet_ball.png`).
- Own estimate for the same scene: overcast, no shadows, `sun: null`, ambient colour [1, 1, 1] (a default, not a measurement), contrast 0.5636, pitch colour difference
  after normalisation 2.63 CIEDE2000 (threshold `PITCH_DE` 3.0: no grade fitted).

## Results

| Measure (median of 3 balls) | EV 0 | EV -5 |
|---|---|---|
| mean colour R, G, B (of 255) | 120.5, 123.9, 121.4 | 31.4, 34.3, 38.6 |
| peak over mean luminance | 2.06 | 4.22 |
| saturated share | 0.86 % | 0 % |

- Reading: no dominant light. At EV 0 under 1 % of the ball is saturated and the brightest part is about twice the mean; at EV -5 nothing is saturated. A sun would stay
  bright at EV -5. This agrees with the own estimate (overcast, `sun: null`). The ball colour is near neutral (R/G 0.97, B/G 0.98), which agrees with the own white ambient.
- Visual: the balls are plausible chrome balls reflecting a cloudy sky with blue gaps, the tree line and the stand, and the paved area below; the three seeds differ in detail but not
  in the overall light. The EV -5 ball is dark with a faint cloud structure and no bright spot.
- What this measure cannot say: there is no ground truth for the light, so there is no error number. The own estimate already satisfies the only existing target (pitch colour difference
  2.63 against the threshold 3.0), and this method gives agreement, not a better estimate. The ball would add an environment map (sky colour and structure), which the own estimator
  does not produce, but nothing in this evaluation shows a benefit for the render.
- Cost: 150 s for the 6 balls (25 steps, SDXL, 1024 px, shared card); peak GPU memory 7,535 MiB allocated and 7,684 MiB reserved: only just fits the 8 GB card with model offload (three earlier
  attempts with other model placements ran out of memory), so it needs the card nearly free. One scene only.

## Migration cost

Adds an SDXL (about 7 GB fp16) pipeline with a LoRA, about 7.5 GB of GPU memory and 25 s per ball (the full recipe: 2 iterations of 30 balls, ControlNet; not timed), CUDA in a CPU stage, and an
environment-map consumer in the viewer (the viewer takes a sun and an ambient colour today). The own estimator (`tools/light_estimate.py`, 291 lines) needs no card.

## Decision

KEEP OWN: on the one scene with an own estimate, DiffusionLight's balls say what the own estimate says (no dominant light: 0.86 % saturated at EV 0, 0 % at EV -5, peak-to-mean luminance
2.06; neutral colour), so there is no measurable gain on the existing target (pitch colour difference 2.63, below the 3.0 grade threshold) for 7.5 GB of card and 25 s per ball. Limits: reduced
recipe (single pass, no ControlNet), one scene that is overcast (the hard case, a sunny scene with shadows, was not tested), no ground-truth light.

## Licence

DiffusionLight code and LoRA: MIT (repository and HF model card). SDXL base 1.0 weights: CreativeML OpenRAIL++-M (use restrictions, commercial use allowed). No action needed beyond carrying
the use restrictions. Not a reason for the decision above.
