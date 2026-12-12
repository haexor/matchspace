# Evaluation record: kloppy

## Candidate

- Source: https://github.com/PySport/kloppy (PyPI `kloppy`)
- Pinned version: 3.19.1 (PyPI wheel; no commit pin)
- Checkpoint: none
- Environment: `data/work/eval/kloppy/venv` (Python 3.12.14, created with `uv venv --python 3.12`; installed with
  `uv pip install kloppy pandas polars`; pandas is needed for `to_df`, polars was installed for completeness and is not used)
- Scripts used (git-ignored): `data/work/eval/kloppy/run.py`, `compare.py`, `adapter.py`, `convert_kloppy.py`, `convert_metrica_kloppy.py`

## Reproducing the local harness

The harness scripts remain in the ignored evaluation directory. From a fresh checkout, create the Python 3.12 environment and install
`kloppy`, `pandas` and `polars` there. Reconstruct the scripts as follows: `run.py` loads both Metrica files with Kloppy and writes its
dataframe; `convert_kloppy.py` normalizes the Kloppy dataset to the comparison schema; `convert_metrica_kloppy.py` runs the own converter
through the same schema; `compare.py` reports field and position differences; `adapter.py` round-trips the own tracks to a Kloppy dataset.
Run the two conversion paths on `data/raw/metrica/game1_Home.csv` and `game1_Away.csv`, then run `compare.py` on their outputs. The record's
Method section describes the accepted fields and tolerances.

## Question

Own component: `tools/convert_metrica.py` (Metrica sample CSV to `matchspace-track`). Deciding measure: positions, frame rate,
coordinate frame and missing data against the own conversion, plus whether an adapter from the own track format to a kloppy dataset
is possible without losing what downstream tools need. Threshold class S: same outputs within the tolerance of the measure and fewer
own lines or special cases removed; otherwise keep own.

Tolerance used here: the own format stores 1 cm per unit, so one unit (1 cm) per coordinate is the tolerance of the measure.

## Method

Input: `data/raw/metrica/game1_Home.csv`, `data/raw/metrica/game1_Away.csv` (145,006 frames, 29 objects, Metrica sample, anonymised).
Metrica data is an external benchmark whose ground truth is its own (R6); no Veo data is involved.

1. Own conversion into a scratch folder:
   `python tools/convert_metrica.py data/raw/metrica/game1_Home.csv data/raw/metrica/game1_Away.csv data/work/eval/kloppy/out`
   (read back with `tools/track_file.py`).
2. kloppy load: `kloppy.metrica.load_tracking_csv(home_data=..., away_data=..., coordinates="metrica")` followed by
   `dataset.to_df(engine="pandas")`. Positions converted with `(v - 0.5) * 105` and `(v - 0.5) * 68` and compared per entity and frame with
   the own values (`compare.py`).
3. Prototype `convert_metrica_kloppy.py`: `tools/convert_metrica.py` with the CSV reading replaced by kloppy and the writer kept
   (same meta.json and tracks.bin layout). Compared byte for byte with the own output. The unit test fixture of
   `tests/test_convert_metrica.py` (two frames, one player) was also run through the prototype.
4. Adapter `adapter.py`: own scenes `veo-szene-705-eigen` and `veo-szene-722-eigen` (folders in the main checkout's `web/data/`, own
   tracking, not Veo) to a `kloppy` `TrackingDataset`, then `to_df`, then back to arrays, to check what survives.

## Results

| Measure | Own (`convert_metrica.py`) | kloppy 3.19.1 |
|---|---|---|
| Frames | 145,006 | 145,006 |
| Frame rate | 25 (from the time column) | 25 (`metadata.frame_rate`) |
| Periods | 1: frames 0-71267, 2: 71268-145005 | same (1 and 2, same switch frame) |
| Players / ball | 28 players + ball, ids `home-<n>`, `away-<n>` | 28 players + ball, ids `home_<n>`, `away_<n>` |
| Coordinate frame | metres, origin at centre, x along length, y up, ball z written as 0.0 when x/y present | normalised 0..1, origin bottom-left (the loader flips the raw y: raw 0.38709 gives 0.61291), pitch 105 x 68 from metadata, ball z empty |
| Missing values | marker -32768 (926,785 coordinate values) | NaN (926,785 values) |
| Missing mismatches | - | 0 |
| Position difference after scaling (3,278,389 compared samples) | reference | max 0.0071 m, mean 0.0038 m (this is the 1 cm quantisation of the own format) |
| Time to convert whole match | 8.1 s | 25.5 s load + 11.4 s `to_df` = about 37 s; prototype converter 41.6 s wall |
| tracks.bin of prototype vs own | reference | 1,330 of 12,615,522 values differ (0.0105 %), max 1 unit (1 cm), missing markers identical; meta.json byte-identical |
| Unit-test fixture through prototype | passes | converts (2 frames, 3 objects) |
| Own reading and conversion logic (lines of code, no comments or blanks) | 53 | 18 in the prototype (net 35 fewer; whole file 100 vs 41 code lines, but the 41 are written denser) |

