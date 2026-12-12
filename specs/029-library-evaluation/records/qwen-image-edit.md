# Evaluation record: qwen-image-edit

## Candidate

- Source: https://huggingface.co/Qwen/Qwen-Image-Edit-2511 (Qwen-Image-Edit-2511, 20B image editing model; diffusers `QwenImageEditPlusPipeline`)
- What ran locally (the full model does not fit 8 GB): the transformer as 4-bit GGUF `qwen-image-edit-2511-Q4_K_S.gguf` from `unsloth/Qwen-Image-Edit-2511-GGUF`
  (sha256 `0eb6f323ab2bcbfee5cca60d2aad59071401a767895ea585c7cf2c72568dda24`, 12.5 GB), the 4-step distillation LoRA
  `Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors` from `lightx2v/Qwen-Image-Edit-2511-Lightning` (sha256
  `22226e8d05d354bb356627d428809f5afd7819399b077238a2b70a82883a904f`, 850 MB), the base repository's Qwen2.5-VL-7B text encoder (bf16, 17 GB), VAE, scheduler
  and tokenizer (files of the HF snapshot of `Qwen/Qwen-Image-Edit-2511` as downloaded 2026-12-12; the snapshot revision hash was not recorded).
- Environment: `data/work/eval/qwen-image-edit/venv` (Python 3.12, `torch 2.11.0+cu128`, diffusers 0.43.0, transformers 5.27.1, gguf, bitsandbytes 0.51.0); models
  in `data/work/eval/qwen-image-edit/models` (29 GB)
- Script (git-ignored): `data/work/eval/qwen-image-edit/run_local.py`; bench copy `data/work/eval/qwen-image-edit/bench/`; outputs
  `bench/results/<case>/local__qwen-image-edit-2511-q4ks-lightning4.png`

## Question

Own component: `tools/photo_ai.py` (the present winner `openai/gpt-image-2.5-sunburst` via the hosted API) as measured by `tools/photo_ai_bench.py`. Deciding measure
(register, class I): judge score at least equal to the winner at no more than the same cost per game, or at least +10 % at no more than 1.5 times the cost; invented
detail flagged and counts against.

## Method

- Same six cases, prompt files and input crops (768 px height) as `flux2-klein.md`; the same rating rubric and weights (my substitute rating, not the paid judge: it was
  not run and no paid call was made) against the stored judge scores of the earlier bench run (Sunburst 90.3 without owner stars, 92.5 with).
- Memory plan for the 8 GB card: the 12.5 GB GGUF transformer streams block by block between the CPU and the card (`enable_group_offload`, block level, stream),
  the 7B text encoder stays on the CPU (bf16, 17 GB RAM) and makes the prompt embeddings there (image plus prompt), 4 steps, true CFG off, 768 x 1024, seed 0, one seed per
  case. The prompt embeddings are passed to the pipeline; nothing else differs from the pipeline's default editing path.
- This is a reduced variant (4-bit weights, distillation LoRA, 4 steps); the full model, a hosted run, was not measured (see Decision).
- Side-by-side sheets viewed by me (`sheet_a.png`, `sheet_b.png`, `sheet_text.png` in the environment folder); generated faces stay local.

## Results

Qwen-Image-Edit-2511 (Q4_K_S, Lightning 4 steps), my rating:

| Case | number | text | kit colours | likeness | photo | errors | score |
|---|---|---|---|---|---|---|---|
| own-6 back | right | wrong ("SV Bresel", plus an invented second line) | 5 | 2 | 4 | 3 | 64.3 |
| own-15 back | right | wrong ("SV BEASEL", plus a second line) | 5 | 2 | 4 | 3 | 64.3 |
| own-5 back | right | wrong ("SV Berssel", plus a second line) | 5 | 2 | 3 (defocused background) | 3 | 61.6 |
| opponent-7 front | (none) | (none) | 5 | 3 | 4 | 4 | 85.7 |
| opponent-1001 left | (none) | (none) | 5 (pink boots kept) | 4 | 4 | 4 | 90.2 |
| opponent-15 back | right | wrong ("SPW Eiteidorf") | 5 | 3 | 4 | 3 | 68.8 |
| **mean** | | | | | | | **72.5** |

- 72.5 against 90.3 for Sunburst (-20 %). The side views and the front view are close to Sunburst (85.7 and 90.2 against 84.8 and 95.5); the four back views lose on club text: all four
  misspelled, three with an invented second text line ("nothing else on the back" in the prompt). Numbers are right in all four. Likeness: the same brown-haired,
  light-skinned boy on all back views whatever the crop shows (dark hair in own-15, own-5); the left view kept the dark skin and curly hair and the pink boots.
- Realism: soft and slightly painterly, less sharp than FLUX.2 klein's output; a few backgrounds are blurred oddly (own-5).
- Speed and memory: 106 to 150 s per image (62 to 104 s of that is the prompt encoding on the CPU, about 44 s the four denoising steps), peak GPU memory 3,441 to 3,450 MiB
  allocated (4,218 to 4,238 reserved). Per game of 60 to 120 images: about 2 to 5 hours of card and CPU time. Cost per image: $0 (electricity).
- Not tried: other seeds, more steps without the LoRA (with true CFG; slower), the 8-bit or a larger GGUF (does not fit the card without more offload), prompt variants,
  the hosted full-precision model.

## Migration cost

A local backend in `tools/photo_ai.py`: about 30 lines, 29 GB of models (of which 17 GB for the text encoder, which needs 17 GB of RAM) and a runtime of 2 to 5 hours per
game on this card. The hosted variant would replace the API call with another API call (no new local stack).

## Decision

KEEP OWN: the measured local variant scores 72.5 (my substitute rating) against 90.3 for Sunburst (stored paid-judge score, no stars), with club text wrong on 4 of 4 back views
and the same generic face on them, at 106 to 150 s per image (hours per game). The class I threshold needs at least 90.3 at no more than the same cost.
The full-precision hosted model was not measured: BLOCKED: awaiting budget (a hosted run on the six cases would need a paid call; the research report (`research-report-de.md`) cites about
$0.03 per megapixel at fal.ai, a secondary source not verified here, i.e. about $0.02 to $0.04 per 768 x 1024 image, similar to Sunburst's $0.029 per image,
so no cost advantage is expected, the question would be quality only).

## Licence

Apache-2.0 (model card of `Qwen/Qwen-Image-Edit-2511`, read 2026-12-12: "Qwen-Image is licensed under Apache 2.0"; the downloaded snapshot has no LICENSE file). The GGUF
conversion and the Lightning LoRA carry their own cards (not inspected). Cost or action: none expected for Apache-2.0 weights. Not a reason for the decision above.
