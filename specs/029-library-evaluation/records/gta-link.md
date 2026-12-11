# Evaluation record: gta-link

## Candidate

- Source: https://github.com/sjc042/gta-link (GTA: Global Tracklet Association, tracklet splitter by DBSCAN on appearance embeddings and tracklet connector by cosine distance; code used unchanged: `refine_tracklets.py`, `Tracklet.py`).
- Pinned: commit `e4d5cc4065ceb1ec3fa9dc7478455f13a8d7f9ca` (checkout in `data/work/eval/gta-link/src`). Appearance model: the checkpoint shipped in the repository, `reid_checkpoints/sports_model.pth.tar-60` (OSNet x1_0 trained on SportsMOT, sha256 starting `8d5b2fd8763db34c`), loaded through the bundled `reid/` copy of deep-person-reid (put on `PYTHONPATH`; the PyPI package `torchreid` is a different project and was not used). Python 3.12.14, `torch==2.15.0+cpu`, `scikit-learn==1.10.0`, `numpy==2.5.4`.
- Environment: `data/work/eval/gta-link/venv` (50 packages, 1.4 GB). Scratch scripts in the same folder: `export_pieces.py`, `features.py`, `gta_run.py`, `score.py`. CPU only (`CUDA_VISIBLE_DEVICES` empty). The candidate's checkpoint is a pickled file; `torch.load` was called with `weights_only=False` for it (own checkout of the candidate's repository, read as trusted).

## Question

Own component: `tools/identity_link.py` (split at foreign shirt colours and different numbers, link pieces by path, appearance, number; used through `tools/own_scene.py` `split_and_link`). Deciding measure: reference metrics of `tools/jersey_eval.py` on scenes 705 and 722: identities per person, wrongly assigned time, person switches of at least 1 s. Class P: at least +3 points, or at least 30 % fewer switches, no other of these measures worse by more than 1 point; ties are KEEP OWN.

## Method

