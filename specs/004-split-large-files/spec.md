# Feature 004: Split Large Files

**Status**: implemented and verified
**Reference**: Constitution ("Lines of code are a signal, not a rule": files well over 500 lines MUST be split or have a
documented reason together with a plan), [Feature 001, Complexity Tracking](../001-shirt-numbers/plan.md)

## Background

Four hand-maintained files were well over 500 lines. Feature 001 justified them and named a plan
("follow-up feature: split the scene evaluation into stages"); features 002 and 003 did not touch them.

| File | Lines before | Problem |
|---|---|---|
| `tools/veo_scene.py` | 902 | `main()` is a block of about 600 lines with seven stages |
| `web/main.js` | 856 | Loading, pitch, actors, appearance, controls and the frame loop in one file |
| `tools/pose_limits.py` | 617 | Joint limits and foot planting (its own step planner) |
| `web/avatar.js` | 614 | Mapping joints, reshaping and dressing the model, video texture including shader |

## Goal

Each of these files is split along real responsibility boundaries, not along line counts. **Behaviour stays
bit-identical**: this is a pure refactoring, not a feature.

## Non-goals

- No changes to algorithms, thresholds or output formats.
- No rework of the tests of features 001 to 003.
- Vendored files (`web/vendor/`) and generated files stay untouched.

## Requirements and success criteria

- **FR-001**: No hand-maintained source file is over 500 lines. *Achieved: largest file is 454 lines.* *Violated again by later features (`tools/veo_looks.py` 791 lines, `tools/looks_from_photo.py` 735, `tools/ball_motion.py` 555) and restored by [feature 015](../015-split-and-dedupe/spec.md): the largest file is now under 470 lines.*
- **FR-002**: The scene computation produces `tracks.bin`, `poses/`, `meta.json` and the 2D joint points
  bit-identically in both modes (without and with Veo). *Achieved, also after the split of `pose_limits.py`.*
- **FR-003**: The synthetic poses (`synth_poses.py`) stay bit-identical. *Achieved.*
- **FR-004**: The viewer shows nine reference views pixel-identically (overview of two scenes, top view, two
  close-ups of the body model, skeletons, simple figures, without controls, synthetic match). *Achieved.*
- **FR-004a**: The first-person view depends on the frame time and is not reproducible even in the reference; it
  was only checked for integrity.
- **FR-005**: Moved, purely computing functions get tests where there were none (`scene_util`, `scene_boxes`,
  `foot_planting`). *Achieved: 36 new tests.*
- **FR-006**: The README and the references in the documents match the new split.

## Assumptions

- "Bit-identical" is the yardstick because `veo_scene.py` has no tests and any silent deviation would change the
  quality of the scenes.
