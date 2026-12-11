# Evaluation record: databallpy

## Candidate

- Source: https://github.com/Alek050/databallpy (PyPI `databallpy`)
- Pinned version: 0.8.1 (PyPI wheel; no commit pin)
- Checkpoint: none
- Environment: `data/work/eval/databallpy/venv` (Python 3.12.14, `uv venv --python 3.12`, `uv pip install databallpy`; CPU only,
  `CUDA_VISIBLE_DEVICES` empty)
- Scripts used (git-ignored): `data/work/eval/databallpy/run_dbp.py`, `data/work/eval/shared-metrics/own_metrics.py`,
  `compare_lib.py`, `synth.py`, `synth_run.py`, `synth_compare.py`

## Question

Own components: `tools/game_analysis.py` and `tools/player_rating.py` (the part that measures distance, speed and acceleration per
player). Deciding measure: per-player distance, top speed and acceleration against the own numbers on the same paths, and behaviour
on noisy video-derived paths. Threshold class S: same outputs within the tolerance of the measure and fewer own lines or special cases
removed; otherwise keep own.

`tools/game_analysis.py` (offside verdict from ball contacts, free shooting lane) measures nothing about distance or speed; databallpy
has no counterpart for the shooting lane, and its offside code is a private helper (`_remove_offside_players`) that drops players from a
column list using a `team_possession` column, not a verdict with involvement. So only the kinematic part of `tools/player_rating.py`
(`speeds`, `smooth`, distance, top speed, maximum acceleration in `stats_of`) is comparable.

Tolerance used (the register gives none; stated here, and the decision is the same with looser values): distance within 1 % per
player, top speed within 0.2 m/s, maximum acceleration within 10 %.

## Method

Inputs: the own-tracking scene folders `veo-szene-705-eigen` and `veo-szene-722-eigen` (in the main checkout's `web/data/`; 625 frames
at 25 fps; positions only, own tracking without Veo data). Per scene 23 players have the full 25 s of data (the other entities are not
seen at all, so these scenes contain no real gaps; the scene pipeline fills gaps, see `tools/scene_fill.py`).

1. Own numbers: `tools/player_rating.stats_of` per player (distance = sum of frame steps where both ends are seen, top speed = 98th
   percentile of the 0.5 s smoothed speed, maximum acceleration = 98th percentile of the 1 s window acceleration).
2. databallpy on the same paths: a `TrackingData` frame with columns `<id>_x`, `<id>_y` and `frame_rate=25`;
   `add_velocity`, `add_acceleration`, `get_covered_distance`. Two configurations: default (no filter) and Savitzky-Golay
   (velocity window 7, acceleration window 25). Top speed and maximum acceleration are taken as the 98th percentile of the
   library's speed and acceleration columns, the same statistic as the own one, because the library offers no such statistic itself.
3. Noise test with known truth (the real scenes are too clean to show it): 20 synthetic 25 s runs (speed 0.3 to 8 m/s, smooth turns),
   copies with independent position noise of 0.1, 0.2 and 0.3 m, and a copy with 0.2 m noise, 10 % of the frames removed in blocks of
   5 to 25 frames and one 3 m outlier frame. Truth: path length of the clean path (only over frames seen, in the gap case), 98th
   percentile of the exact speed, 98th percentile of the exact acceleration.

## Results

Real scenes, 23 players each, own against databallpy (median of the per-player difference; counts are players within tolerance):

| Scene | Configuration | Distance rel. diff (median, max abs) | Distance within 1 % | Top speed diff (median, max abs) | Top speed within 0.2 m/s | Max acceleration, candidate / own (median, range) | Acceleration within 10 % |
|---|---|---|---|---|---|---|---|
| 705 | default | -0.11 %, 5.62 % | 20 of 23 | +0.04, 0.70 m/s | 21 of 23 | 7.53 (2.73 to 16.48) | 0 of 23 |
| 722 | default | -0.11 %, 3.21 % | 21 of 23 | +0.04, 1.05 m/s | 20 of 23 | 4.64 (1.88 to 17.24) | 0 of 23 |
| 705 | Savitzky-Golay | -0.22 %, 9.91 % | 20 of 23 | +0.03, 0.66 m/s | 21 of 23 | 3.31 (1.51 to 6.05) | 0 of 23 |
| 722 | Savitzky-Golay | -0.12 %, 4.78 % | 21 of 23 | +0.02, 0.81 m/s | 21 of 23 | 3.06 (1.24 to 7.60) | 0 of 23 |

- Distance and top speed agree with the own values to a fraction of a percent for most players; the players outside 1 % are
  near-stationary ones (3 to 7 m in 25 s) where the absolute difference is at most 0.3 m, and the tracks with
  jumps (own top speed 9.1 and 12.5 m/s in scene 705; unfiltered maximum speed up to 26 m/s in scene 705 and 51 m/s in scene 722),
  where the unsmoothed library speed reacts to jumps that the own 0.5 s smoothing damps (differences up to 1.05 m/s).
