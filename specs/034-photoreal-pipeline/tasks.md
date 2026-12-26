# Tasks — Photoreal figures from a panorama scene

Tests are part of every story (FR-004, FR-006). A story is finished when its files match the prototype's on three local scenes.

## Phase 1: Setup

- [x] T001 Document models, versions, licences and setup in docs/photoreal-models.md

## Phase 2: Foundational

- [x] T002 Read and check the scene file, paths and players in tools/figures/scene_file.py, tests in tests/test_figures_scene_file.py
- [x] T003 Run steps, skip finished ones, note failures in tools/figures/build.py, tests in tests/test_figures_build.py

## Phase 3: User Story 1 — own view per player (P1)

- [x] T010 [P] [US1] Lead one person tracked as two as one in tools/figures/join_tracks.py, tests in tests/test_figures_join_tracks.py
- [x] T011 [P] [US1] Virtual cameras and views in tools/figures/player_views.py, tests in tests/test_figures_player_views.py
- [x] T012 [US1] Body readings in the views in tools/figures/read_bodies.py
- [x] T013 [US1] Readings that belong to the player, at 25 per second in tools/figures/observations.py, tests in tests/test_figures_observations.py
- [x] T014 [US1] Compare with the prototype on three local scenes and note the result in the pull request

## Phase 4: User Story 2 — who is who (P2)

- [x] T020 [P] [US2] Measure traits in tools/figures/traits.py, tests in tests/test_figures_traits.py
- [x] T021 [P] [US2] Pair people between scenes in tools/figures/recognise.py, tests in tests/test_figures_recognise.py
- [x] T022 [US2] Best crops and hand-over to the image AI in tools/figures/best_views.py and tools/figures/who.py, tests in tests/test_figures_who.py
- [x] T023 [US2] Compare with the confirmed pairs of three local scenes

## Phase 5: User Story 3 — movement and ball (P3)

- [x] T030 [US3] Learned movement in tools/figures/learned_motion.py, tests in tests/test_figures_learned_motion.py
- [x] T031 [US3] Solve the movement in tools/figures/solve_motion.py, the rules without a GPU in tools/figures/motion_rules.py, tests in tests/test_figures_motion_rules.py
- [x] T032 [US3] Fill unseen stretches in tools/figures/fill_motion.py, tests in tests/test_figures_fill_motion.py
- [x] T033 [US3] Spacing and check in tools/figures/spacing.py and tools/figures/check.py, tests in tests/test_figures_check.py
- [x] T034 [US3] Ball in tools/figures/ball_rays.py, ball_flight.py, ball_ground.py, ball_path.py, tests in tests/test_figures_ball.py
- [ ] T035 [US3] Compare movement, check and ball with the prototype on three local scenes

## Phase 6: User Story 4 — figure from two pictures (P4)

- [x] T040 [US4] Colours from the video in tools/figures/colours.py, tests in tests/test_figures_colours.py (principle VII extended by the owner on 2026-12-26)
- [x] T041 [P] [US4] Cut out and pose of the pictures in tools/figures/cut_out.py and tools/figures/photo_pose.py, tests in tests/test_figures_cut_out.py
- [x] T042 [US4] Figure and fit in tools/figures/avatar.py and tools/figures/fit_figure.py
- [x] T043 [US4] Export for the browser in tools/figures/export_figure.py, tests of the file format in tests/test_figures_export.py
- [ ] T044 [US4] Look at rebuilt figures from eight angles beside the prototype's

## Phase 7: User Story 5 — watch the scene (P5)

- [x] T050 [US5] Scene description, surroundings and light in tools/figures/page_scene.py, surroundings.py, ground_picture.py, ball_look.py, tests in tests/test_figures_page.py, test_figures_ground.py, test_figures_surroundings.py
- [x] T051 [US5] Figure layer in web/app/lib/scene/splat/ with unit tests
- [x] T052 [US5] Page web/app/pages/photoreal.vue from the shared stage, texts in web/i18n/locales/
- [ ] T053 [US5] Compare the page with the video on three local scenes

## Phase 8: Polish

- [x] T060 Describe the pipeline in README.md

## Dependencies

Setup and foundational come first. US1 before all others. US2 and US3 are independent of each other. US4 needs the pictures of US2, its
export needs US3. US5 needs US3 and US4. T010 and T011, T020 and T021 can run in parallel. US1 alone is the smallest useful delivery.
