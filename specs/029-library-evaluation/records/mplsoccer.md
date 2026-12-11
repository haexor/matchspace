# Evaluation record: mplsoccer

## Candidate

- Source: https://github.com/andrewRowlinson/mplsoccer (PyPI `mplsoccer`)
- Pinned version: 1.8.1 (PyPI wheel; no commit pin)
- Checkpoint: none
- Environment: `data/work/eval/mplsoccer/venv` (Python 3.12.14, `uv venv --python 3.12`, `uv pip install mplsoccer`; CPU only,
  `CUDA_VISIBLE_DEVICES` empty)
- Script and output (git-ignored): `data/work/eval/mplsoccer/heat.py`, `heatmap_scene705.png`, `heatmap_metrica_game1.png`

## Question

Own component: own plots, if any. Deciding measure: feasibility of per-player graphics, here one player heatmap drawn from a scene.
Threshold class F: it runs on our data and yields a result worth a follow-up feature (or becomes the standing external benchmark);
otherwise keep own or not runnable.

Check for an own plot, before installing anything: `graphify query "heatmap pitch plot"` returns only unrelated nodes (the `pitch`
fields of `web/app/components/fidelity/FidelitySummary.vue`, test helpers, and "Heatmaps (n, 17, H, W)" of the keypoint network in
`tools/veo_keypoints.py`, which are neural-network keypoint maps). `graphify query "player position map top-down pitch drawing 2D"`
finds only the viewer's `topView()` camera in `web/app/lib/scene/match-camera.ts` (a 3D camera position, not a 2D plot). `grep -rliE
"heat ?map|density"` over `tools`, `tests` and `web/app`, and `grep -rn "import matplotlib|from matplotlib"` over `tools`, `tests` and
`web` find no heatmap and no matplotlib use (only an image-difference "heat map" colouring in `tools/fidelity_crops.py` and a spectral
density term in `tools/motion_smoothing.py`). So there is no own pitch or heatmap plot to compete with; this is a feasibility record only.

## Method

1. Own-tracking scene `veo-szene-705-eigen` (folder in the main checkout's `web/data/`, 625 frames at 25 fps, pitch 90.0 x 55.0 m
   taken from its `meta.json`), the player with the longest path (`own-1001`, 98.5 m): positions read with `tools/track_file.py`,
   shifted from the centre origin to the corner origin that mplsoccer expects (`x + length/2`, `y + width/2`).
2. Pitch: `Pitch(pitch_type="custom", pitch_length=..., pitch_width=...)` (our pitches are not 105 x 68), `bin_statistic` with 12 x 8 cells,
   counts divided by the frame rate so each cell shows seconds, `heatmap` plus a 1 Hz scatter of the path.
3. Same code on the Metrica sample match (`data/work/eval/kloppy/out`, the own conversion of `data/raw/metrica/game1_*.csv`), player
   `home-9`, whole match (145,006 frames, 21 x 14 cells), to see what a heatmap shows when there is enough time.

## Results

| Input | Points | Draw and save time | Outcome |
|---|---|---|---|
| Scene 705, `own-1001`, 25 s | 625 | 0.38 s | correct pitch of 90.0 x 55.0 m with markings and goals, heatmap and path on it; the path lies in the left half as in the tracks; maximum 5.6 s per cell |
| Metrica game 1, `home-9`, whole match | 145,006 | 0.32 s | correct 105 x 68 m pitch; cells up to 150 s; the typical heat map picture |

- Both images were opened and looked at: markings, aspect and the player's positions are right (the white dot in the right half of
  the scene image is the right penalty spot of the pitch drawing, not a track point).
- The heatmap of a 25 s scene is a handful of cells of a few seconds each: it shows the path, not a habit. A heatmap says something
  only for minutes of data, i.e. for a whole match; the own pipeline produces short scenes today (the whole-match own tracking is
  not part of this evaluation), so the result is real but the use is later.
- Noise statement: not applicable; the output is a drawing, with no run-to-run variation (deterministic binning).

## Migration cost

- Files to change: none for the feasibility; a follow-up would add a small tool such as `tools/player_heatmap.py` (about 30 lines as
  in `heat.py`) writing a PNG from `tools/track_file.py` data.
- Dependencies added to the project environment: 3 packages not present in the project `.venv` (`mplsoccer`, `pandas`, `seaborn`);
  `matplotlib`, `numpy`, `scipy`, `pillow` and `requests` are already there. The whole environment is 20 packages and 329 MB.
- Limits: it produces static matplotlib images on the server side. The viewer and the planned app (Nuxt, mobile) would draw their
  graphics in the browser, where mplsoccer cannot run, so it fits reports and exports, not the viewer. What it saves over plain
  matplotlib is mainly the pitch markings; the binning is `numpy` work that is a few lines either way.

## Decision

KEEP OWN: it runs on our data in under half a second and the result is correct, but threshold F asks for a result worth a follow-up
feature, and today it is not: there is no own plot to replace, a heatmap of a 25 s scene says little, and it adds 3 packages and only
produces static server-side images. Revisit when whole-match own tracking exists and per-player pages should show heatmaps.

Trade-offs: the follow-up is only worth it once whole-match own tracking exists (a heatmap of a 25 s scene says little), it adds 3
packages (pandas and seaborn are the weight), and it cannot serve the web viewer. The owner decides whether a PNG report for players
is wanted at all; a plain matplotlib drawing of the pitch would cost about 40 more own lines and no new package.

## Licence

MIT (`mplsoccer-1.8.1.dist-info/licenses/LICENSE`, copyright 2025 Anmol Durgapal and Andrew Rowlinson). Permits commercial use and
modification with the licence text kept; no cost or action beyond the notice.
