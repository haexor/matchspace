# Feature 015: Split Large Files, Remove Duplication and Dead Code

**Status**: in implementation
**Reference**: Constitution ("Lines of code are a signal, not a rule": a file clearly over 500 lines MUST be split or
carry a documented reason and plan; "Duplication, abstraction": merge only real shared rules),
[Feature 004](../004-split-large-files/spec.md) (same approach, FR-001 is violated again)

## Background

Three hand-maintained files are over 500 lines (`tools/veo_looks.py` 791, `tools/looks_from_photo.py` 735,
`tools/ball_motion.py` 555) and `tools/photo_ai_bench.py` (494) is an API client that three production tools import
under a "bench" name. A review found 15 clusters of duplicated behaviour (identical or with one shared rule), five
dead functions, a few dead constants and one import cycle. `tools/veo_looks.py` has no unit test at all.

## Goal

Every hand-maintained file is at most 500 lines, split along responsibilities; each shared rule lives once, in the
module of the domain that owns it; dead code is gone. **Behaviour stays identical**: a pure refactoring.

## Non-goals

- No change of algorithms, thresholds or output formats.
- No generic utility dumping ground: shared code goes to the module that owns the concept.
- Files that merely look alike but have different owners and change reasons stay as they are (listed in the plan).
- The long stage functions without tests (`convert_veo.main`, `scene_fill.fill_scene`, `pose_fit.fit`,
  `scene_poses.fit_poses`, `track_players.track`) and `ball_motion.air_bridge` are not changed internally; they need
  golden-output tests first and are a later feature. Moving a function unchanged to another module is allowed:
  `air_bridge` moves as it is into `ball_output` (plan P2), which already has tests for it.

## Requirements

- **FR-001**: No hand-maintained source file is over 500 lines.
- **FR-002**: Moved functions keep their code; every moved pure function has a unit test (new where none existed:
  `looks_surface`, `looks_texture`, `person_masks`, `track_file`, the tile repair and photo mapping parts).
- **FR-003**: Tests move with the code they cover; a test file covers one module (the two classes of
  `test_ball_motion.py` that test `own_scene.attach_ball` move to `test_own_scene.py`; the `unittest.main()` guard of
  `test_photo_ai.py` stands at the end of the file).
- **FR-004**: Dependencies point one way without cycles; production tools do not import a command-line tool for a
  library function (`check_motion.load` stays a known exception, recorded in the plan).
- **FR-005**: Duplicates confirmed in the plan are merged into their owner: unit vector, runs of a mask, box IoU,
  tile geometry, mask lookup, skeleton topology, track-file reading, stable-person runs, lens names, lens size,
  video frame rate, atomic reference write, convolution.
- **FR-006**: Dead code listed in the plan is removed together with the tests that only pin it; code that a spec
  names as open work (`ball_eval.py`, `ball_reference.py`, `ball_events.assign`, `jersey_synth.make_sample`) stays.
- **FR-007**: Documentation and specs name the new modules; feature 004 FR-001 is updated.

## Success criteria

- **SC-001**: `wc -l` over `tools/*.py` and `web/*.js` (without vendor) shows no file over 500 lines.
- **SC-002**: The suite passes; tests are only moved or added, never weakened.
- **SC-003**: `ruff --select F` is clean on the touched files.
- **SC-004**: On a scene, the outputs of `veo_looks`, `looks_from_photo`, `ball_motion` and `veo_scene` are
  byte-identical before and after (`cmp`).

## Assumptions

- The split of a module keeps its command-line entry under the old file name, so documented commands stay valid.
