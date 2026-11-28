# Tasks: Best Scenes in Front of the Camera

Plan: [plan.md](plan.md), Spec: [spec.md](spec.md). Format: `- [ ] Tnnn [P] [USn] Description with path`. `[P]` = can run in parallel.

## Phase 1: Foundation

- [x] T001 Worktree `../matchspace.worktrees/005-beste-szenen`, branch, spec, plan.
- [x] T002 Fetch the match list and the panorama address for 2026-11-01 through the read-only access (nothing of it in the repository).
- [x] T003 Compute the close zone and pixel sizes from the camera model (plan, table).
- [x] T004 Preselection from the base match (rough sketch) and fetch seven 45 s sections under `data/raw/veo/2026-11-01/scenes/`.
- [ ] T005 Graphify query on ball path, reference and review (check for reuse), note the result in `research.md`.

## Phase 2: US1 - Scene finder (P1)

- [x] T006 [US1] `tests/test_scene_finder.py`: window formation, merging overlapping windows, close-zone measure, scores rise with proximity and ball share.
- [x] T007 [US1] `tools/scene_finder.py`: preselection from the base match (ball in close zone, player at the ball, change of pace) in windows; merging.
- [x] T008 [US1] `tools/scene_finder.py`: own scoring per section from person detection and own ball path (ball share, ball carrier's height, ball size, participants, seam).
- [x] T009 [US1] Evaluate the seven sections (`veo_detect.py`, `veo_ball.py`), ranking `ranking.json` with still frames, check the numbers against SC-001.
- [x] T035 [US1] Ball search improved: resting ball (`rest_fill`) and local follow-up search in crops (`tools/ball_gapfill.py`), origin per frame in `source`; tests `tests/test_ball_gapfill.py`, `tests/test_veo_ball.py`. Measurement with hidden frames: 91 % found again, median error 0.3 px. False hits (orange marking, hand) are dropped via the white share (`tools/ball_look.py`) and fixed locations.
- [ ] T010 [US1] Show the result to the user (still frames, numbers), choose three to five scenes together.
- [ ] T011 [US1] README: section "Finding best scenes" with calls (without credentials).

## Phase 3: US2 - Reference for ball contacts (P2)

Decision of the user (2026-11-24): The user marks once for the chosen scenes (and later at most for
retraining or with a new camera), not before every match. To keep the effort low, the ball mode shows the
automatically detected contacts as suggestions to confirm or reject and to correct the time.

- [x] T012 [US2] `tests/test_ball_reference.py`: save, load, re-find after a new evaluation, no names and images in the file.
- [x] T013 [US2] `tools/ball_reference.py`: format (bound to video time, so no re-finding needed; player only as a box, no names and images).
- [x] T014 [US2] Contact suggestions from the ball path (kinks, change of pace) in `tools/ball_events.py` (basic stage, refined in phase 4); built before the ball mode.
- [ ] T015 [US2] Ball mode in the review tool: `web/review/ball.js`, additions in `index.html`, `review.css`, `tools/review_server.py`. Confirm/reject suggestions, correct time, set contact anew, body part, pass, shot, loss, gain, "Ball nicht erkennbar" (ball not recognisable).
- [ ] T016 [US2] Mark the chosen scenes together with the user; time it (SC-002: at most about 10 minutes per scene). Plus the plausibility check without a reference (change of pace only at contacts with a nearby foot); Veo's pass and possession data only as a second opinion.

## Phase 4: US3 - Ball and ball carrying (P3)

- [x] T017 [US3] `tests/test_ball_physics.py`: parabola fit on synthetic rays (known height), rolling with friction, bouncing, too short a flight stays "unknown".
- [x] T018 [US3] `tools/ball_physics.py`: flight, rolling, bouncing, height from the throw parabola.
- [x] T019 [US3] `tests/test_ball_events.py`: contacts, passes, shots on synthetic paths with known contacts.
- [x] T020 [US3] `tools/ball_events.py`: events with time, player (`assign`) and confidence; body part follows with the joint points at the contact (T030). `tools/ball_motion.py` ties together physics, camera and contacts.
- [x] T021 [US3] `tools/ball_eval.py`: time error, found and invented contacts, player and body part, height error (SC-003, SC-004).
- [x] T022 [US3] `tools/ball_motion.py`: ball path from physics between the events, flag "inferred"; dribbling with distance between touches.
- [ ] T023 [US3] Connection in `scene_output.py` and `own_scene.py` (ball path with height and flag; `attach_ball` only without detected contacts); viewer colours inferred sections and shows the height. *State 2026-11-28: the ball path with height is connected (`scene_positions.py`, `scene_output.py`); the flag "inferred" is computed and stored in `.ball3d.npz` but reaches neither `meta.json` nor the viewer.*
- [ ] T024 [US3] Measurement on the marked scenes, report with the values reached and honest limits.

## Phase 5: US4 - Textures from the closest frames (P4)

- [ ] T025 [US4] `tests/test_match_looks.py`: selection by player height, averaging, shirt number only on a confident reading.
- [ ] T026 [US4] `tools/match_looks.py` and change of the frame selection in `tools/veo_looks.py`.
- [ ] T027 [US4] Build textures for the players of the chosen scenes, compare with the scene texture (resolution, sharpness, number).

## Phase 6: US5 - Movement at the contact (P5)

- [ ] T028 [US5] Check the licences of possible motion sources, extend `research.md` (use nothing without a check).
- [ ] T029 [US5] `tests/test_duel_events.py` and `tools/duel_events.py`: duel and foul from the paths.
- [ ] T030 [US5] Joint points at the contact in full resolution (crops), swing window without foot planting, fit at the contact (`pose_fit.py`, `foot_planting.py`).
- [ ] T031 [US5] Compare a shot scene and a duel scene with the video, penetration check.

## Phase 7: Wrap-up

- [ ] T032 Refactoring safety: compare scenes 705 and 722 and the nine viewer views before and after the changes.
- [ ] T033 Update README, plan and tasks, set the spec status.
- [ ] T034 Open the PR.
