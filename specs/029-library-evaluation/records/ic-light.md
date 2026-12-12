# Evaluation record: ic-light

## Candidate

- Source: https://github.com/lllyasviel/IC-Light (text-conditioned relighting; model `iclight_sd15_fc`, foreground-conditioned, SD 1.5 offsets)
- Pinned commit: `bcf3f29ca85be8a4686215f477b546f5030be8b7` (clone at `data/work/eval/ic-light/src`)
- Checkpoints: `iclight_sd15_fc.safetensors` sha256 `a033fbaaa2f3f7859fa6a4477ee63ebbf9c116bf3569d5811856d2807f3468cd` (1.72 GB offsets);
  base `stablediffusionapi/realistic-vision-v51` (the base the repository's demo uses; unet 1.72 GB, fp16)
- Environment: `data/work/eval/ic-light/venv` (Python 3.12, `torch 2.11.0+cu128`, diffusers 0.43, transformers, scikit-image)
- Script (git-ignored): `data/work/eval/ic-light/run_iclight.py`, adapted from the repository's `gradio_demo.py` (8-channel `conv_in` hook, offsets added to
  the base weights, DPM-Solver++ SDE Karras, guidance 2.0, 20 steps, seed 0). Torso input data from `data/work/eval/marigold-iid/export_torso.py`.

## Question

Own components: `tools/light_estimate.py` (estimates the light of a scene from the video) and `tools/light_grade.py` (grades the render towards the
video). Deciding measure (register, class I, fidelity colour measure): colour error after relighting. For a relighter to be useful for our
purpose the kit colour must survive a relight to a neutral (the scene's own) light: kit colour of the output against the video.

## Method

- Inputs: 12 far-player crops from scene 705 (3 per player: own-6, own-9, opponent-7, opponent-66, every 4th of the torso set), whole crop
  resized to height 640 (Lanczos), width rounded to a multiple of 64. Two prompts: `neutral` ("soft overcast daylight, even diffuse light",
  matching the own estimate for the other scene: overcast, no sun) and `left` ("sunlight from the left side"), each with "best quality".
- Reduced setup, stated plainly: no background removal. The repository's demo cuts the foreground (RMBG-1.4, which has a non-commercial
  licence) and the `fc` model expects a foreground on a neutral background. I fed the whole crop; our own masks were not wired in.
  The result below is therefore the as-run setup and not the best case for IC-Light. No high-resolution second pass.
- Measure: median CIEDE2000 colour of the torso surface samples (the sampled `uv` positions of the torso, same as the kit measure) of the relit
  output against the same samples of the input crop. A neutral relight of a scene that already has the neutral light should keep this
  near zero. 4 of the 12 inputs have no torso samples (all 3 of own-9, and one frame of opponent-66; cause not checked) and
  were excluded from the measure: 8 valid crops, 16 outputs.
- Visual review of a side-by-side sheet (`data/work/eval/ic-light/sheet.png`).

## Results

| Measure (8 torso crops, 2 prompts) | neutral | left |
|---|---|---|
| median CIEDE2000, relit torso against video torso | 28.7 | 30.7 |
| mean (range) | 29.8 (16.7 to 52.4) | 32.7 (11.1 to 62.6) |
| median lightness change (relit minus video, L*) | -8.2 | -1.7 |

- Visual: the model repaints the whole crop, not only the light. In the neutral relight of the green-shirt players the kit turns pale grey or
  white and the pitch turns into floor or road; in the "left" relight the scene becomes a dark room with orange rim light. Numbers on
  shirts are partly kept (a "7" stays readable). This is invented content: another scene, not the same scene
  under another light.
- Cost: 24 outputs in 69 s (20 steps, 640 px high, 8 GB card, shared); peak GPU memory 2,737 MiB allocated, 3,676 MiB reserved. All 24 outputs were produced; 16 enter the measure.
- Noise: far below the effect. The measure has not been compared with a spread between seeds (one seed).

## Migration cost

Would be a new stage before `tools/light_grade.py`: a 1.7 GB offset file plus a 1.7 GB base model, CUDA, per-player matting (own masks exist in the
pipeline, the cut-out and neutral background would have to be wired in; not done here), and a reduction of the repaint (the relit crop would have
to be used only as a colour-neutral light reference, which is what `tools/light_estimate.py` already gives from the video).

## Decision

KEEP OWN: relit torso colour is 28.7 (neutral) and 30.7 (left) CIEDE2000 away from the video torso (0 would be a faithful grade),
and the kit colour itself changes (green to grey in the viewed outputs), so the output cannot be used as a light-corrected kit colour.
Caveat: run without foreground cut-out as the demo prescribes; a masked run was not done and could be less destructive, but the model's
generative prior would still repaint the person (invented detail counted against it, class I). Reopen only with a masked run on our masks.

## Licence

Repository: Apache-2.0 (the README notes RMBG-1.4 for background removal is non-commercial and was not used). `iclight_sd15_fc`: no licence
stated on the weights page I looked at; the register records the weights licence as inconsistent (v2 non-commercial). Base model Realistic
Vision 5.1: CreativeML OpenRAIL-M (use restrictions, commercial use allowed with them). Cost or action: ask the author for a statement on the
weights, price unknown. Not a reason for the decision above.
