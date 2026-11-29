# Plan: Feature 015 – Split and De-duplicate

## Packages (disjoint files; wave 1 in parallel, wave 2 after it)

| # | Package | Content |
|---|---|---|
| P1 | dead code (small) | `ball_carry.held_by` (+3 tests), dead constants `veo_feet.FEET`, `body_colour.COLOUR_W`, dead branch `detector_bench` isOpened check, unused imports in `kit_player`, `veo_colors`, `veo_feet` |
| P2 | `ball_motion` → `ball_motion` + `ball_output` | output track, gap closing (air bridge, raw rescue, bridge) move; `test_ball_motion` split; two misplaced classes go to `test_own_scene`; callers `scene_positions`, `scene_output` |
| P3 | `veo_looks` → `looks_surface`, `looks_texture`, `person_masks`, `looks_observe`, `veo_looks` | `SEGMENTS` becomes a `Segment` named tuple; `main` split into named steps; dedupe `tile_geometry` and mask lookup in `looks_eval`; new unit tests; unused locals in `looks_eval`, `photo_candidates` |
| P4 | `photo_ai_bench` → `image_api` + bench | OpenRouter client with ledger and limit moves to `image_api.py`; `photo_ai`, `kit_sheet`, `team_detect` import it; `cmd_plan` returns its extra count instead of a function attribute; unused imports |
| P5 | track file reader | `track_file.read_tracks` replaces eight readers (`game_analysis`, `player_rating`, `scene_finder`, `jersey_eval`, `scene_overlay`, `scene_positions`, `veo_ball`, `check_motion`); `jersey_eval`/`review_spots` cycle and duplicate `changes`; atomic reference write; `veo_ball.drop_static` removed |
| P6 | `looks_from_photo` → `photo_mapping`, `tile_repair`, `looks_from_photo` | after P3; `main` split; dedupe inside `main`; tests split |
| P7 | helpers into owners | `scene_util.unit`, `segments`, `box_iou`, `convolve_same` use; `synth_poses` skeleton topology; `pose_limits` dead `lying_pose`, `H_MIRROR`; `scene_fill` unused local; pose/track file constants; `MATCHSPACE_DEBUG` block removed |
| P8 | constants | `LENSES`, lens size, `VIDEO_FPS`/`OUT_FPS`, `HF_HOME` set lazily |

Left alone (different owner or change reason): the `_stamp`/`load_net`/`read_scene` pairs of `appearance` and
`jersey_reader`; the two `_gaps`; the two `boot_colour`; the `fill_gaps` pair; `prompt_for` pair; the two `compare_veo`;
the two `cmd_run`; `smoothstep`/`smooth`; `_crop` pair; `flush` pair; lens-half slicing and `cap.read()` loops; the
host-header guard (few lines, optional). `box_iou` is not left alone: P7 single-sources it (FR-005).

## Verification

Suite green; `ruff --select F` on touched files; `wc -l`; byte comparison of tool outputs on a scene before and after
(`veo_looks`, `looks_from_photo`, `ball_motion`, `veo_scene` in both modes).
