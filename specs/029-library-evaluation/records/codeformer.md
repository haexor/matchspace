# Evaluation record: codeformer

## Candidate

- Source: https://github.com/sczhou/CodeFormer (blind face restoration, VQGAN codebook plus transformer, fidelity weight `w`)
- Pinned commit: `b33cc7d639d6545bfcccc7e0bc6ae51f24e79c2b` (clone at `data/work/eval/codeformer/src`; its own bundled `basicsr`, a missing
  `basicsr/version.py` was created in the clone)
- Checkpoints (GitHub release v0.1.0): `codeformer.pth` sha256 `1009e537e0c2a07d4cabce6355f53cb66767cd4b4297ec7a4a64ca4b8a5684b7` (377 MB),
  `detection_Resnet50_Final.pth` `6d1de9c2944f2ccddca5f5e010ea5ae64a39845a86311af6fdf30841b0a5a16d`, `parsing_parsenet.pth`
  `3d558d8d0e42c20224f13cf5a29c79eba2d59913419f945545d8cf7b72920de2` (the two face-library files were downloaded but not needed: the faces
  were aligned by our own keypoints)
- Environment: `data/work/eval/codeformer/venv` (Python 3.12, `torch 2.15.0+cpu`, numpy, opencv-python-headless, scikit-image, scipy). CPU only,
  no GPU job and no lock needed.
- Scripts (git-ignored): `data/work/eval/codeformer/export_faces.py`, `run_faces.py`, and for the identity measure
  `data/work/eval/insightface-id/face_id_eval.py`; outputs `data/work/eval/codeformer/faces_all_out/<variant>/`.

## Question

Own component: the face path of `tools/face_video.py` (measures skin, head shape and hairline from the video) and `tools/face_atlas.py` /
`tools/face_standard.py` (individual face only with enough video information, otherwise a standard face). Deciding measure (register, class I):
judge score and invented detail on far face crops. The paid judge was not run; the measures are objective ones (below) and no image of a face
was shown to the assistant.

## Method

Privacy: faces of minors. Everything ran locally; the face patches and all outputs stay under `data/work/eval/codeformer/` (git-ignored),
nothing was uploaded, no face crop is committed or copied elsewhere, and no face image was opened by the assistant (the comparison is by
numbers). The ArcFace model used for the identity measure is run locally too.

- Patches: `export_faces.py` cuts raw patches (native video resolution, no resampling) around eyes and nose in frames where the head is frontal
  (`face_video.frontal`, eye distance at least 4 px, keypoints of the own tracking) in the clips of the scenes `nah` (clip `nah_1466`) and
  `nah2` (clip `nah2_4928`). 129 patches of 6 players with at least 9 patches each (nah: opponent-15 34, opponent-7 20, own-6 16, own-15 9;
  nah2: own-18 20, own-7 30); median patch 28 px, so the eye distance is about 7 px (and about 4.5 px in nah2).
- Variants: `bicubic` = the own baseline of what the video offers (3-point similarity from eyes and nose onto the 512 px FFHQ template, bicubic
  resampling), `codeformer-w0.5` and `codeformer-w0.9` (CodeFormer on that 512 px face, `adain=True`, CPU).
- Measures (`face_id_eval.py`, ArcFace `w600k_r50` of InsightFace buffalo_l on the aligned 112 px face): (1) identity separation: genuine pairs
  (same player, at least 10 scene frames apart, 900 pairs) against impostor pairs (different players; the like-for-like set is impostors from
  the same scene, 2,774 pairs, because players of different scenes also differ in light and background); d' and AUC; (2) low-resolution
  consistency: the output is warped back to the patch size and compared with the patch (PSNR; low means the output differs from what the video
  shows, that is invented detail); (3) Laplacian variance as a sharpness figure.

## Results

| Measure (129 faces, 6 players) | bicubic (own) | CodeFormer w=0.5 | CodeFormer w=0.9 |
|---|---|---|---|
| genuine pairs, mean ArcFace cosine | 0.531 | 0.392 | 0.395 |
| impostor pairs same scene (2,774), mean cosine | 0.453 | 0.395 | 0.399 |
| d' / AUC, same-scene impostors | 0.33 / 0.594 | -0.02 / 0.494 | -0.02 / 0.493 |
| d' / AUC, all impostors (inflated by scene differences) | 1.14 / 0.778 | 0.75 / 0.714 | 0.77 / 0.712 |
| low-resolution consistency (PSNR to the video patch) | 32.5 dB | 22.8 dB | 23.2 dB |
| sharpness (Laplacian variance of the face) | 1.5 | 148 | 150 |
| CPU time per face (24 cores shared, load 50) | - | 6.3 s median (both weights together 12.5 s) | |

Reading: at this resolution the video holds almost no recoverable identity (own same-scene AUC 0.59, close to chance 0.5; most of the
all-impostor separation is scene colour and lighting). CodeFormer makes the face 100 times sharper and the identity measure falls to chance
(AUC 0.49): the restored faces of different players are as similar to each other as faces of the same player. The output differs strongly from
the patch it came from (23 dB against 32.5 dB), which is the invented detail: a plausible generic face, not the player's. Raising `w` from 0.5
to 0.9 changes nothing measurable here. Noise: 900 genuine and 2,774 impostor pairs, but only 6 players and two scenes; the difference between
bicubic and CodeFormer in AUC (0.10) is well above the spread I would expect from pair resampling, but 6 identities is a small set, and the
patches of one player in neighbouring frames are strongly correlated.

## Migration cost

Not applicable as a swap: the own path does not generate faces from the video; it measures skin, shape and hairline and takes the individual
face from the image AI only with enough frontal frames. A restorer would add a 377 MB model, a second set of face weights, and the S-Lab
non-commercial restriction (see Licence), for faces that this measure says are invented.

## Decision

KEEP OWN: on far face crops CodeFormer drops identity separation from AUC 0.59 to 0.49 (chance) while raising sharpness 100-fold and moving the
face 9 to 10 dB away from what the video shows (23 dB against 32.5 dB low-resolution consistency); it invents a generic face, which the
"no invented person" rule excludes. Visual review of faces was deliberately not done (minors, no upload); the owner can look at
`data/work/eval/codeformer/faces_all_out/` locally.

## Licence

S-Lab License 1.0 (`LICENSE` in the repository): redistribution and use for non-commercial purposes only. It forbids our commercial use;
the README points to the author for other uses; cost: author agreement, price unknown. Not a reason for the decision above (licence is not a filter).
