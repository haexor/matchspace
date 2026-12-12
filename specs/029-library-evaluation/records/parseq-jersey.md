# Evaluation record: parseq-jersey

## Candidate

- Source: https://github.com/baudm/parseq (PARSeq scene text recogniser, ECCV 2022)
- Pinned: commit `1902db043c029a7e03a3818c616c06600af574be` (2024-04-24), model `parseq` (base, 23.8 M parameters, 128 x 32 input).
- Checkpoint: `parseq-bb5792a6.pt` from the release `v1.0.0` of the repository, sha256 `bb5792a68e367476abca029cbf8699abc805f3d3dc7e57aae45c8ec4f7b7cd00` (91 MB). Loaded with `weights_only=True` into the repository's `create_model("parseq", ...)`. Pretrained on public text datasets; **no fine-tuning on shirt numbers**.
- Environment: `data/work/eval/parseq-jersey/venv` (Python 3.12, `uv venv`; `torch 2.15.0`, `pytorch-lightning 2.6.6`, `timm 1.0.32`, `nltk 3.10.4`, `numpy 2.5.5`, `opencv-python-headless`; 5.7 GB on disk, nearly all of it torch with its CUDA libraries), clone in `repo/`. Run on the CPU (the model is small; the card was not needed and is busy).
- Scripts (git-ignored): `stage_a_crops.py` (cuts the crops), `stage_b_parseq.py` (reads them), `stage_b_ar.py` (autoregressive check), `stage_c_eval.py` (votes and scores with the own tools), `crop_level.py`, `montage.py`, `players_montage.py`; outputs `eval_705.json`, `eval_722.json`, `players_705.png`, `players_722.png`, `m705_own-1002.png`, `m722_opp-1002.png`.

## Question

Own component: the number recogniser of `tools/jersey_reader.py`: a 628,036-parameter convolutional network on 40 x 32 greyscale back crops with 100 classes (0 = no number, n = number n), trained on artificial backs (`tools/jersey_synth.py`), front views as "no number" and confident readings of our own scenes, read five times per crop (shifts and scales), then voted per track by `tools/jersey_identity.py`. Deciding measure: `tools/jersey_eval.py` (numbers correct, wrong, unknown per person with a user number). Threshold class P for jersey numbers: correct numbers at least +5 points with wrong numbers not higher.

## Method

1. Same inputs for both readers. `stage_a_crops.py` cuts the back crops with the unchanged functions of `jersey_reader.py` (every second frame, back views from the keypoints, 40 x 32 rectified, same cut as `read_scene`): 1,973 crops for scene 705, 1,789 for scene 722. The own readings are the cached `scene_*.det.json.numbers.npz` of the same crops (checked: frame and box arrays are identical).
2. PARSeq input: the 40 x 32 grey crop stretched to 128 x 32 (three equal channels, normalised to [-1, 1]). A second variant that keeps the aspect ratio (digits 26 px wide, centred on a grey background) reads nothing at all (0 of 1,973 crops with a number as best class) and was dropped. Output to the own format: decoding without refinement (non-autoregressive), probability of the string "n" = product of the character probabilities and the end token, so class n gets P("n") for 1 to 99 and class 0 gets the remaining mass (everything that is not a number). With this the unchanged vote of `tools/jersey_identity.py` (windows, confidence, agreement thresholds) can run on PARSeq readings. A plain autoregressive decode (greedy string, one refinement pass) was run as a check at crop level.
3. Scoring. (a) `tools/jersey_eval.number_report` with the identity tracks held fixed (players of `scene_*.det.json.identity.json`; only the number vote changes). **Limit: the reference has almost no user numbers**: scene 705 has one number given by the user (the person `5`, which the own tracks split into three players), scene 722 has none. So `jersey_eval` cannot decide this by itself. (b) To get a truth, the best three crops of every player with at least eight back crops were looked at (the montages `players_705.png`, `players_722.png`; 18 and 14 players), and the number of a player was taken only where it is clearly readable in the crops and agrees across the two scenes (own and opponent numbers 5, 6, 7, 9, 15, 66 recur in both scenes). This is an eye reading of 40 x 32 crops, with the risk of the same mistakes as a reader. The truth set is: 705 own-6 = 6, own-7 = 7, opponent-66 = 66, opponent-7 = 7, opponent-5 = 5, own-9 = 9, own-1002 = 15, own-1015 = 15; 722 own-6, own-7, opponent-66, opponent-7, opponent-5, own-9 (same numbers), own-15 = 15, own-1011 = 15, opponent-1002 = 11. It gives crop-level numbers (2,092 crops of these players) and per-player vote results.
4. What favours which side: the own network was trained partly on confident readings of these very scenes (self-training, `--pseudo`), so it is not independent of the test scenes; PARSeq has never seen a shirt number. That is the position of the candidate in a real migration unless it is fine-tuned (not done: no labelled shirt data except these scenes).
5. Veo and vereinsfunk data were not used.

