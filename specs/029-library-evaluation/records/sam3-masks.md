# Evaluation record: sam3-masks

## Candidate

- Source: Meta SAM 3 (Segment Anything Model 3, text-promptable segmentation), Hugging Face repository `facebook/sam3` (Transformers format, `Sam3Model` / `Sam3Processor`; also `facebook/sam3.1`).
- Pinned: not obtained. Public metadata of `facebook/sam3` (read without login): revision `3c879f39826c281e95690f02c7821c4de09afae7`, `model.safetensors` 3,439,938,512 bytes, sha256 `6d06f0a5f84e435071fe6603e61d0b4cc7b40e0d39d487cfd4d67d8cc11cc14a`, `sam3.pt` sha256 `9999e2341ceef5e136daa386eecb55cb414446a00ac2b55eb2dfd2f7c3cf8c9e`, licence tag `other` (the SAM licence file is in the repository).
- Checkpoint: **not downloaded.** The repository is gated with manual approval (`gated: manual`). The Hugging Face token on this machine is valid but answers 403 for `config.json` of both `facebook/sam3` and `facebook/sam3.1`: the account has not been granted access. Accepting a model licence and requesting access is a legal act of the owner, not something an evaluation agent does on the owner's behalf, so it was not done. A third-party copy exists on the Hub (`jetjodh/sam3`, listed as ungated, with the same file sizes and the same sha256 values as the official repository); fetching it was attempted once and was refused by the session's permission control, and was not retried or worked around.
- Environment (ready, not used): `data/work/eval/sam3-masks/venv` (Python 3.12, `torch 2.15.0+cu132`, `transformers 5.27.1`, `accelerate`, `opencv-python-headless`, `scipy`, `pillow`, `numpy`); no weights in it.
- The test harness for this candidate is built and was run for the other mask candidate, `records/rfdetr-seg.md` (same collected crops, same scoring); only a stage-1 script producing the SAM 3 masks in the same file format is missing (see "What the run would need").

## Question

Own component: `tools/person_masks.py` (YOLO11x-seg, crop upscaled three times, mask of the person containing most of the visible body spots) and its users in the texture pipeline (`tools/veo_looks.py`, `tools/looks_eval.py`, `tools/team_detect.py`). Deciding measure: `tools/looks_eval.py measure --masks`, held-out colour deviation of the texture built with the mask, plus mask quality on small and far players. Threshold class M: colour deviation on held-out frames at least 10 % lower, or equal with fewer own lines; invented edges count against.

## Method

Not carried out for lack of weights. Planned, identical to the RF-DETR run (`records/rfdetr-seg.md`): the same collected crops of scene `nah` (near, 19 players, 5,074 crops) and scene 705 (far, 8 players, 6,013 crops), SAM 3 prompted with the text `person`, the mask chosen by the same rule as `person_masks.py` (most visible spots, at least 30 %), the same held-out scoring (`data/work/eval/sam3-masks/stage2.py`) and the same IoU and overlay comparison against the own masks (`compare_masks.py`).

## Results

None. No mask was produced by this model.

## What the run would need

- Cost: none in money. One action by the owner: accept the SAM licence on `huggingface.co/facebook/sam3` with the account whose token is on this machine (approval is manual and can take time), or place the files elsewhere under terms the owner accepts.
- Memory (the card was later released and is completely free, so memory is no longer the obstacle; the only blocker is access): the model has about 850 M parameters (the safetensors file is 3.4 GB in 32-bit, about 1.7 GB in fp16), so with the card shared at about 3 GB free it would have to run in fp16 with batch 1; the peak is unmeasured and could exceed 3 GB at the model's fixed input size, in which case the record becomes `BLOCKED: GPU memory occupied` with the measured peak.
- Expected effort: one script of about 60 lines (stage 1, `Sam3Processor` with a text prompt, per-crop masks into the existing mask file format), then the existing scripts.

## Reconstructing the local harness

The ignored `stage2.py` consumes the collected crop pickles and mask files, applies the held-out colour measure, and writes JSON results;
`compare_masks.py` compares candidate masks with the own masks by IoU and overlay. Rebuild them from this record's Method section and the
shared crop paths in `records/rfdetr-seg.md`. The missing stage-1 runner must use the official gated checkpoint, prompt `person`, choose a
mask with the same visible-body-spots rule, and write the existing mask-file schema. Do not fetch an ungated third-party copy.

## Migration cost

Not measured. Indicative only: `tools/person_masks.py` is 60 lines and `ultralytics` is already a dependency for detection; SAM 3 would add `transformers` (recent version) and a 3.4 GB checkpoint, and replace the 125 MB `models/yolo11x-seg.pt`. Whether that is worth it depends on the measurement that was not possible.

## Decision

BLOCKED: awaiting access to the gated weights (`facebook/sam3`, manual approval by Meta under the owner's Hugging Face account); nothing was measured. A cost in money: none expected after approval; memory risk on the shared card as above.

## Licence

SAM License of Meta (file `LICENSE`, 7,352 bytes, in the gated repository; not read, since it is only visible after access). The research summary says commercial use is allowed with restrictions and that access is gated with an acceptance click. Action to get the right licence: the owner accepts it for the account; cost none known. Not read in full, so restrictions on use (for example military or sanctioned-territory clauses) are unverified.
