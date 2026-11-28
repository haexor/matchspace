# Tasks: Split Large Files

- [X] T001 Save the reference: scene 705 without and with Veo, nine viewer views.
- [X] T002 Split `veo_scene.py` into stage modules (`scene_*.py`), switch `line_check.py` to `scene_positions`.
- [X] T003 Tests for `scene_util` and `scene_boxes` (24 tests).
- [X] T004 Compare scene 705 in both modes: bit-identical.
- [X] T005 `foot_planting.py` out of `pose_limits.py`; make `runs` public; adapt callers (`scene_poses`, `synth_poses`, `pose_fit`).
- [X] T006 Tests for `foot_planting` (12 tests); compare `synth_poses.py` before and after: bit-identical.
- [X] T007 `ruff --select F` on the changed Python files.
- [X] T008 Compare scene 705 again in both modes after splitting `pose_limits.py`: bit-identical.
- [X] T009 Split `web/main.js` (`track.js`, `stadium.js`, `props.js`, `looks.js`), compare views: pixel-identical.
- [X] T010 Split `web/avatar.js` (`avatar-body.js`, `avatar-look.js`), compare views: pixel-identical.
- [X] T011 Update the README and the references in `specs/001-shirt-numbers/plan.md`.
- [ ] T012 PR.
