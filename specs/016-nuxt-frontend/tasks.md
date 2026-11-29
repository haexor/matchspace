# Tasks: Feature 016

- [X] S0 Baseline screenshots with the current viewer (three scenes, three camera modes, with and without UI)
- [X] S1 Scaffold: Nuxt project, config, catalogue files, four stub pages, move of the nine scene modules, vendor removal
- [X] S2 Foundation: `track.ts`, `query.ts`, `lighting.ts`, `useThreeStage`, `useSceneAssets`
- [X] P1 [P] Match viewer page and components
- [X] P2 [P] Player page
- [X] P3 [P] Play page with `lib/play` and tests
- [X] P4 [P] Review page, `lib/review`, `review_server.py` and its tests
- [X] P5 [P] Python tools: `viewer_shot.py`, `avatar_bake.py` and tests
- [X] I1 Integration, documentation, comparison against the baseline
  - Pixel comparison against the baseline: scene rendering identical in free and follow mode, first-person differs slightly (frame-time dependent, as in feature 004 FR-004a); controls differ by design.
