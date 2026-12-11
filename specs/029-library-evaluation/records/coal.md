# Evaluation record: coal

## Candidate

- Source: https://github.com/coal-library/coal (PyPI `coal`, Python bindings)
- Pinned version: `coal==3.0.3` (PyPI wheel, `libcoal==3.0.3`, `eigenpy==3.13.0`; no commit pin)
- Checkpoint: none
- Environment: `data/work/eval/coal/venv` (Python 3.14.7, `uv venv`; installed `coal`, `numpy==2.5.5`, `scipy==1.18.1`). CPU only.
- Scripts used (git-ignored): `data/work/eval/coal/compare_players.py` (between players), `stress.py` (synthetic), `compare_self.py` (within a
  player), `bench.py`, helper `compare_helpers.py`; outputs `players.out`, `stress.out`, `self.out`, `bench.out`

## Question

Own component: the distance queries of the body-volume code: `tools/collision_terms.py` (rows of the solver, through
`body_model.pair_depths`), `tools/body_model.py` (`pair_depths`, `depths`), `tools/segment_geometry.py` (segment distance) and
`tools/body_volumes.py` (12 capsules per player and `overlap`, used by `tools/contact_measure.py`). Deciding measure: signed distances
and contact patches within tolerance on the corrected scenes of feature 026, run time, lines replaced. Threshold class S: same outputs
within the tolerance of the measure and fewer own lines or special cases removed; otherwise keep own.

Own distance code, by lines (`def` to last line, docstring included): `segment_geometry.segment_distance` 22,
`segment_geometry.segment_distance_candidates` 16, `body_volumes.capsules` 4, `body_volumes.overlap` 17, `body_model._share` 3,
`body_model.pair_depths` 34, `body_model.depths` 24; together 120. `collision_terms.py` (277 lines) only calls them (`row_depths`) and
differentiates the result; its other 270 lines are the solver's terms, not distance code.

## Method

Two kinds of query exist in the project.

