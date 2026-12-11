# Evaluation record: floodlight

## Candidate

- Source: https://github.com/floodlight-sports/floodlight (PyPI `floodlight`)
- Pinned version: 1.2.0 (PyPI wheel; no commit pin)
- Checkpoint: none
- Environment: `data/work/eval/floodlight/venv` (Python 3.12.14, `uv venv --python 3.12`, `uv pip install floodlight`; CPU only,
  `CUDA_VISIBLE_DEVICES` empty)
- Scripts used (git-ignored): `data/work/eval/floodlight/run_fl.py`, `data/work/eval/shared-metrics/own_metrics.py`,
  `compare_lib.py`, `synth.py`, `synth_run.py`, `synth_compare.py` (shared with the databallpy record)

## Question

Own components: `tools/game_analysis.py` and `tools/player_rating.py` (the part that measures distance, speed and acceleration per
player). Deciding measure: the same measures as the databallpy record: per-player distance, top speed and acceleration against the own
numbers on the same paths, and behaviour on noisy video-derived paths. Threshold class S: same outputs within the tolerance of the
measure and fewer own lines or special cases removed; otherwise keep own.

`tools/game_analysis.py` (offside verdict from ball contacts, free shooting lane) has no counterpart in floodlight (its models are
distance, velocity, acceleration, metabolic power, centroid, convex hull, nearest mate or opponent and Voronoi space control; the only
"offside" text is in the DFL event reader). Only the kinematic part of `tools/player_rating.py` is comparable.

Tolerance used (the register gives none; stated here, and the decision is the same with looser values): distance within 1 % per
player, top speed within 0.2 m/s, maximum acceleration within 10 %.

## Method

Inputs: the own-tracking scene folders `veo-szene-705-eigen` and `veo-szene-722-eigen` (in the main checkout's `web/data/`; 625 frames
at 25 fps; positions only, own tracking without Veo data). 23 players per scene have the full 25 s, the other entities are not seen
at all, so the scenes contain no real gaps (the scene pipeline fills them, `tools/scene_fill.py`).

1. Own numbers: `tools/player_rating.stats_of` per player (distance = sum of frame steps where both ends are seen, top speed = 98th
   percentile of the 0.5 s smoothed speed, maximum acceleration = 98th percentile of the 1 s window acceleration).
2. floodlight on the same paths: `XY(array of shape frames x 2 players, framerate=25)`, then `DistanceModel`, `VelocityModel`,
   `AccelerationModel` with `fit(xy, difference="central")` (the documented recommendation) and `difference="backward"`. Distance is
   the NaN-safe sum of `distance_covered()`; top speed and maximum acceleration are the 98th percentile of the model's velocity and
   acceleration, the same statistic as the own one (the library offers no statistic of its own).
3. Noise test with known truth: identical to the databallpy record (20 synthetic 25 s runs, independent noise 0.1, 0.2 and 0.3 m, and
   a case with 0.2 m noise, 10 % gap frames in blocks of 5 to 25 and one 3 m outlier frame); floodlight run with the central
   difference.

## Results

Real scenes, 23 players each, own against floodlight (median of the per-player difference; counts are players within tolerance):

| Scene | Difference | Distance rel. diff (median, max abs) | Distance within 1 % | Top speed diff (median, max abs) | Top speed within 0.2 m/s | Max acceleration, candidate / own (median, range) | Acceleration within 10 % |
|---|---|---|---|---|---|---|---|
| 705 | central | -0.11 %, 5.62 % | 20 of 23 | +0.04, 0.70 m/s | 21 of 23 | 2.99 (1.85 to 13.25) | 0 of 23 |
| 722 | central | -0.11 %, 3.21 % | 21 of 23 | +0.04, 1.05 m/s | 20 of 23 | 2.14 (1.25 to 6.73) | 0 of 23 |
| 705 | backward | 0.00 %, 0.00 % | 23 of 23 | +0.09, 0.73 m/s | 21 of 23 | 6.03 (2.98 to 53.02) | 0 of 23 |
| 722 | backward | 0.00 %, 0.00 % | 23 of 23 | +0.07, 1.21 m/s | 20 of 23 | 4.90 (2.25 to 16.74) | 0 of 23 |

- The backward difference reproduces the own distance exactly (it is the same step sum). The recommended central difference is 0.1 %
  shorter on median because it measures the chord over two frames; the players beyond 1 % are near-stationary ones (3 to 7 m in 25 s,
  absolute difference at most 0.3 m).
