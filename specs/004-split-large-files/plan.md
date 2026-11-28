# Plan: Split Large Files

**Spec**: [spec.md](spec.md)

## Approach

1. **Reference first.** Before any change, the outputs of the unchanged version are saved: scene 705 in both modes
   (without Veo and with Veo) and nine views of the viewer from a headless browser (reproducible with
   `--use-angle=gl-egl`).
2. **Move verbatim.** Code is moved into named stages without changing the logic. Where state is shared, a small
   record carries it (`Run`, `Observed`, `Joints`, `Game`, `PoseResult`).
3. **Compare.** After each step the outputs are compared with the reference (`cmp`), the report texts line by line,
   the 2D joint points as arrays.
4. **Check statically.** `ruff --select F` on the changed Python files (undefined and unused names).

## Split

**`tools/veo_scene.py`** (73 lines, only flow and call):

| Module | Lines | Content |
|---|---|---|
| `scene_context.py` | 71 | Inputs and clock of a computation (`Run`) |
| `scene_boxes.py` | 277 | Chain boxes, assign Veo or own tracking, remove outliers, smooth |
| `scene_keypoints.py` | 311 | Joint points, search without a box, fill gaps, ground phases |
| `scene_positions.py` | 186 | Match state and own position |
| `scene_poses.py` | 137 | Pose per figure |
| `scene_output.py` | 98 | Writing the scene and report |
| `scene_util.py` | 68 | Pure array helpers (with tests) |

**`tools/pose_limits.py`** (424): The foot planting (`contacts`, `body_pace`, `step_plan`, `plant_feet`) is in
`tools/foot_planting.py` (212). `_runs` is public as `runs` because `pose_fit.py` uses it as well.

**`web/main.js`** (454): `track.js` (86, match data and poses), `stadium.js` (250, pitch, backdrop, goals),
`props.js` (49, number plate and ball), `looks.js` (53, video texture and shirt per player).

**`web/avatar.js`** (368): `avatar-body.js` (149, reshaping and dressing), `avatar-look.js` (105, video texture and shader).
The script version in the viewer goes up to 14, so that browsers do not load an old mix of cached files.

## Results

- `veo_scene.py`, both modes, scene 705: `tracks.bin`, `meta.json`, `poses/000.bin`, all 160 and 90 arrays of the
  2D joint points **bit-identical**; report texts equal except for one line (the search without a box came from the
  cache, which the reference run had only just created).
- `synth_poses.py` on the synthetic match: `meta.json` and all pose blocks bit-identical.
- Viewer: nine views pixel-identical.
- After splitting `pose_limits.py` and fixing the error below: scene 705 in both modes again **bit-identical** in all files and
  arrays, reports equal.

## Errors noticed during verification

- When moving the foot block out, I renamed `_runs` to `runs` but missed another call in `pose_limits.py`. The unit
  tests did not show it (this function has no test); only the run of `synth_poses.py` did
  (`NameError`). Afterwards: `ruff --select F` on all changed files, and the run of the scenes after the split
  of `pose_limits.py` was repeated.

## Known limits

- There are no unit tests for `web/*.js` and no local JS runtime. The views are the yardstick; paths they do not
  execute (playback, controls, first-person view) are checked only by reviewing the move and by a dedicated name check. No linter
  was available locally; a call of `bunx eslint` was denied and not worked around.
- The split began without a Spec Kit pass (spec, plan, approval) because the plan was already in feature 001 and the
  user gave a free hand. Spec, plan and tasks were added here afterwards.