1. **Between players** (`body_volumes.overlap`, `contact_measure.events`): 12 volumes per player (head sphere, 11 capsules with a uniform
   radius per part); depth = sum of radii minus the distance of the two axes. In coal: `coal.Sphere` and `coal.Capsule(radius, length)`
   (note: coal's second argument is the full length of the cylinder part, not the half length) with a `Transform3s` per part (rotation
   built from the axis), `coal.distance` with `enable_signed_distance = True`; the signed distance is compared with
   `segment_distance(...) - (ra + rb)`. Inputs: all 15 scene folders listed below, joints from `gait_report.load_world` (ground position
   added), every pair of players whose pelvises are closer than `contact_measure.NEAR` (1.5 m), at most 1,000 (frame, pair) samples per
   scene drawn with a fixed seed; per sample all 144 part pairs are compared and the deepest pair is compared.
   Scenes (main checkout `web/data/`, all with a `bodyCollision` report of feature 026; the repository does not name the "15 corrected
   scenes", so these are 15 distinct built folders chosen here): `veo-szene-705`, `veo-szene-722`, `veo-szene-4928-luft`,
   `veo-szene-nah2-ki`, `veo-szene-nah-ki`, `veo-szene-wurf-ki`, `veo-szene-705-eigen`, `veo-szene-722-eigen`, `veo-szene-4928-eigen`,
   `veo-szene-nah-eigen`, `veo-szene-wurf-eigen`, `veo-szene-4928-koerper`, `veo-szene-nah-ki-body`, `veo-szene-nah-foto`,
   `veo-szene-wurf-foto`. Plus a synthetic stress set of 5 x 20,000 random capsule pairs: random, axes crossing, parallel, collinear
   overlapping, sphere against capsule.
2. **Within a player** (`body_model.pair_depths` and `depths`, the solver rows of `collision_terms.py`): tapered segments (a radius at each
   end and several stations per part, from the figure's `bodyModel` in `presets.json`), depth = radii interpolated at the closest points
   of the axes minus their distance, plus the garment term `extra`. Coal has no tapered capsule (its shapes are sphere, ellipsoid, box,
   capsule, cone, cylinder, convex hulls, meshes). Two substitutes were tried on the same segment pairs: a capsule with the mean of the two
   end radii, and the convex hull of two sampled spheres (120 points each, qhull inside coal). Inputs: 250 player-frames (two random
   frames per player of the scenes 705, 722, 4928-luft, nah2-ki, nah-ki, wurf-ki, players with a built figure), all forbidden part pairs
   (median 361 segment pairs per frame).

## Results

Between players, uniform capsules (the `body_volumes` volumes):

| Measure | Own | coal 3.0.3 |
|---|---|---|
| (frame, player pair) samples compared | 9,327 in 15 scenes, 144 part pairs each (1,343,088 signed distances) | same |
| Largest difference over all 144 cells of any sample | reference | 0.0000 (all cells within 1e-4 m; deepest-contact difference max 2.6e-13 m) |
| Samples with the deepest part pair identical | reference | 9,327 of 9,327 |
| Samples overlapping by more than 1 cm | 590 | 590 (same 590) |
| Synthetic 100,000 pairs (random, crossing axes, parallel, collinear, point against capsule) | reference | max difference 3.2e-13 m; 0 pairs above 1e-6; the overlap decision (distance below the sum of radii) agrees in every case |
| Run time per sample, 12 x 12 part pairs | 199 us (one vectorised numpy call) | 217 us for the 144 `coal.distance` calls, plus 1,580 us to build the 24 shapes and transforms from the joints (rotation of the axis, in Python) |
| Run time per 20,000 segment pairs (`bench.py`, shapes prebuilt for coal) | 6.65 ms (0.33 us per pair, one call) | 29.9 ms (1.49 us per pair); building the 40,000 shapes: 7.2 s (this ran while another job used the CPU, so the order of magnitude, not the digits, counts) |

So for uniform capsules coal's signed distance is the same as the own one (down to 1e-13 m), including the penetrating case where the axes
cross (coal reports minus the sum of radii, as the own formula does). This holds because the own formula for uniform capsules is exactly
the signed distance between two capsules.

Within a player, tapered segments (what the solver and the self-collision measure use):

| Measure | Own `pair_depths` | coal capsule, mean radius | coal convex hull of two spheres |
|---|---|---|---|
| Deepest depth per player-frame, difference to own: median / maximum | reference | 1.8 mm / 4.6 mm | 1.2 mm / 2.8 mm |
| Single segment pair, largest difference | reference | 22.4 mm | 21.1 mm |
| Player-frames whose deepest depth differs by more than 1 mm | - | 161 of 250 | 165 of 250 |
| Frames where "own depth above 1 cm" and "coal depth above 1 cm" disagree | 0 of 250 above 1 cm (corrected scenes) | 0 | 0 |
| Run time per player-frame (361 segment pairs) | 2.3 ms | 103 ms (shapes rebuilt per pair, the straightforward adapter) | 64 ms (hulls cached per segment) |
| Garment term `extra` (shirt and shorts cover, feature 027) | supported (added to the depth) | not expressible | not expressible |

The differences within a player are not errors of coal: the own depth is defined as "radii at the closest axis points minus axis
distance", which is not the distance between the two tapered solids; coal computes the latter (hull) or something coarser (capsule).
With a tolerance of 1 cm (`self_collision.TOLERANCE`) the decision never flipped on these 250 frames, but the per-pair values differ by
millimetres and, for single pairs, up to 2 cm, so the solver's residuals and the stored `bodyCollision` numbers would change.

Contact patches: coal can also return witness points and a normal (`DistanceResult.getNearestPoint1/2`, `normal`; `coal.computeContactPatch`),
but only one query at a time. The own `pair_depths` returns for all rows at once the shares s and t along both axes and a unit direction,
which the solver differentiates analytically (`collision_terms._overlap`); coal offers no batched query and no derivative.

Noise statement: distances are deterministic; run times are best-of-three or means over the sample and vary by tens of percent with the load
of the machine (a fit job ran in the background during part of the timing).

## Migration cost

- Lines replaced: at most `segment_geometry.segment_distance` (22 lines) in the uniform-capsule path (`body_volumes.overlap`). The
  adapter needed for that path (axis rotation, shape and transform construction, the 12 x 12 loop) took 23 code lines plus 2 for the request,
  more than the 22 it replaces, and `segment_distance` itself must stay: `body_model.pair_depths` (tapered, garment term, shares, normals)
  and the template build rely on it, and `tools/segment_geometry.py` is "numpy only: it also runs inside Blender's Python in the template build",
  where `coal` cannot be installed as a wheel. The tapered path (`pair_depths`, `depths`, `_share`, `segment_distance_candidates`: 77
  lines) cannot be replaced at equal values. Net own lines saved: none (about 25 more).
- Files and tests that would change in an adoption: `tools/body_volumes.py`, `tools/contact_measure.py`, `tests/test_body_volumes.py`,
  `tests/test_contact_measure.py`; for the tapered path additionally `tools/body_model.py`, `tools/collision_terms.py`,
  `tests/test_body_model.py`, `tests/test_collision_solver.py` and the shared fixture `tests/fixtures/body-model.json`, which keeps the
  viewer's `web/app/lib/scene/body-model.ts` equal to the Python formulas; the viewer would keep its own formulas, so the duplicated
  contract would not shrink.
- Dependencies added: 9 packages (`coal`, `libcoal`, `eigenpy`, `cmeel`, `cmeel-boost`, `cmeel-assimp`, `cmeel-octomap`, `cmeel-qhull`,
  `cmeel-zlib`); installed size 311 MB (`cmeel.prefix`, of which 184 MB are C++ headers and 120 MB libraries); numpy and scipy are already
  dependencies. Import and CPU use: not measured beyond the run times above.

The own solver stays in any case: coal only answers "how far apart are these two shapes". Everything that makes the body collision
correct is own and not a distance query: the touching table (`body_model.TOUCH`, parts that may meet at a joint), the garment term, the
window problem with its residuals and Jacobian rows, the bone-length, closeness, smoothness, standing-foot and joint-limit terms
(`collision_terms.py`, `collision_solver.py`), and the grip exceptions between players (holding a shirt, wrapping arms, pulling hair must
stay drawable; today only a player's own parts are corrected, and contact between players is measured, not removed). None of that is
in coal.

## Decision

KEEP OWN: for the 12 uniform capsules per player coal returns identical signed distances (largest difference 2.6e-13 m on 9,327 samples of
15 scenes and 100,000 synthetic pairs), so it is a correct tie in output, but it is 4.5 times slower per query without batching (1.49 us
against 0.33 us per pair), needs 1,580 us of Python per sample to build its shapes, would add nine packages and 311 MB, and the
adapter is longer than the 22 lines it would replace; the code that the solver really uses (tapered segments with the garment term,
shares and normals for the Jacobian) is not expressible in coal and differs by up to 4.6 mm in the deepest depth and 22 mm per pair with
the nearest substitutes. Class S: no fewer own lines, so own stays; the own solver with its touch table and grip exceptions stays in
every case.

## Licence

BSD-3-Clause (`coal-3.0.3.dist-info/licenses/LICENSE`: "Software License Agreement (BSD License)", Willow Garage, Open Source Robotics
Foundation, CNRS, INRIA; metadata `License-Expression: BSD-3-Clause`). Dependencies in the wheel set: eigenpy BSD-2-Clause, cmeel
BSD-2-Clause, cmeel-qhull (qhull `COPYING.txt`, file not opened), cmeel-boost BSL-1.0, cmeel-octomap BSD-3-Clause, cmeel-assimp BSD-3-Clause,
cmeel-zlib Zlib (all as stated in the package metadata). Nothing forbids our intended use; no cost or action.
