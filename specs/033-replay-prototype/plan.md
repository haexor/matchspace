# Implementation Plan — Five-second replay prototype

**Branch** `033-replay-prototype` · **Date** 2026-12-20 · [Specification](spec.md)

## Summary

Export the second close play as a private comparison. Put original footage beside a reconstruction from the recording position. Match the baseline and corrected side views exactly, add a low following shot and a detailed still. Run validation on a single stride and a still before committing rendering time to full clips. Keep the source files and default viewer unchanged.

## Technical Context

Python 3.12, NumPy, OpenCV, Playwright, built Three.js viewer, Blender 5.2.3 with Cycles and FFmpeg on the local workstation. Use the existing environment. Budget 125 frames at 25 fps per film with a 1280 × 720 target and at least 1920 × 1080 for the still. Measure render time and peak resource use on representative frames before choosing samples. Use CPU if the local GPU is busy. Keep resumable intermediate files and media under ignored `data/work/replay-033/`. Use anonymous synthetic fixtures in unittest and a separate local visual run.

## Constitution Check

Checked before research and after design against both project constitutions.

- I, II and VII. Use the local video, own tracking and measured appearance. Keep uncertain events labelled, unknown identities empty and AI images unchanged. The calibrated pose supplies the recording position.
- III, IV and V. Keep complete figures in the action and continuous ball motion. Check joint ranges and floor contact, protect ball interactions, retain close challenges and avoid blanket collision separation. Report pre-existing defects separately. Reject impossible candidate poses.
- VI. One home play with the original evidence for comparison.
- VIII. English project files and switches. No new application interface or user-facing strings.
- IX and X. No remote processing. Keep motion corrections and offline effects switchable independently of the web viewer.
- spaex. Use the registered local worktree, frozen Graphify snapshot and named Spec Kit workflow. Separate tests, no private media, credentials or machine paths in Git. Review plan and shared change before implementation. No policy exceptions.

## UI Building Blocks

design: this feature has no user-facing UI, nothing to check.

## Reuse

### Reused as it is

- `tools/check_motion.py:137` loads stored tracks and pose slots. `tools/gait_measure.py:61`, `tools/scene_util.py:38`, `tools/collision_solver.py:105` and `tools/joint_ranges.py:69` supply support detection, intervals, leg IK and range checks.
- `tools/veo_camera.py:125` and `:80` provide the calibration and projection. `tools/video_io.py:8` reads source footage. `tools/kit_player.py:42` and `:67` read kit colours and individual variants where measurable.
- `tools/viewer_shot.py:100` and `:55` provide the local server and browser settings. `web/app/pages/index.vue:136` exposes the figures. `web/app/lib/scene/template.ts:303` drives complete dressed figures via `web/app/lib/scene/pose-driver.ts:241`.

### Extended

- Extract the matrix deformation from `tools/avatar_mesh.py:87` into a shared operation in that file. Keep the existing `AvatarMesh.posed(f, entity)` lookup and result for all appearance tools. The offline exporter can supply the same inputs for each dressed surface without a texel map. The original caller becomes `return skin_surface(self.rest, self.rest_n, self.skin_i, self.skin_w, d, self.to_world)` after its frame lookup. Saves about 18 duplicated lines. Verify parity on synthetic matrices.

### New

- `tools/replay_motion.py` evaluates bounded support corrections, flight and fixed-pair measurements on final poses. The existing gait shaper and foot placement operate before final grounding. No new leg solver.
- `tools/replay_export.py` coordinates clip selection, validation, local cache and source comparison. `tools/scene_reference.py:68` exports a single lens from time zero and would clip the action. `tools/avatar_bake.py:24` requires a single legacy mesh and its texture coordinates. The new exporter uses the viewer directly for the multi-surface template.
- `tools/replay_render.py` builds the offline pitch, clothing, lights, cameras and animation in Blender. `tools/template_build.py:96` launches an asset build and `tools/fidelity_render.py:45` captures the web canvas. Neither builds an offline animated scene.
- Separate tests in `tests/test_replay_motion.py`, `tests/test_replay_export.py` and a skinning parity test in `tests/`. Existing gait and avatar tests do not exercise this export.

## Project Structure

### Documentation

`specs/033-replay-prototype/` contains the specification, plan, research, data model, command contract, validation guide and later the task list and results.

### Source Code

Keep the offline tools in `tools/` and tests in `tests/`. Leave the live viewer, source scenes and tracking pipeline unchanged.

## Delivery sequence

1. Confirm inputs, hashes, source timing and action. Exercise the shared skinning code on a test mesh.
2. Generate paired poses. Require less pivot drift on the same pairs, plausible flight and no additional joint violations. Compare the ball and boot before and after.
3. Render a diagnostic frame at each angle, measure cost and inspect clothing, foot contact and shadows. Refine the lighting, turf, kit and framing.
4. Render all views and comparison, validate duration and sampled frames, record observations and unresolved limitations. Keep visual acceptance separate from numerical checks.
