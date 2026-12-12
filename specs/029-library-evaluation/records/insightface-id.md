# Evaluation record: insightface-id

## Candidate

- Source: https://github.com/deepinsight/insightface (face analysis; ArcFace identity embeddings; the basis of InstantID, PuLID and
  IP-Adapter-FaceID identity-conditioned generation)
- Pinned version: PyPI `insightface==2.1` (HEAD of the repository at the time `c6c3af7bd2d0a0bf4b78c78437357f3521aa5d52`), `onnxruntime==1.32.0`
- Model pack: `buffalo_l.zip` (GitHub release v0.7) sha256 `80ffe37d8a5940d59a7384c201a2a38d4741f2f3c51eef46ebb28218a7b0ca2f`; used
  `w600k_r50.onnx` (ArcFace R50) sha256 `4c06341c33c2ca1f86781dab0e829f88ad5b64be9fba56e56bc9ebdefc619e43` (the detector `det_10g.onnx`
  `5838f7fe…` was downloaded and not used)
- Environment: `data/work/eval/insightface-id/venv` (Python 3.12, `insightface 2.1`, `onnxruntime 1.32.0` CPU, numpy 2.5.5, opencv-python-headless)
- Scripts (git-ignored): `data/work/eval/insightface-id/face_id_eval.py`; inputs from `data/work/eval/codeformer/` (see record `codeformer`)

## Question

Own component: the face path `tools/face_*.py` (measured skin, shape and hairline from the video, individual face from the image AI only with at
least `MIN_FRAMES` frontal frames, else standard face). Deciding measure (register, class I): identity kept, invented features, cost, judge score.
Question for this candidate: can an identity embedding be taken from the far video crops at all? Identity-conditioned generation (InstantID,
PuLID, IP-Adapter-FaceID) is only as good as the embedding it is given.

## Method

Privacy: faces of minors; all local, no upload, no face crop committed or opened by the assistant, all files under `data/work/eval/`.

The same 129 patches of 6 players and the same pair design as in record `codeformer`: aligned 112 px ArcFace input from the bicubic face of the
video patch, genuine pairs (same player, 10 or more scene frames apart, 900 pairs) against impostors of the same scene (2,774 pairs); d' and
AUC. The generators (InstantID needs SDXL plus ControlNet plus a face adapter, PuLID needs FLUX or SDXL, IP-Adapter-FaceID SD 1.5 or SDXL) were
not run: they cannot do better than their input embedding, and the embedding is the measured step.

## Results

| Measure | value |
|---|---|
| ArcFace genuine mean cosine (video patch, bicubic) | 0.531 |
| impostor mean cosine, same scene | 0.453 |
| d' / AUC, same-scene impostors | 0.33 / 0.594 |
| d' / AUC, all impostors (scene colour and lighting help here) | 1.14 / 0.778 |
| after CodeFormer (record `codeformer`) | AUC 0.49 (chance) |
| CPU time per embedding | not timed separately (129 embeddings of three variants within the minutes of the whole run, shared CPU) |

At 4 to 8 px between the eyes the embedding of the same player in different frames is hardly more alike than that of two players of the same
team: AUC 0.594, barely above chance 0.5. An identity-conditioned generator given such an embedding would receive scene colour and head
orientation rather than identity. The image-AI route used today (tools/photo_ai.py, the best crop as reference, no face invented without
enough frontal frames) is the only one here that keeps the "no invented person" rule. 6 players and two scenes is a small set; a near crop
(a player at 60 px or more in the face) was not available in the existing scenes and is the case where this would change.

## Migration cost

Would add `insightface`, `onnxruntime` and 0.29 GB of model files plus a generator: SDXL (7 GB) with ControlNet and adapters (InstantID), a
larger stack than the present photo_ai wrapper, for no measured gain. Not migrated.

## Decision

KEEP OWN: the identity embedding the whole family needs does not exist in far video crops (same-scene AUC 0.594, chance 0.5, d' 0.33), so
identity-conditioned generation has nothing to condition on; the generators themselves were not run. Revisit with a near-camera source.

## Licence

Code MIT, but the pretrained models (buffalo_l, ArcFace) and the training data are for non-commercial research use only (README of the
repository, "available for non-commercial research purposes only", also for auto-downloaded models); InstantID, PuLID and IP-Adapter-FaceID
inherit that through the InsightFace face encoder. Commercial use needs a licence from InsightFace (price unknown, they offer commercial
licensing on request). Faces of minors with identity-preserving generation are in addition an ethics and data protection topic.