- Tracklets: the own tracks before the own split and link step (`own_scene.own_identities`, 38 pieces on 705, 44 on 722; `export_pieces.py`), and as a second input the stored final players of the scene (`scene_*.det.json.identity.json`, 37 and 47 players), so GTA-Link is tried both instead of and after the own linking.
- Features: OSNet embeddings of every tracked box cut from `scene_705.mp4` and `scene_722.mp4` (256 by 128, ImageNet normalisation, L2-normalised, as in the candidate's `generate_tracklets.py`), 15,273 and 14,538 boxes (`features.py`). Note: with the pretrained weights the CPU convolutions ran about 300 times too slowly until `torch.set_flush_denormal(True)` was set; that is a speed fix only, not a change of the values.
- Candidate run (`gta_run.py`): the candidate's `split_tracklets` (DBSCAN eps 0.6, min_samples 10, at most 3 clusters, tracklets of at least 100 detections) and `merge_tracklets` (merge while the mean cosine distance is below 0.4, spatial constraint factor 1), the settings of the candidate's README. Image boxes were replaced by the ground position in metres (`[x, y, 0, 0]`) because the tracks of both lenses share one ground plane; the candidate's spatial limit (the full range of the sequence) allows every pair anyway. Variants: split and connect, connect only; merge threshold 0.2, 0.3, 0.4 (on 705 the three gave identical results). The team of a resulting player is the majority of its detections; the candidate itself knows no teams.
- Scoring (`score.py`): the metric functions of `tools/jersey_eval.py` (`own_matched`, `identity_metrics`) against the reference persons of the scene (`scene_*.det.json.reference.json`, 71 spots with 27 open on 705, 99 spots on 722), computed once from the stored identity and then looked up per detection (frame, lens, box); the stored identity scores 1.12 / 4.2 % / 4 on 705, identical to the output of `tools/jersey_eval.py`. Veo is not used here. A caveat that favours own: the reference persons are cut at the spots of the stored identity, so the stored identity and the reference share their boundaries.
- Commands: `PYTHONPATH=src/reid venv/bin/python features.py 705` (in `data/work/eval/gta-link`), `venv/bin/python gta_run.py 705 pieces split+connect`, `.venv/bin/python data/work/eval/gta-link/score.py 705 data/work/eval/gta-link/gta_705_*.json`; same for 722.

## Results

| Scene | Variant | Players | Players of at least 1 s | Identities per person | Wrongly assigned time | Switches | Detections merged across teams |
|---|---|---|---|---|---|---|---|
| 705 | own (stored identity) | 37 | 33 | 1.12 | 4.2 % | 4 | 0.00 % |
| 705 | GTA-Link on own pieces, connect only | 26 | 26 | 1.12 | 5.4 % | 5 | 0.84 % |
| 705 | GTA-Link on own pieces, split and connect | 27 | 27 | 1.12 | 5.1 % | 4 | 1.07 % |
| 705 | GTA-Link on stored players, connect only | 26 | 26 | 1.12 | 5.4 % | 5 | 1.24 % |
| 705 | GTA-Link on stored players, split and connect | 26 | 26 | 1.12 | 5.4 % | 5 | 1.24 % |
| 722 | own (stored identity) | 47 | 39 | 1.00 | 11.2 % | 11 | 0.44 % |
| 722 | GTA-Link on own pieces, connect only | 26 | 26 | 1.00 | 14.9 % | 15 | 0.44 % |
| 722 | GTA-Link on own pieces, split and connect | 26 | 26 | 1.05 | 17.9 % | 17 | 2.49 % |
| 722 | GTA-Link on stored players, connect only | 26 | 26 | 1.00 | 16.0 % | 16 | 1.65 % |
| 722 | GTA-Link on stored players, split and connect | 26 | 26 | 1.05 | 18.6 % | 18 | 3.17 % |

Noise: two scenes with 26 and 38 reference persons; one to two switches or about one point of wrong time is noise, the 722 differences are larger than that. The "cross-team" column counts detections that sit in a player whose main team is another one (the own rule never joins pieces of different teams; the 0.44 % on 722 comes from the pieces already).

GTA-Link joins the small fragments (33 and 39 players of at least 1 s become 26) but this does not show in "identities per person", which already counts only players that follow a person for at least 1 s (1.12 and 1.00 for own), and it joins wrongly more often: wrongly assigned time +1 point on 705 and +4 to +7 points on 722, switches 4 to 5 and 11 to 15 to 18. It is purely appearance based; it knows neither teams nor numbers nor the reachability in metres that the own link uses.

Run time: embeddings 8 to 9 minutes per scene on a shared CPU (8 threads; the model is fast, the load was not), the split and connect step 3 to 14 seconds.

## Migration cost

- It would replace or be added after `identity_link.link()` in `tools/own_scene.py` (`split_and_link`), together with a feature extraction from the scene video (the own code already extracts DINOv2 features in `own_scene._piece_looks`) and the team, goalkeeper and number constraints that the own link has and the candidate lacks. Tests: `tests/test_identity_link.py`, `tests/test_own_scene.py`.
- Dependencies added: `torch` (CPU wheel), `torchreid` source (the bundled deep-person-reid copy), `scikit-learn`, `loguru`, `matplotlib` and `seaborn` (imported at the top of `refine_tracklets.py`) plus a 30 MB checkpoint trained on SportsMOT (50 packages, 1.4 GB in the evaluation environment).
- Nothing in the repository was changed for this record.

## Decision

KEEP OWN: the candidate does not beat the own link on either scene: identities per person are equal (1.12 and 1.00), wrongly assigned time is worse (5.1 to 5.4 % against 4.2 % on 705, 14.9 to 18.6 % against 11.2 % on 722), switches are equal on 705 (4 to 5 against 4) and worse on 722 (15 to 18 against 11), and it merges detections across teams (up to 3.2 %), which the own rules forbid. The merge threshold 0.2 to 0.4 made no difference on 705. The own reference shares its cut points with the stored identity, which favours own somewhat, but not by the size of the 722 gap.

## Licence

MIT License for `gta-link` (`LICENSE`: "MIT License, Copyright (c) 2024 Jiacheng Sun") and for the bundled deep-person-reid copy (`reid/LICENSE`: "MIT License, Copyright (c) 2018 Kaiyang Zhou"). The shipped checkpoint was trained on the SportsMOT dataset; the licence of that dataset and of the checkpoint was not checked (no file states it in the repository). Nothing forbidden for the intended use by the MIT texts; no cost.
