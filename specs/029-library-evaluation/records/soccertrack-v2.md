# Evaluation record: soccertrack-v2

## Candidate

- Source: dataset `atomscott/soccertrack-v2` (Hugging Face, release v1.2, CC BY 4.0) and code https://github.com/AtomScott/SoccerTrack-v2 (shallow clone, commit `a752d294df2a0e816e827b70f284980698f5a50e`, MIT `LICENSE`). Paper: arXiv 2508.01802.
- Contents read from the public file list and dataset card (no data downloaded): ten full panoramic 4K matches (two halves each, `videos/`), per-half game-state ground truth `gsr/<match>/<match>_{1st,2nd}.json` (2.7 to 2.9 GB each), ball tracks `ball/*.npz`, action events `bas/`, a 4-minute clip and a box ground-truth file per match for the 2025 challenge (`mot/clips/<match>.mp4`, 0.27 to 0.6 GB; `mot/<match>.txt`, 6 MB), and `raw/` calibration (65 hand-marked keypoints, distortion maps). Splits: test M7 (128057) and M9 (132831), validation M2 (117093) and M10 (132877).
- Environment: `data/work/eval/soccertrack-v2/` (clone in `repo/`, a small venv with `gdown`, `numpy`, `opencv`, `pandas`; `lsdrive.py` lists the public Google Drive folder). No data file is present.
- Checkpoints: none.

## Question

Own component: the whole own chain (detection, `tools/track_players.py`, team, role, identity). Deciding measure: identity, team and role scores on the panorama video of the dataset against its ground truth (noting its grid quantisation and the interpolated ball). Threshold class F: it runs on our data and yields a result worth a follow-up, or becomes the standing external benchmark; otherwise keep own or not runnable.

## Method

Tried to obtain one panorama video with ground truth (a 4-minute challenge clip plus its `mot` or `gsr` file would be enough, a few hundred MB to 3 GB):

1. Hugging Face, anonymous: the dataset page and the file list are public, `README.md` downloads, but every data file (`mot/117093.txt`, `mot/clips/*.mp4`, `gsr/*`) answers HTTP 401 "Access to dataset atomscott/soccertrack-v2 is restricted. You must have access to it and be authenticated" (the API field `gated` is `auto`: an account has to log in and accept the dataset terms). The repository's own `scripts/download.sh` states the same ("Authentication (REQUIRED) ... request access to the dataset"). A Hugging Face token of the machine's user is stored in the standard cache location; it was not used: logging in and accepting a dataset's terms is a licence step the owner has to take, and this evaluation was not given that credential for the purpose.
2. Google Drive mirror named on the dataset landing page (public folder, listing works without login; folders `mot`, `gsr`, `videos`, `ball`, `bas`, `raw`): every file tried (mot clips, `mot/*.txt`, a `gsr` json, a `ball` npz, the mot README, `CHANGES_v1_1.md`) returns "Google Drive - Quota exceeded: Too many users have viewed or downloaded this file recently" both through `gdown` and through the direct `drive.usercontent.google.com` link. Tried at 18:03 and 18:11 local on 2026-12-11 and again at 11:35 local on 2026-12-12 with the same result.
3. No other mirror: web search found no Zenodo or Kaggle copy of version 2 (the Kaggle entry `atomscott/soccertrack` is the older version 1, a different data set: fisheye and drone footage).

Nothing could be measured, so no own detection or tracking was run, and the ground-truth format notes below come from the dataset card only (`README.md` on Hugging Face, `docs/` in the clone):

- Pitch coordinates: metres on 105 m x 68 m, origin at the centre circle; the research notes (not re-verified here) say the positions are quantised to a 1.05 m x 0.68 m grid, about 2 to 3 m inconsistent with the calibration, and the ball track is anchored at events and interpolated at constant speed between them (the dataset card says the same about the ball: "a reconstruction rather than a per-frame measurement"). So the data can only judge identity, team and role, not metric precision or the ball.
- Annotation form per half: pitch coordinates, jersey number, persistent player id, role and team side per frame; frame k of the annotation is frame k of the video (v1.2).

## Results

None. NOT RUNNABLE here, on access, not on method. What the owner (or a session that has the Hugging Face login) would do to run it, about two hours:

1. Accept the terms on the dataset page, then `hf download atomscott/soccertrack-v2 --repo-type dataset --include "mot/clips/117093.mp4" "mot/117093.txt" "gsr/117093/117093_1st.json" "raw/117093/*"` (about 3.5 GB; one match is enough to start, test matches M7 128057 and M9 132831 for the standing benchmark).
2. Cut the clip into the two-lens form `tools/video_io.py` expects, or feed the full-frame panorama through `tools/veo_detect.py` and `tools/track_players.py` with a calibration from the 65 supplied keypoints (the project has no loader for that calibration format; it is the part that costs the time).
3. Score track identity (HOTA/IDF1 style, as `detector_bench.py measure` does against Veo, here against `gsr`), team and role against the ground truth, remembering that the quantised grid sets a floor of about 0.5 m on position agreement.

## Migration cost

Not applicable to a replacement: this is a benchmark, nothing would replace own code. Adding it as the standing external benchmark would mean a loader for the `gsr` JSON (2.7 GB per half, to be streamed), a calibration reader for the supplied keypoints and distortion maps, and a scorer; no new runtime dependency in the product. Disk about 3.5 GB per match; no GPU needed beyond the existing detection.

## Decision

BLOCKED: awaiting the owner's acceptance of the dataset terms on Hugging Face. The data is gated behind a Hugging Face login with terms acceptance (HTTP 401 for every data file when anonymous), and the public Google Drive mirror refuses every file with "Quota exceeded" (tried three times over 17 hours; see Method). No measurement exists, so class F is not decided; the candidate remains a good-value external benchmark in principle (CC BY 4.0, 10 matches with identity, team and role) once access is given.

## Licence

Dataset: CC BY 4.0 (dataset card on Hugging Face and `LICENSE-DATA` in the clone); commercial use allowed with attribution; citation of the paper requested. Code: MIT (`LICENSE` in the clone; the GitHub API reports NOASSERTION, the file itself is MIT). Access: gated, needs a Hugging Face account that accepted the terms. No cost.
