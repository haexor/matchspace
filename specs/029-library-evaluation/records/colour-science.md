# Evaluation record: colour-science

## Candidate

- Source: https://github.com/colour-science/colour (PyPI `colour-science`)
- Pinned version: 0.4.7 (PyPI wheel, 8.6 MiB; no commit pin)
- Checkpoint: none
- Environment: `data/work/eval/colour-science/venv` (Python 3.14.7, `uv venv`; installed `colour-science==0.4.7`, `numpy==2.5.5`,
  `opencv-python-headless==5.1.0.95`, plus `scipy==1.18.1`, `msgpack`, `pillow` only so that the own modules `tools/fidelity_measure.py`,
  `tools/skin_video.py` and `tools/looks_calibrate.py` can be imported; same versions as `requirements-test.txt`). CPU only.
- Script used (git-ignored): `data/work/eval/colour-science/compare.py` (output in `compare.out`)

## Question

Own component: the own colour maths of `tools/looks_calibrate.py`, `tools/skin_video.py` and `tools/fidelity_measure.py`. Deciding
measure: same Lab and CIEDE2000 values on a set of colours within 0.01 dE, and lines replaced. Threshold class S: same outputs within
the tolerance of the measure and fewer own lines or special cases removed; otherwise keep own.

Own colour maths found (lines are from `def` to the last line of the function, docstring included):

| Own code | Lines | Candidate call |
|---|---|---|
| `fidelity_measure.ciede2000` (vectorised Sharma, Wu, Dalal 2005) | 27 | `colour.delta_E(a, b, method="CIE 2000")` |
| `looks_calibrate.srgb_to_linear`, `linear_to_srgb` | 3 + 3 | `colour.models.eotf_sRGB`, `eotf_inverse_sRGB` |
| `skin_video.luminance` (L* to Y), `lightness` (Y to L*) | 4 + 4 | `colour.luminance`, `colour.lightness` (`method="CIE 1976"`) |
| `skin_video.lab_to_rgb`, `fidelity_measure.to_lab`, Lab conversions in `looks_calibrate.py` | 4, 4, 3 call sites | all go through `cv2.cvtColor` (not own maths); `colour.XYZ_to_Lab` etc. is the alternative |

## Method

Inputs: 182 Lab colours (150 random in L 0-100, a and b in -90..90, plus 32 edge cases: black, white, neutral greys, chroma 0 and 1e-9,
very high chroma 100, hue wrap at 0 and 180 degrees with a or b of plus and minus 0.001 and 0.0001, tiny and near-100 L, the skin table
of `tools/skin_video.py`, the two Sharma extremes). 374 pairs: each colour against a shuffled partner, each colour against itself,
and the 10 published Sharma pairs of `tests/test_fidelity_measure.py`. Plus 213 sRGB colours (200 random, 13 edge cases: black, white,
primaries, grey 1, 10, 11, 128, 254) for the sRGB to Lab path, 209 Lab colours for Lab to sRGB, 508 values for each transfer function and
506 for L* and Y. 1,000,000 random pairs for the run time.

Own functions are imported from `tools/` unchanged; candidate functions are called with default settings (D65, CIE 1931 2 degree
observer for Lab).

## Results

| Measure | Own | colour-science 0.4.7 | Difference |
|---|---|---|---|
| CIEDE2000, 374 pairs incl. edge cases | reference | same | max 0.0 (bitwise equal; 0 pairs above 1e-9); symmetric in both |
| CIEDE2000 vs the 10 published Sharma values | max error 4.1e-5 | max error 4.1e-5 | equal (publication rounds to 4 decimals) |
| CIEDE2000, 1,000,000 random pairs | 1.0-1.2 s | 1.2 s | max difference 0.0, 0 pairs above 0.01 |
| NaN in the 374 pairs | 0 | 0 | - |
| `srgb_to_linear` and `linear_to_srgb` | reference | `eotf_sRGB`, `eotf_inverse_sRGB` | max 0.0 |
| `luminance` (L* to Y) and `lightness` (Y to L*) | constants 0.008856 and 903.3 | exact CIE constants 216/24389 and 24389/27 | max 3.6e-8 in Y, 3.3e-5 in L* |
| `skin_video.lab_to_rgb` (cv2) vs `XYZ_to_sRGB` of `Lab_to_XYZ` | reference, 8-bit result | rounded to 8 bit | 4 of 627 channel values differ by one level, maximum 1 level (continuous maximum 0.51 level) |
| sRGB to Lab: `cv2.cvtColor(..., COLOR_RGB2Lab)` (what the project uses) vs `XYZ_to_Lab(sRGB_to_XYZ(...))` | reference | D65 | dE00 mean 0.088, median 0.089, maximum 0.254 (at rgb 145, 123, 110); 207 of 213 colours above 0.01; dL, da, db mean 0.088, 0.077, 0.075 |
| sRGB to Lab, 1,000,000 pixels | 0.006 s | 0.571 s | candidate about 95 times slower |