Noise statement: the 1 cm differences come from float rounding in kloppy's y flip (1 - y) before the own quantisation, not from the data;
they are within the format's own resolution. There is no run-to-run noise (deterministic load).

Adapter feasibility (own track format to kloppy):

- Possible and loss-free for what a kloppy dataset can hold: players with team and jersey number (kloppy `Ground` is only home or away,
  so own teams `own` and `opponent` map to home and away), 2D positions, ball with height (`Point3D`), frame rate, periods, pitch size
  (custom metric coordinate system, centre origin). Round trip of the positions on scenes 705 and 722: maximum difference 0.0 m.
  The 625-frame scene gives a 625 x 101 dataframe.
- Not representable (no slot in kloppy): referees (dropped, 1 and 2 entities in the two scenes), player height values, and every
  further section of meta.json: `poses`, `looks`, `quality`, `bodyCollision`, `filled`, `motion`, `ballContacts`, `ballFlights`, `events`
  (kloppy has a separate event model, but the own contacts are not kloppy events without a mapping), pitch texture and backdrop.
  The downstream tools (`tools/game_analysis.py`, `tools/player_rating.py`, viewer) read meta.json and tracks.bin directly, so the
  adapter would only be an export for third-party libraries, never a replacement of the own format.

## Migration cost

- Files to change: `tools/convert_metrica.py` (replace `open_team`, `push`, `quantize` and the frame loop, about 53 lines, by about 18).
  `tests/test_convert_metrica.py` needs no change (the fixture passes through the prototype).
- Dependencies added to the project environment: 13 packages not present in the project `.venv`
  (`kloppy`, `pandas`, `lxml`, `pytz`, `sortedcontainers`, `aiohttp`, `aiosignal`, `aiohappyeyeballs`, `attrs`, `frozenlist`,
  `multidict`, `propcache`, `yarl`); the whole environment is 21 packages and 510 MB on disk (including pandas and polars).
  kloppy requires `fsspec[http]` (which brings the `aiohttp` chain), `lxml`, `python-dateutil`, `pytz` and `sortedcontainers`;
  pandas is an optional extra but needed for `to_df`.
- The converter becomes about 5 times slower (8 s to 41 s for one match, a one-off import).
- No change to `requirements-test.txt`, `flake.nix` or `web/package.json` was made by this evaluation; adopting would need them.

## Decision

KEEP OWN: the register threshold S is met literally (output equal within the 1 cm tolerance of the format, and about 35 own lines of
reading and conversion logic removed), but the migration is not worth it: the saving is 35 lines in a one-off sample importer, and it
costs 13 new packages and a 5 times slower run. Research rule R2: a small margin against a heavy dependency is decided by "as few
dependencies as possible". Revisit when a second data provider has to be read (then kloppy's readers and its dataset model pay off,
and databallpy/floodlight become reachable); the track-format-to-kloppy adapter is feasible as an export at that point.

Trade-offs for the owner to weigh against "as few dependencies as possible": the saving is 35 lines in a one-off importer of an
external sample (the own tracking comes from video, not from provider files); it costs 13 new packages including pandas, and a
5 times slower run. The real value of kloppy is its readers for many other providers (Tracab, Sportec, SkillCorner, Second
Spectrum and others) and the common dataset model that databallpy builds on; if no second provider is going to be read, keeping
`tools/convert_metrica.py` is the cheaper choice and this record's numbers support either. The adapter to kloppy is feasible as an
export only.

## Licence

BSD 3-Clause (`kloppy-3.19.1.dist-info/licenses/LICENSE`, copyright PySport, 2020). Allows commercial use and redistribution with
the copyright notice and disclaimer kept; forbids using the authors' names for endorsement. No cost or action beyond keeping the notice.
