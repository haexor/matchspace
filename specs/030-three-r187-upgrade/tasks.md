# Tasks: Three r187 Upgrade

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/blind-compare.md](contracts/blind-compare.md), [quickstart.md](quickstart.md)

**Tests**: the code changes get tests first (the plan and the spec's edge cases ask for them); the blind tool gets unit tests.

**Rules that apply to every task**: work only in this worktree; the blind set and every render live under `data/work/blind-030/` (git-ignored, shows minors, never uploaded); no dependency other than the two three versions;
the assistant does not state or hint which side of a pair is better, nor describe a measured difference, before the owner's verdicts are in (FR-013); Node and pnpm only inside `nix develop`; every file at most 500 lines;
conventional commits, no agent mention.

## Format: `[ID] [P?] [Story] Description`

## Phase 1: Setup

- [x] T001 Install the web dependencies in the worktree (`nix develop --command bash -c 'cd web && pnpm install'`) and record the baseline on three 0.170.0: `pnpm test` (575 tests), `typecheck`, `lint`, `generate`; keep the old build as a copy under `data/work/blind-030/builds/old/` (a copy of `web/.output/public`)
- [x] T002 Create `data/work/blind-030/` and set the old build's fidelity baseline: `tools/fidelity_report.py veo-szene-nah-ki --moments 80 --quality standard --set-baseline` (and the same for `veo-szene-722` at its reference moment from `specs/029-library-evaluation/records/three-r187.md`)

## Phase 2: Foundational (blocks the user stories)

- [x] T003 Raise `three` and `@types/three` to 0.187.0 in `web/package.json` and update `web/pnpm-lock.yaml`; run the checks and list what breaks (expected: 3 tests, typecheck errors in `postfx.ts`)
- [x] T004 [P] Write the failing test for the new direct-diffuse text in `web/app/lib/scene/skin-light.test.ts` (matched line `reflectedLight.directDiffuse += irradiance * diffuseBRDF * ( 1.0 - F );`, transmission term `material.diffuseContribution`) and a test that the patch throws when the matched text is absent (US1, edge case)
- [x] T005 [P] Write or adapt the test for the AO visibility hook in `web/app/lib/scene/postfx.test.ts`: objects that do not occlude are hidden from the AO pass and restored afterwards; `SMAAPass` is built without arguments

## Phase 3: User Story 1 - the viewer runs on the new version without regressions (P1)

**Independent test**: all checks pass; console is clean on both reference scenes; effects switch on and off.

- [x] T006 [US1] Adapt `web/app/lib/scene/skin-light.ts` (`DIFFUSE_LINE` match, replacement line, transmission term) until T004 passes
- [x] T007 [US1] Adapt `web/app/lib/scene/postfx.ts` (visibility hook for the new `GTAOPass` internals, `SMAAPass` construction, `setSize` typing) until T005 passes
- [x] T008 [US1] Run `pnpm test`, `typecheck`, `lint`, `generate`; at least 575 tests pass; fix what else breaks without weakening a test
- [x] T009 [US1] Run `tools/viewer_shot.py` on both reference scenes for one minute each, then inspect the browser console including warnings (the script only captures errors); remove every warning from a removed or deprecated three feature (the shadow constant is T012)
- [x] T010 [US1] Switch each effect (cloth, outline, id pass, stadium, AO, anti-aliasing, grade, film) on and off at quality high, standard and low with `?quality=` and check that each still draws (`viewer_shot.py --query`); note any change

## Phase 4: User Story 3 - soft shadows keep their quality (P2)

- [x] T011 [US3] Read the r187 shadow source in `web/node_modules/three/src/` and write in `research.md` what `PCFShadowMap` and `VSMShadowMap` do now (R2); do not change code yet
- [x] T012 [US3] Replace the removed default at `web/app/composables/useThreeStage.ts:96` with the chosen type, document the choice in a one-line comment; adapt its test if one asserts the old constant; no console warning remains (T009 rerun)

## Phase 5: User Story 2 - the owner judges every visible change blind (P1)

**Independent test**: the blind set contains pairs for every change, controls, neutral names; the owner judges before the key is revealed.

- [x] T013 [P] [US2] Write `tests/test_blind_compare.py` for the rules in [contracts/blind-compare.md](contracts/blind-compare.md): neutral names and no metadata, balanced sides under a seed, controls indistinguishable in the page, same size per pair, `reveal` refuses with a missing verdict, numbers read only by `reveal`
- [x] T014 [US2] Write `tools/blind_compare.py` (`build` and `reveal`, under 300 lines, OpenCV for re-encoding, the page as one static HTML string) until T013 passes
- [x] T015 [US2] Render the old and new pairs with `viewer_shot.py --build` at 1200x800 and zoom steps for: full picture (both scenes), close skin and jersey and shorts, close player shadow, distance shot (edges and occlusion), grain and cloth off; plus clips (`--clip --page compare`) for shadow and edge motion; plus two control pairs (old against a second old render); flag extra pairs from a difference map above 24 levels
- [x] T016 [US2] For each scene, collect fidelity colour difference, changed-pixel shares, console warnings and frame time into `data/work/blind-030/numbers.json` without reading them aloud. Set the old build as baseline with `fidelity_report.py --quality standard --moments 80 --set-baseline`, then run `fidelity_report.py --quality standard --moments 80 --against baseline` on the new build to hold settings constant and isolate the Three.js upgrade (T018 may add frame-time results)
- [x] T017 [US2] Build the blind set (`blind_compare.py build`), check by hand that no name, text or metadata shows the side, and hand `data/work/blind-030/blind/index.html` to the owner with no description of the pairs
- [x] T018 [P] [US4] Frame time: interleaved old and new builds on the NVIDIA card, `--prime --headed --no-vsync --windows 5`, three rounds, machine free, 029's method; add to `numbers.json` (not to be read aloud before the reveal)
- [x] T019 [US2] After the owner returns `verdicts.json`: run `blind_compare.py reveal`, write `look-decision.md` (verdicts per change translated through the key, then the numbers, then the controls; no images) in this folder, and tell the owner the result
- [x] T020 [US2] For every change the owner prefers in the old rendering: restore it with a global, switchable adjustment (constitution VII and X), rebuild only those pairs and run a second blind round (T015 to T019 for the changed pairs)

## Phase 6: User Story 4 - frame time and dependencies stay as they are (P2)

- [x] T021 [US4] Check the frame-time numbers against the threshold (new within +10 % of old) after the reveal; check `git diff main -- web/package.json web/pnpm-lock.yaml requirements-test.txt flake.nix flake.lock` holds only the two three lines and their lock entries; record both in `look-decision.md`

## Phase 7: Polish

- [x] T022 Run the full checks once more (`pnpm test`, `typecheck`, `lint`, `generate`, `python -m unittest tests.test_blind_compare`); no absolute `/home/...` path and no image in the commit
- [x] T023 Add a line to `specs/029-library-evaluation/summary.md` or the README noting that feature 030 adopted three r187 and that Spark can now be taken up (follow-up feature)
- [ ] T024 Push the branch and open the pull request from `030-three-r187-upgrade` to `main` (no squash, conventional commits, no agent mention); the description lists the owner's verdicts per change (words only, no images)

## Dependencies

- T001, T002 first. T003 blocks everything else. T004 and T005 before T006 and T007. T008 after T006, T007. T009, T010 after T008.
- T011, T012 after T008; T012 before T015 (the shadow type is part of the new build).
- T013 before T014; T014 can run in parallel with T006 to T012 (independent files). T015 needs T008 to T012 and T014. T016 and T018 after T015's builds. T017 after T015 and T014.
- T019 needs the owner's verdicts; T020 after T019; T021 after T019; T022 to T024 last.

## Parallel opportunities

- T004 and T005 (different test files); T013 beside T006 to T012; T018 beside T015 to T017 only if no other load runs on the machine (frame time needs a quiet machine).

## MVP

User Story 1 with the code fixes (T003 to T010) is the smallest change that can be merged by itself in principle, but the owner's blind judgement (User Story 2) is required before merge (SC-007).