## Results

Per-player votes (the unchanged vote of `jersey_identity.py` on the two reading sources; numbers assigned to a player, checked against the eye truth):

| Scene | Reader | numbers assigned | correct | wrong | readable numbers missed |
|---|---|---|---|---|---|
| 705 | own | 7 (own-9, own-6, own-7, opponent-66, opponent-7, opponent-15, opponent-5) | 7 (opponent-15 not checkable by eye: back turned, plausible from the near scene) | 0 | own-1002 = 15 and own-1015 = 15 (the latter 11 crops only) |
| 705 | PARSeq | 5 (own-9, own-6, own-1002, opponent-66, opponent-5) | 5 (including own-1002 = 15, which the own reader misses) | 0 | own-7, opponent-7, opponent-15 (3 of the 7 own) |
| 722 | own | 7 (own-15, own-9, own-6, own-7, opponent-5, opponent-7, opponent-66) | 7 | 0 | own-1011 = 15 (72 crops, clear), opponent-1002 = 11 (stays unknown, correct) |
| 722 | PARSeq | 6 (own-15, own-9, own-6, own-7, opponent-5, opponent-1002) | 5 | **1** (opponent-1002 voted `1`, true shirt number 11, read from two crops) | opponent-7, opponent-66 |

Crop level on the 2,092 crops of the 17 players with an eye truth (every second frame of a track, so these are not independent samples):

| Reader | correct | wrong | no number | confident (probability 0.7 or more): correct / wrong |
|---|---|---|---|---|
| own network (5 shifted passes) | 1,360 (65 %) | 77 (3.7 %) | 655 (31 %) | 1,204 / 26 |
| PARSeq, string probability (used for the vote) | 417 (20 %) | 103 (4.9 %) | 1,572 (75 %) | 169 / 21 |
| PARSeq, plain autoregressive decode | 609 (29 %) | 532 (25.4 %) | 951 (45 %) | not available |

`jersey_eval.py` on its own: scene 705 one person with a user number, all readers 0 wrong; scene 722 none. Not decisive.

Run time (shared CPU, 8 threads, order of magnitude): own network 0.99 ms per crop single pass, 11.6 ms per crop with the five shifted passes (22.9 s for the 1,973 crops of scene 705; 628 k parameters, model file 2.5 MB); PARSeq 44 to 63 ms per crop (87 to 125 s per scene; 23.8 M parameters, 91 MB). Both are small against the video decoding of the scene; the card is not needed for either.

Noise: two scenes, nine to ten readable players each; one wrong vote more or less is the whole difference in the vote table. The crop-level gap (65 % against 20 % correct) is far larger than any such noise, but the crops are repeated views of 17 players.

## Migration cost

- If it had won: `tools/jersey_reader.py` `load_net`, `predict`, `predict_steady` (about 40 lines) replaced by a PARSeq call plus the string-probability conversion above (about 40 lines), a new dependency group (`torch` is present; `pytorch-lightning`, `timm`, `nltk` and the PARSeq code would be added, and the weights, 91 MB), the training code for the own network (`train`, `synth_set`, `pseudo_crops`, about 130 lines and `tools/jersey_synth.py`) would remain needed if PARSeq were fine-tuned and could go only if PARSeq worked unchanged, which it does not. The own network is 2.5 MB, has no dependency beyond torch and needs no `nltk`.
- Nothing was changed in `tools/`.

## Decision

KEEP OWN: on the same crops the own reader gets 65 % of crops of known players right against 20 % for PARSeq (4.9 % against 3.7 % wrong), and in the vote it assigns 14 correct numbers in two scenes against 10 correct plus one wrong (opponent-1002 voted 1 instead of 11) for PARSeq. PARSeq finds one number the own reader misses (own-1002 = 15 in 705), which is one player in two scenes, not enough to offset the three and two numbers it misses and the wrong vote; class P (correct at least +5 points with wrong not higher) is clearly not met. The pretrained model has no knowledge of shirt number crops of 12 x 11 px torso; fine-tuning on our own labelled crops would be needed, and then it competes with a 628 k network that already does this at 1 ms per crop. The caveat in the comparison is the self-training of the own net on the same scenes and the tiny truth (eye reading, two scenes).

## Licence

- Code (`baudm/parseq`): Apache-2.0 (LICENSE file in the repository, `NOTICE` names the ABINet, CRNN, TRBA code it contains under their own terms).
- Weights `parseq-bb5792a6.pt`: published with the repository release; the repository states Apache-2.0 and no separate weight licence was found. The training data of the weights are public text datasets (synthetic text MJSynth and SynthText, plus real-world sets) with their own terms, which were not audited.
- Cost or action to get the right licence: none known for commercial use; no purchase route needed. Not used in the product, so nothing to carry.