A hand computation with the published constants of the cv2 sRGB matrix and white point agrees with colour-science within 0.012 dE00
and not with cv2 (0.258), so the cv2 offset is a property of cv2's float Lab (not of the white point choice); its cause was not
investigated further.

Noise statement: all numbers are deterministic (no sampling in the candidate); the only variation is run time (best of three runs).

So the CIEDE2000 and transfer-function code give identical values to the candidate: a tie in output. The only measurable difference is
that the project's Lab values come from OpenCV and differ by 0.09 dE00 on average (up to 0.25) from the textbook conversion that
colour-science implements; the own measures (`fidelity_measure.py` colour columns, `looks_eval.py`) compare render and video Lab values
that both go through the same cv2 conversion, so this offset cancels in their differences, but switching the conversion would shift every
stored baseline number slightly and cost 95 times the time per image.

## Migration cost

- Files to change: `tools/fidelity_measure.py` (remove `ciede2000`, 27 lines; call sites in `tools/looks_calibrate.py` line 171 and
  others), `tools/looks_calibrate.py` (remove 2 functions, 6 lines), `tools/skin_video.py` (remove 2 functions, 8 lines);
  `grep` finds 38 lines that use `ciede2000`, `srgb_to_linear`, `linear_to_srgb`, `lab_to_rgb`, `luminance` or `lightness`
  (calls and a few mentions) in 17 files of `tools/` and `tests/`. Tests that pin these functions: `tests/test_fidelity_measure.py` (Sharma pairs),
  `tests/test_looks_calibrate.py`, `tests/test_looks_calibrate_skin.py`, `tests/test_looks_calibrate_video.py`, `tests/test_skin_video.py`.
- Lines replaced: 41 lines of own function bodies (27 + 6 + 8), minus about 3 thin wrapper lines to keep the call signatures: net about
  38 lines fewer. The 4 `cv2.cvtColor` Lab sites cannot be replaced without the 95-fold slowdown and the 0.09 dE00 shift.
- Dependencies added: 1 package (`colour-science`; numpy is already pinned, scipy and others are optional and not needed for these
  functions). Installed size: 94 MB for the package directory (322 MB for the whole test venv, which is mostly OpenCV 79 MB and numpy
  56 MB). Import time: 0.89 s against 0.11 s for numpy alone (about 0.8 s more at every tool start that imports it). It also emits
  `ColourUsageWarning` messages at import when scipy or matplotlib are missing.

## Decision

KEEP OWN: the candidate gives the same values to the last digit (CIEDE2000 difference 0.0 on 374 pairs and 1,000,000 random pairs, transfer
functions 0.0, L* and Y within 3e-5), so there is no quality difference; it would remove about 38 own lines but add a 94 MB dependency
with an 0.8 s import for 0.1 s of arithmetic of our own, and it cannot replace the OpenCV Lab conversion (0.09 dE00 offset, 95 times
slower). Tie within the tolerance of the measure under class S, so the own code stays.

## Licence

BSD-3-Clause (`colour_science-0.4.7.dist-info/licenses/LICENSE`, "Copyright 2013 Colour Developers", metadata `License: BSD-3-Clause`).
Nothing forbids our intended use; no cost or action.
