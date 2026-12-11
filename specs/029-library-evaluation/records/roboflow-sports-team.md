# Evaluation record: roboflow-sports-team

## Candidate

- Source: https://github.com/roboflow/sports, `sports/common/team.py` (`TeamClassifier`: SigLIP vision embeddings, UMAP to 3 dimensions, KMeans with 2 clusters).
- Pinned: commit `f73cd0a1e400e2ac1a3e6936a39b06ec26e6a47c` (installed without dependency resolution from the checkout, `sports==0.1.0`). Model as the candidate's default: `google/siglip-base-patch16-224` (the smallest SigLIP checkpoint of that family), snapshot `7fd15f0689c79d79e38b1c2e2e2370a7bf2761ed`, `model.safetensors` 812,672,320 bytes, sha256 starting `2c63cb7d1f2e95ba`. Python 3.12.14, `torch==2.15.0+cpu`, `transformers==5.27.0`, `umap-learn==0.6.0`, `scikit-learn==1.10.0`, `supervision==0.33.2`, `numpy==2.5.5`.
- Environment: `data/work/eval/roboflow-sports-team/venv` (71 packages, 1.8 GB), checkout in `src/`, scratch script `eval_team.py`, raw output `out.json` and `eval.log` in the same folder. The Hugging Face download cache lives in the user's cache folder outside `data/`. CPU only (`CUDA_VISIBLE_DEVICES` empty, `device="cpu"`).

## Question

Own component: the own team assignment, that is the shirt-colour classes of `tools/veo_colors.py` (hue ranges for red, green, yellow stored as the sixth box value, mapped by `tools/own_scene.py` `TEAM_OF_COLOUR`) together with the rules of `tools/team_detect.py` (kit colours, goalkeeper, referee). Deciding measure: team accuracy on stored player crops, goalkeeper and referee handling. Class P: accuracy at least +3 points on both scenes, nothing else worse by more than 1 point; ties are KEEP OWN.

Note on `tools/team_detect.py`: it does not assign players to teams; it names the colours of a known team from the looks atlas. The component that decides the team of a box is `tools/veo_colors.py` (and the track majority in `tools/own_scene.py`), so that is what the candidate was compared with.

## Method

- Protocol (`eval_team.py`): per scene the embeddings are computed once with the candidate's own `extract_features`; the classifier (UMAP 3 components, KMeans 2 clusters, as in the candidate) is fitted on the crops of the first half of the 25 s window and predicts the held-out second half. The clusters have no names; they get the naming that agrees best with the labels (the candidate cannot know which cluster is which team). Repeated five times because UMAP and KMeans are random (no seed in the candidate).
- Set A (independent labels): stored crops `data/work/veo-2026-11-01/crops/` (about 1 per second and player, 302 crops in the window of scene 705, 295 in 722, 144 and 152 in the held-out halves), cut to the scene windows; the team label comes from the Veo export, used here only as the second opinion and because it is independent of the own colour rule. Each crop is matched to its detection box in the scene detections (IoU at least 0.5); the own rule's answer is that box's stored colour class.
- Set B (goalkeeper and referee handling): boxes of the own identity players (`data/work/veo-2026-11-01/scene_*.det.json.identity.json`: team, goalkeeper flag, referee) cut from `scene_705.mp4` and `scene_722.mp4`, every 15th frame (1010 and 966 crops; 508 and 464 held out). The identity team is derived from the same hue classes the own rule uses, so the own agreement on B is high by construction and is not an independent score; B is used for goalkeepers and referees and for the candidate's accuracy on a larger set.
- Command: `cd data/work/eval/roboflow-sports-team && CUDA_VISIBLE_DEVICES= venv/bin/python eval_team.py out.json`.

## Results

Accuracy on outfield crops of the held-out half. For the candidate: mean of five runs (minimum to maximum). For the own rule: crops where it gives no answer ("unknown", no vivid shirt colour) count as wrong; its wrong answers are listed separately.