- Top speed agrees for 20 to 21 of 23 players within 0.2 m/s. The players outside it are 2 in scene 705 (own top speed 9.1 and 12.5 m/s,
  i.e. tracks with jumps; unfiltered maximum speed up to 26 m/s in that scene) and 3 in scene 722 (own top speed 6.4, 6.7 and 9.0 m/s;
  unfiltered maximum up to 51 m/s on another track); the differences there are 0.2 to 1.2 m/s, because the 98th percentile of an
  unsmoothed speed reacts to jumps that the own 0.5 s smoothing damps.
- Maximum acceleration disagrees for every player: the library returns the frame-by-frame acceleration with no filter (2 to 6 times
  the own 1 s window value, up to 53 times on single tracks). The own value is deliberately a 1 s quantity that maps onto the profile
  range 2.0 to 5.5 m/s^2 (`ACCEL_RANGE` in `tools/player_rating.py`); the library values would saturate it.
- floodlight has no smoothing, no sprint count and no per-minute or rating logic, so none of that can be dropped from the own code.
- Run time of all three models for both scenes: 4 ms (central), 3 ms (backward).

Synthetic noisy paths (median over 20 runs; error against truth in percent; acceleration as ratio to the exact 98th percentile):

| Case | Method | Distance error | Top speed error | Max acceleration ratio |
|---|---|---|---|---|
| no noise | own | +0.0 % | -0.6 % | 0.87 |
| no noise | floodlight central | +0.2 % | +0.0 % | 1.00 |
| noise 0.1 m | own | +46.1 % | +20.5 % | 0.82 |
| noise 0.1 m | floodlight central | +13.0 % | +32.3 % | 21.2 |
| noise 0.2 m | own | +140.6 % | +89.2 % | 1.38 |
| noise 0.2 m | floodlight central | +46.6 % | +88.0 % | 32.8 |
| noise 0.3 m | own | +245.1 % | +177.5 % | 2.01 |
| noise 0.3 m | floodlight central | +93.4 % | +148.9 % | 43.3 |
| 0.2 m noise, 10 % gaps, 1 outlier | own | +144.6 % | +126.1 % | 2.30 |
| 0.2 m noise, 10 % gaps, 1 outlier | floodlight central | +47.1 % | +89.7 % | 33.0 |

Noise statement: the real-scene differences in distance and top speed are small compared with the per-player spread (max column);
the synthetic runs are seeded (one seed, 20 runs per case; `synth_compare.py` prints min to max over the runs, which keeps the
ordering of the methods in every run).

Behaviour on noisy video-derived paths: floodlight has no filter and no gap handling. A missing value makes the central difference
NaN for itself and for one frame on each side; `distance_covered` and the cumulative sum then skip those frames (the sum is NaN-safe),
so the distance is not interpolated, like the own step sum. On jitter it does better than the own raw step sum for distance (+13 %
against +46 % at 0.1 m noise, because the two-frame chord cancels part of the jitter) but worse for top speed and far worse for
acceleration. The real own tracks are far cleaner than the synthetic noise (white-noise estimate 3 to 4 mm median per scene, worst player 34 mm, against
100 mm) (measured; where the smoothness comes from in the pipeline was not traced), so on the real scenes these differences do not appear.

## Migration cost

- Files to change: `tools/player_rating.py` (`speeds`, `smooth`, the distance/acceleration part of `stats_of`, about 25 lines) and its
  tests. The own definitions (98th percentile of smoothed speed, 1 s window acceleration, sprint count, per-minute values, rating)
  would remain and need the library's output reshaped into them, so no own line group disappears. `tools/game_analysis.py` is untouched.
- Dependencies added to the project environment: 6 packages not present in the project `.venv` (`floodlight`, `pandas`, `h5py`,
  `iso8601`, `lxml`, `pytz`); the whole environment is 18 packages and 340 MB on disk (numpy, scipy, matplotlib already in the project;
  numpy 2.5.5 is accepted, the metadata pins `numpy>=2.1.1,<3`, `pandas<3`, `scipy<2`, `matplotlib<4`, `lxml<6`).
- Data must be wrapped in its `XY` object (array of x/y columns per player); no change to the own track format is needed.

## Decision

KEEP OWN: distance (backward difference) and top speed agree within tolerance on real scenes, but maximum acceleration disagrees for
every player (2 to 6 times the own value, median), and nothing of the own code is removed because the own definitions have to stay on
top of the library's raw series.

Trade-offs: floodlight is small and fast, and its numpy range already fits the project pin, but it supplies only unfiltered
differentiation; the possible follow-up value is in models that were not measured here (metabolic power, Voronoi space control,
convex hull, centroid), none of which the register asked for.

## Licence

MIT (`floodlight-1.2.0.dist-info/LICENSE`, copyright 2021 floodlight-sports). Permits commercial use and modification with the licence
text kept; no cost or action beyond the notice.
