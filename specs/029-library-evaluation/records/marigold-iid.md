# Evaluation record: marigold-iid

## Candidate

- Source: https://huggingface.co/prs-eth/marigold-iid-lighting-v1-1 (Marigold intrinsic image decomposition, lighting model v1-1; diffusers
  `MarigoldIntrinsicsPipeline`; targets albedo, shading, residual)
- Version: HF revision `08c3930bb641abf786ba44ce92547507ebefbc16` at download (fp16 unet 1.73 GB, vae, text encoder); diffusers 0.43
- Environment: `data/work/eval/marigold-iid/venv` (Python 3.12, `torch 2.11.0+cu128`, diffusers 0.43, transformers 5.27, scikit-image)
- Scripts (git-ignored): `data/work/eval/marigold-iid/export_torso.py` (64 far crops with the torso surface positions), `run_marigold.py`

## Question

Own component: `tools/light_grade.py` (grade from the video colours). Deciding measure (register, class I, fidelity colour measure): colour
error and kit-colour stability. If albedo is the light-free kit colour, then the albedo of the same player's torso should be steadier from
frame to frame than the raw video colour (which changes with light and pose) and should not move away from the video colour.

## Method

- Inputs: crops from scene 705 (4 players, 16 frames each, evenly spread over the player's observed frames), upscaled 4x (bicubic), 4 denoising steps, ensemble 1,
  processing resolution as input, fp16 on the card.
- Per frame: median CIELAB colour of the torso surface samples of the raw crop and of the predicted albedo. Frames with fewer than 15 torso samples
  are skipped (own-9 has no torso samples in 14 of 16 frames, cause not checked, so only 2 frames remain; the player is excluded from the reading).
- Measures per player: spread = mean CIEDE2000 of the per-frame colour to the player's median colour (raw and albedo), and bias = CIEDE2000
  between the median albedo colour and the median raw colour.
- This measure was not run through `tools/fidelity_measure.py` on a rendering (no albedo texture was put on an avatar and rendered); it is the
  colour stability and bias on the video itself, the quantity a light-free kit colour would have to improve.

## Results

| Player | frames | raw spread | albedo spread | albedo against raw median |
|---|---|---|---|---|
| own-6 | 16 | 3.56 | 5.87 | 14.3 |
| opponent-7 | 15 | 9.95 | 17.55 | 10.3 |
| opponent-66 | 15 | 8.46 | 12.37 | 5.7 |
| own-9 | 2 | 3.25 | 2.79 | 11.3 (not meaningful, 2 frames) |

- The albedo of the same player is less steady than the raw colour on all three players with enough frames (1.5 to 1.8 times the spread), and
  its median colour is 5.7 to 14.3 CIEDE2000 from the raw colour (own red kit: lighter, L* 29.6 to 45.3 and more chroma). The albedo is a
  different colour; it would have to be re-lit and recalibrated before use, which is what the own grade does from the video.
- Visual (first frames, `data/work/eval/marigold-iid/out/*_albedo.png`): the albedo output looks plausible (shading removed, colour kept), no
  invented marks. The numbers, not the picture, decide here.
- Cost: 48 images in 34 s (4 steps, 4x upscaled crops); peak GPU memory 3,013 MiB allocated, 4,088 MiB reserved.

## Migration cost

A new stage before kit colour measurement: a 1.7 GB diffusers pipeline, CUDA, a 4x upscale per crop, and a calibration of albedo to the video
(own bias 6 to 14 levels). Plus the own `light_grade` would still be needed to return the light. Not worth it without a gain.

## Decision

KEEP OWN: albedo spread is 5.9, 17.6 and 12.4 against raw spread 3.6, 10.0 and 8.5 (own-6, opponent-7, opponent-66; less steady, not steadier)
and the albedo colour sits 5.7 to 14.3 CIEDE2000 away from the video colour, so it does not improve kit colour stability or error on far crops.
Limits: one scene (705), 16 crops per player and 3 players that qualify, one seed, 4 steps, no ensemble (ensemble would cut noise: not tried).

## Licence

Weights: CreativeML Open RAIL++-M (HF model card), use restrictions apply, commercial use allowed. Code (Marigold repository and diffusers): Apache-2.0. No
action needed for commercial use beyond carrying the use restrictions. Not a reason for the decision above.
