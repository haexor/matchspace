# Evaluation record: supir

## Candidate

- Source: https://github.com/Fanghua-Yu/SUPIR (generative image restoration: SDXL base plus a degradation-robust adaptor, optional LLaVA
  captioning)
- Pinned commit / version: not pinned. The candidate was not installed (see Decision), so no commit, no checkpoint hash and no environment
  exist for it.
- Checkpoints the upstream README lists as required: SUPIR-v0Q and SUPIR-v0F, SDXL base 1.0 (0.9 VAE), CLIP ViT-L/14, CLIP ViT-bigG-14, and
  for captions LLaVA CLIP ViT-L/14-336 plus LLaVA v1.5 13B. Sizes are not stated on the README page.
- Environment: none created.

## Question

Own component: far-crop face and body texture path (`tools/face_*.py` results). Deciding measure (register, class I): judge score and invented
detail on far crops against the present path. Faces of minors must stay strictly local, so any measurement would have run on this machine only.

## Method

Not run. What was checked, and only this:

- The upstream README (read 2026-12-12) gives one reduced-memory configuration (`--loading_half_params --use_tile_vae --load_8bit_llava`) and
  states its cost as "12G for Diffusion, 16G for LLaVA". No lower figure is given. The README names Python 3.8 as its environment.
- The group-B card has 8 GB. The paid judge and any paid service are excluded (no spend).
- The download set above is several tens of GB (SDXL, two CLIP encoders, SUPIR weights, and for captions a 13B LLaVA); it was not downloaded
  (the size is my reading of the README list, not a measured figure).
- No SUPIR job was queued, and no GPU memory figure for SUPIR was measured by me. Whether a heavily modified setup (offloading, 8-bit,
  tiled VAE, no captioner) would fit 8 GB was not tested.

## Results

No measurement. Related measured evidence from this evaluation, which is not a SUPIR result: on far face crops a generative restorer
(CodeFormer) made the identity measure fall to chance (same-scene AUC 0.49 against 0.59 for bicubic) and moved the output about 10 dB away
from the patch (see `codeformer.md`). SUPIR is also a generative prior (SDXL) and would be expected to behave similarly, but that is an
expectation, not a measurement.

## Migration cost

Would add roughly an SDXL-class model set (tens of GB), a Python 3.8-era environment, and GPU memory above what the 8 GB card is documented
to handle. Not estimated further.

## Decision

NOT RUNNABLE (not attempted): the upstream README's lowest documented memory figure is 12 GB for the diffusion part alone (16 GB more for the
captioner), against the 8 GB card here; I did not run it, so this is the upstream statement and not a measurement. Nothing is claimed about
SUPIR's quality. Reopen if a card with at least 16 GB is available (group C) and only for non-face crops, or if the owner wants an explicit
tiled/offloaded attempt on 8 GB; for faces of minors it would have to stay local either way.

## Licence

Upstream states a "Non-Commercial Use Only Declaration" (README); the LICENSE file type was not inspected. Cost or action for a usable licence:
author agreement, price unknown. Not a reason for the decision above (licence is not a filter).