- Maximum acceleration does not agree on any player in either configuration: the library gives the instantaneous (per frame, or
  window 25 filtered) acceleration, the own value is deliberately a 1 s window quantity that maps onto the profile range 2.0 to 5.5 m/s^2
  (`ACCEL_RANGE` in `tools/player_rating.py`). With library defaults the value is 4.6 to 7.5 times the own one and would saturate
  that scale.
- Real own tracks are already smooth: the white-noise estimate from second differences is 3 to 4 mm median per scene (worst player 34 mm).

Synthetic noisy paths (median over 20 runs; error against truth, in percent; acceleration as ratio to the exact 98th percentile):

| Case | Method | Distance error | Top speed error | Max acceleration ratio |
|---|---|---|---|---|
| no noise | own | +0.0 % | -0.6 % | 0.87 |
| no noise | databallpy default | +0.2 % | +0.0 % | 2.32 |
| no noise | databallpy Savitzky-Golay | +0.2 % | +0.0 % | 2.29 |
| noise 0.1 m | own | +46.1 % | +20.5 % | 0.82 |
| noise 0.1 m | databallpy default | +13.0 % | +32.3 % | 31.9 |
| noise 0.1 m | databallpy Savitzky-Golay | +2.9 % | +10.0 % | 3.14 |
| noise 0.2 m | own | +140.6 % | +89.2 % | 1.38 |
| noise 0.2 m | databallpy default | +46.6 % | +88.0 % | 62.9 |
| noise 0.2 m | databallpy Savitzky-Golay | +11.0 % | +28.8 % | 5.44 |
| noise 0.3 m | own | +245.1 % | +177.5 % | 2.01 |
| noise 0.3 m | databallpy default | +93.4 % | +148.9 % | 96.4 |
| noise 0.3 m | databallpy Savitzky-Golay | +23.9 % | +50.2 % | 7.59 |
| 0.2 m noise, 10 % gaps, 1 outlier | own | +144.6 % | +126.1 % | 2.30 |
| 0.2 m noise, 10 % gaps, 1 outlier | databallpy default | +47.1 % | +89.7 % | 66.4 |
| 0.2 m noise, 10 % gaps, 1 outlier | databallpy Savitzky-Golay | +12.2 % | +31.5 % | 11.0 |

Noise statement: differences of the real-scene distance and top speed are far below any noise the earlier comparisons name (the
README noise floor concerns coverage and purity, not these measures); the per-player spread is shown by the max column. The synthetic
runs are seeded (one seed, 20 runs per case; `synth_compare.py` prints the min to max over the runs, e.g. own distance error at 0.1 m
noise +41.2 to +52.8 %, databallpy Savitzky-Golay +2.1 to +4.0 %, so the ordering of the methods is the same in every run).

What this shows about gaps and jitter: neither the library nor the own code interpolates gaps. The library's gradient spreads each
NaN gap one frame to each side, so one more frame next to a gap is lost; the own step sum loses only the steps with a missing end. On
independent noise, the Savitzky-Golay configuration is clearly more robust than the own raw step sum (distance +2.9 % against +46 % at
0.1 m), but real own tracks are far cleaner than that (3 to 4 mm median against 100 mm) (measured; the source of the smoothness was not traced), so the advantage
does not show on the real scenes (-0.1 to -0.2 % median).

## Migration cost

- Files to change: `tools/player_rating.py` (`speeds`, `smooth`, the distance/acceleration part of `stats_of`, about 25 lines) and its
  tests. The own definitions (98th percentile of smoothed speed, 1 s window acceleration, sprint count, per-minute values, rating) would
  have to be rebuilt on top of the library's output, so no own line group disappears; `tools/game_analysis.py` is untouched.
- Dependencies added to the project environment: 10 packages not present in the project `.venv` (`databallpy`, `pandas`, `pandera`,
  `pyarrow`, `chardet`, `platformdirs`, `typeguard`, `typing-inspect`, `mypy-extensions`, `pytz`); the whole environment is 33 packages
  and 494 MB on disk (matplotlib, numpy, scipy already in the project).
- Requires data as a pandas frame with a fixed column convention, and its metadata pins `numpy>=1.26.4,<2.3.0` (Python below 3.14),
  `pandas>=2.1,<3`, `pandera>=0.29,<0.30`, `pyarrow<23`, `scipy<2`. `requirements-test.txt` pins `numpy==2.5.5`, so adopting databallpy in
  the project environment would force a numpy downgrade (or a separate environment); this was not tried.

## Decision

KEEP OWN: on real scenes distance and top speed agree within tolerance, but maximum acceleration differs by a factor of 1.2 to 17
per player (median 3 to 7.5), so the outputs are not the same, and no own lines would be removed because the own definitions must be
kept on top.

Trade-offs: the Savitzky-Golay differentiation of databallpy is more robust than the own raw step sum on strongly noisy paths (plus
2.9 % instead of plus 46 % distance at 0.1 m noise); this matters only if distances are ever computed on unsmoothed tracks, and the
same filter is available from `scipy.signal.savgol_filter` without the library. databallpy also offers pitch control, pressure and
possession features that were not measured here.

## Licence

MIT (`databallpy-0.8.1.dist-info/LICENSE`, copyright 2023 Alexander Oonk and Daan Grob). Permits commercial use and modification with
the licence text kept; no cost or action beyond the notice.
