# Evaluation record: flux2-klein

## Candidate

- Source: https://huggingface.co/black-forest-labs/FLUX.2-klein-4B (FLUX.2 klein, 4 billion parameter distilled image model with image editing from a
  reference; diffusers `Flux2KleinPipeline`)
- Version: HF revision `e7b7dc27f91deacad38e78976d1f2b499d76a294` (16 GB: transformer 7.75 GB bf16, text encoder 8 GB bf16, vae); diffusers 0.43.0,
  transformers 5.27.1, bitsandbytes 0.50.2, torch 2.11.0+cu128
- Environment: `data/work/eval/flux2-klein/venv` (Python 3.12); model files `data/work/eval/flux2-klein/models/klein4b`
- Script (git-ignored): `data/work/eval/flux2-klein/run_local.py`; bench copy `data/work/eval/flux2-klein/bench/` (the six cases, the six prompt files and the
  team texts copied from `data/work/ki-bench/`, inputs under `inputs_src/`); outputs `bench/results/<case>/local__flux2-klein-4b.png`

## Question

Own component: `tools/photo_ai.py` (the present winner `openai/gpt-image-2.5-sunburst` via the hosted API) as measured by `tools/photo_ai_bench.py`.
Deciding measure (register, class I): judge score at least equal at no more than the same cost per game, or at least +10 % judge score at no
more than 1.5 times the cost; invented detail flagged and counts against.

## Method

- The six existing cases (own-6, own-15, own-5 back views; opponent-7 front; opponent-1001 left side; opponent-15 back) with the stored prompt files
  and the same input crops, scaled to 768 px height (Lanczos) as the bench does. FLUX.2 klein 4B, image editing from the crop as reference, nf4 (bitsandbytes
  4-bit) for the transformer and the text encoder so that it fits the 8 GB card, model CPU offload, 4 steps, guidance 1.0, 768 x 1024, seed 0 (one seed per
  case). The prompt text is exactly the bench's (German club texts not translated; spelled club text in the prompt).
- No paid call and no paid judge (OpenRouter was not used). I rated the six outputs myself against the bench's judge rubric (number, text, view, whole body,
  kit colours 1 to 5, likeness to the input 1 to 5, photo realism 1 to 5, errors 1 to 5; the same weights as `data/work/ki-bench/bericht.html`:
  3, 2, 1, 1, 1.5, 2.5, 1.5, 1.5). This is a substitute for the paid judge and not on the judge's calibration; the baseline numbers are the stored paid
  judge scores of the earlier bench run (read from `data/work/ki-bench/judge.json`, no new call). Baseline without the owner stars so that both sides use
  the same parts: `data/work/eval/flux2-klein/score_baseline.py`.
- Side-by-side sheets (input, FLUX.2 klein, Sunburst) viewed by me: `sheet_a.png` (own back views), `sheet_b.png` (others), `sheet_text.png` (shirt backs
  zoomed). The faces are generated; all stays under `data/work/eval/` on this machine.

## Results

Baseline (stored judge scores, weights as the report; the report's own table includes the owner stars, which put Sunburst at 92.5):

| Model | Score without stars | per image cost |
|---|---|---|
| Nano Banana | 92.0 | $0.039 |
| Sunburst (winner) | 90.3 (per case 85.7 / 87.5 / 92.9 / 84.8 / 95.5 / 95.5) | $0.029 |
| Muse | 89.6 | $0.010 |
| FLUX 3 | 84.7 | $0.048 |

FLUX.2 klein 4B (local), my rating, six cases:

| Case | number | text | kit colours | likeness | photo | errors | score |
|---|---|---|---|---|---|---|---|
| own-6 back | right | wrong ("SV Eiselel") | 5 | 2 | 5 | 3 | 67.0 |
| own-15 back | right | wrong ("SV Eiselel") | 5 | 2 | 5 | 3 | 67.0 |
| own-5 back | right | wrong ("SV Eiselel") | 5 | 2 | 5 | 3 | 67.0 |
| opponent-7 front | (none) | (none) | 5 | 3 | 5 | 4 | 88.4 |
| opponent-1001 left | (none) | (none) | 4 (boots white, input pink) | 2 | 5 | 4 | 81.3 |
| opponent-15 back | right | wrong ("SV Eilndorf" with garbled letters) | 5 | 3 | 5 | 3 | 71.4 |
| **mean** | | | | | | | **73.7** |

- The score is 73.7 against 90.3 for Sunburst (-18 %). Text is the main loss: the four back views all carry misspelled club text although the prompt spells it;
  counting the text as correct would lift the mean by about 9.5 points to about 83, still below 90.3.
- Likeness is the second loss: the model gives nearly the same light-brown short-haired, light-skinned boy to five of the six cases, while the inputs
  show different hair (dark hair in own-15, own-5, opponent-1001 with a darker skin tone). Sunburst follows the crop's hair much better in the same cases. That is
  invented identity ("do not invent a different person" in the prompt).
- Photo realism is better than Sunburst's: worn grass, overcast sky, sharper. Numbers are all right (6, 15, 5, 15). Invented detail: a small collar tag
  appears on the three red shirts ("no other logos" in the prompt).
- Speed and memory: 9.3 to 11.4 s per image (4 steps, shared card), peak GPU memory 3,226 to 3,658 MiB allocated (3,540 to 3,846 reserved): fits the 8 GB card with
  room. Cost per image: $0 (local electricity), against $0.029 hosted for Sunburst.
- Not tried: more steps or a different seed, the non-quantized weights (7.75 GB transformer does not fit the card whole), the 9B model (non-commercial),
  a prompt tuned for this model. The nf4 quantization may add to the text errors; not measured.

## Migration cost

A second backend in `tools/photo_ai.py` (the call is a hosted API today): a local pipeline of about 25 lines, 16 GB of model files, `diffusers`,
`transformers`, `bitsandbytes` and CUDA in a stage that is a network call today; about 10 s of card time per image (10 to 20 minutes for 60 to 120 images).
No hosted cost.

## Decision

KEEP OWN: judge-rubric score 73.7 (my substitute rating) against 90.3 for Sunburst (stored paid-judge score, no stars); the class I threshold needs at least 90.3 at
no more than the same cost, and the shortfall is in club text (4 of 4 back views misspelled) and in likeness (same generic face in 5 of 6 cases). Cost is $0
per image, which does not rescue a lower score for the identity-critical use. Reopen with the paid judge on a larger seed set only if local generation becomes
a requirement; do not expect the text to become right with the 4B model.

## Licence

Apache-2.0 (`LICENSE.md` in the model folder) for the 4B model; the 9B variant is non-commercial (not used). No action needed. Not a reason for the decision above.