| Set | Scene | Held-out crops | Own rule | Own rule: wrong team / no answer | SigLIP + UMAP + KMeans |
|---|---|---|---|---|---|
| A (Veo labels) | 705 | 144 | 88.9 % | 0 / 16 | 87.2 % (57.6 to 95.1), median 94.4 % |
| A (Veo labels) | 722 | 152 | 91.4 % | 3 / 10 | 94.1 % (92.8 to 95.4), median 94.7 % |
| B (identity team, not independent) | 705 | 459 | 90.2 % | 7 / 38 | 97.2 % (all five runs equal) |
| B (identity team, not independent) | 722 | 427 | 89.0 % | 18 / 29 | 84.2 % (51.3 to 94.1), median 93.2 % |

- Noise: crops are tiny (a median of 60 px height), one scene has 144 to 459 held-out crops from 18 to 36 persons, so a few points are noise. The candidate has a second source of variation: two of the twenty runs collapsed (57.6 % on A705, 51.3 % on B722), the clustering then splits by something other than the shirt (UMAP and KMeans are unseeded). The own rule is deterministic.
- Goalkeeper and referee (set B): the candidate has no goalkeeper or referee class; in the candidate's example the detector supplies those classes and the goalkeeper team is resolved by position. Here, on 705 the goalkeeper crops fell in the right team cluster (5 of 5 runs) and 95.8 % of the referee crops were forced into one team cluster; on 722 the referee crops landed in the "own" cluster in 0 % to 65 % of the runs' cases, so the referee always ends up in some team cluster. The own rule gives the referee its own class (yellow): 24 of 24 referee crops on 705, 25 of 37 on 722 (12 no answer, none wrong). For goalkeepers the own colour rule gives no answer (their shirt is none of the three colour classes: 25 of 25 crops on 705); `tools/own_scene.py` then assigns the team by the goal the goalkeeper stands at, a position rule like the candidate example's, so neither side decides the goalkeeper by looks.
- Run time: embedding took 75 s for 302 crops (A705) and 565 s for 1010 crops (B705) on a CPU that was shared with other jobs (load average about 65 on 24 cores), roughly 0.25 to 0.56 s per crop, so the per-crop speed is an upper bound. The own rule needs one HSV histogram per box.

## Migration cost

- Not worth the change on this evidence, but for the record: the candidate would replace or sit beside `classify()` in `tools/veo_colors.py` and the colour-class mapping in `tools/own_scene.py`; it would need a rule to name the two clusters (own, opponent), a referee and goalkeeper rule, and a fixed random seed. Tests: `tests/test_keeper_team.py`, `tests/test_own_scene.py` (no test file exists for `tools/veo_colors.py`).
- Dependencies added: `torch` (CPU wheel), `transformers`, `umap-learn` (pulls `numba`, `pynndescent`), `scikit-learn`, `sentencepiece`, `protobuf`, `supervision` (71 packages, 1.8 GB in the evaluation environment) plus an 813 MB model download. The project already has torch for other tools but not `transformers` and `umap-learn` for this.
- One advantage that this record did not measure: the candidate needs no per-match colour ranges (the own `RANGES` in `tools/veo_colors.py` are the red, green and yellow of this one match). For other matches, an unsupervised start may be worth a follow-up feature; it would have to come with the seed, the naming and the referee handling above.

## Decision

KEEP OWN: on the independent labels (set A) the candidate is not clearly better: mean 87.2 % against 88.9 % on scene 705 and 94.1 % against 91.4 % on scene 722 (medians 94.4 % and 94.7 %, but one run in five on 705 collapsed to 57.6 %), so the +3 points are not reached on both scenes reliably; the own rule is deterministic and when it answers it is almost always right (0 wrong of 128 on 705, 3 wrong of 142 on 722; its losses are crops where it abstains, which the track majority in `tools/own_scene.py` covers). The candidate cannot name teams, has no referee class and no way to abstain, and costs 71 packages and an 813 MB model.

## Licence

MIT License (`LICENSE` of `roboflow/sports` at the pinned commit: "MIT License, Copyright (c) 2024 Roboflow"). The SigLIP weights `google/siglip-base-patch16-224` are published by Google under Apache-2.0 according to the Hugging Face model card; the cached snapshot holds no licence file, so this was not re-read from a file. Nothing forbidden for the intended use; no cost.
