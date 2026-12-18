# Tasks: Figure and Face Quality

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/gallery.md](contracts/gallery.md), [contracts/records.md](contracts/records.md), [quickstart.md](quickstart.md), [reuse.md](reuse.md)

**Tests**: the shared tools (`tools/blind_pairs.py`, `tools/frame_time_pair.py`, the gallery shot list) get unit tests first; the `template.ts` split is guarded by the existing tests and a pixel comparison; every visible step has its blind round as its acceptance test.

**Scope of this list**: Phases 1 to 3 (prepare and inventory) and Phases 6 to 7 (final comparison, polish) are fully specified here. **The improvement steps (Phases 4 and 5) are a loop**: the tasks T022 to T029 below define it once; one copy of it is appended for each weakness the owner confirms in T021, in the owner's order. No step is built before T021 is done.

**Rules that apply to every task**: work only in this worktree; every image, contact sheet, crop, render and clip lives under `data/work/figure-face-031/` (git-ignored, shows minors, never uploaded, never attached to a PR, never sent to an external service); the repository gets text, ids and numbers only; the assistant does not state or hint which side of a pair is better, nor describe a measured difference, before the owner has judged it (FR-006); no paid call and no rented card without an approved limit; no new dependency; every file at most 500 lines; Node and pnpm only inside `nix develop`, stills and frame time outside it on the NVIDIA card (`env -u PLAYWRIGHT_BROWSERS_PATH -u PLAYWRIGHT_GL_LIBRARY_PATH .venv/bin/python ... --prime --headed`); do not stop processes this session did not start (kill by exact PID); conventional commits, no agent mention; push and PR only through the `haexor` account.

## Format: `[ID] [P?] [Story] Description`

## Phase 1: Setup

- [x] T001 Install the web dependencies in the worktree (`nix develop --command bash -c 'cd web && pnpm install'`); give the worktree a private copy of the two reference scenes `veo-szene-nah-ki` and `veo-szene-722` in `web/data/` and a link `web/models` to the main checkout's (both git-ignored, as in feature 030, so baselines set here never touch the owner's); record the baseline of the start state: `pnpm test` (count), `pnpm typecheck`, `pnpm lint`, `pnpm generate`, and `.venv/bin/python -m unittest discover -s tests -t .` (without `-s tests -t .` the `tests/live` modules fail to import, 22 errors that are no test failure); baseline on 2026-12-18: 585 web tests, 1776 Python tests, all green
- [x] T002 Freeze the start state: copy `web/.output/public` to `data/work/figure-face-031/builds/start/` (the "old" side of every later round and of the final comparison)
- [x] T003 Set the fidelity baseline from the start build on the private scene copy: `tools/fidelity_report.py veo-szene-nah-ki --moments 80 --quality standard --set-baseline` and the same for `veo-szene-722` (same moments as feature 030's baseline); keep the numbers in `data/work/figure-face-031/numbers-start.json`, not read aloud

## Phase 2: Foundational (blocks the user stories)

- [x] T004 [P] Write the failing tests `tests/test_blind_pairs.py` for [contracts/gallery.md](contracts/gallery.md) (`tools/blind_pairs.py`): a shot list renders each shot with both builds, controls are a second render of the old build, the manifest is accepted by `tools/blind_compare.py build`, `numbers.json` is written but never printed, malformed shot list exits 2, a blank render exits 1
- [x] T005 Write `tools/blind_pairs.py` (the loop of `specs/030-three-r187-upgrade/render_pairs.py` generalised to a shot list and two build folders, `render_shot` also used by the gallery) until T004 passes
- [x] T006 [P] Write the failing tests `tests/test_frame_time_pair.py`: builds alternate (old, new, old, new), the JSON holds every run, the output states only whether the runs are valid, an invalid run is reported
- [x] T007 Write `tools/frame_time_pair.py` (the run of `specs/030-three-r187-upgrade/frame_time.py` generalised) until T006 passes
- [x] T008 Reduce `specs/030-three-r187-upgrade/render_pairs.py` and `specs/030-three-r187-upgrade/frame_time.py` to calls of the two tools (their shot lists stay); a dry call or test shows that feature 030's shot list still yields the same manifest structure as before
- [x] T009 Split `web/app/lib/scene/template.ts` (exactly 500 lines): move `eyeMaterial`, `browColour`, the hair material passes, the skin material hookup and `typicalColour` into the new `web/app/lib/scene/template-materials.ts`, behaviour unchanged; `template.ts` ends at or below 400 lines; every existing test passes with the same count as T001
- [x] T010 Prove the split invisible: build the split version, render the same ten shots with the start build and the split build through `tools/blind_pairs.py` (no blind set, no owner), compare against the noise floor of feature 030 (0.17 % of pixels above 24 levels between two renders of the same build); record the numbers in `data/work/figure-face-031/numbers-split.json`; if above the noise floor the split is wrong and is fixed before anything else
- [ ] T011 (waits for the NVIDIA card: Hermes uses it; the Intel GPU does the renders meanwhile, frame time is only valid on the NVIDIA card) Measure the start frame time on the NVIDIA card with `tools/frame_time_pair.py --old data/work/figure-face-031/builds/start --new data/work/figure-face-031/builds/start --scene veo-szene-nah-ki --out data/work/figure-face-031/numbers-start.json` (a build against itself, standard quality, 5 windows, 3 rounds) so the noise of the measure is known; store it in `numbers-start.json`

**Checkpoint**: the shared tools exist with tests, `template.ts` has room, the start state is frozen with baselines.

## Phase 3: User Story 1 - the inventory (P1) 🎯 first deliverable, mergeable alone

**Goal**: the owner knows what exactly looks wrong and why, and has confirmed the order of the steps.

**Independent test**: the gallery exists locally with measurements, `inventory.md` has every weakness with cause, place of cause, gain, effort and judging method, and the owner has marked each weakness.

- [x] T012 [P] [US1] Write the failing test `tests/test_gallery_shots.py`: the shot list in `specs/031-figure-and-face-quality/gallery.py` is well formed, covers D0, D1, D2, D2n, D3 and D3q ([research.md](research.md) R3), standing and moving, both scenes, both teams, at least one goalkeeper and one long-sleeved player, and every player id exists in the scene data
- [x] T013 [US1] Write `specs/031-figure-and-face-quality/gallery.py` (the shot list `SHOTS` and the command of [contracts/gallery.md](contracts/gallery.md), rendering through `tools/blind_pairs.render_shot`) until T012 passes; choose the players from the scene data: both teams, light and dark skin, hair colours, goalkeeper, long sleeves, faces of the individual-face players of `veo-szene-nah-ki` and standard faces in `veo-szene-722`
- [x] T014 [US1] Render the gallery on the Intel iGPU (NVIDIA busy; 90 shots, 0 failed) from the start build into `data/work/figure-face-031/gallery/`, read the browser console for every shot (warnings included), and check each image has content; fix shots that are blank or framed wrong
- [ ] T015 [P] [US1] Measure per distance and write the numbers into the Measurements part of `inventory.md`: pixel height of player and head in each render (currently pending in `gallery.json`), face map size per individual-face player (`web/data/veo-szene-nah-ki/faces/`), skin map sizes and which maps exist, vertex and triangle counts of head, hair, garments, boots, texture sizes, materials and draw calls per figure (script `specs/031-figure-and-face-quality/measure.py`, read-only, no external call)
- [x] T016 [P] [US1] What the video can supply: for the D0 moments render next to the real video crop with `tools/look_compare.py` (crops stay under `data/work/figure-face-031/video-supply/`), measure head height in video pixels at the panorama and the close scene, and write the "What the video can supply" part of `inventory.md`
- [x] T017 [US1] Read the contact sheets (several players per sheet, per distance, standing and moving) against the fixed checklist of [research.md](research.md) R4 (skin shading and texture, eyes, hair, brows, face shape, ears, neck seam, head size and silhouette, proportions, hands, feet, shirt fabric and folds, edges, how the figure reads at D0) and write one block per weakness in `inventory.md` as in [contracts/records.md](contracts/records.md): where seen (shot ids), distances, cause, place of cause, expected gain, effort, how it will be judged; weaknesses that look resolution-bound go to "Open from the start". The list is my observation offered for the owner to confirm; it makes no claim of quality
- [x] T018 [US1] Privacy and path check before committing: nothing under `data/` is staged, no image file under `specs/031-figure-and-face-quality/`, `git grep -n "/home/" -- specs/031-figure-and-face-quality tools web/app` finds nothing; commit `inventory.md` and `measure.py`
- [x] T019 [US1] Hand the owner the contact sheets (local paths) and `inventory.md`; ask for the mark per weakness (seen / not seen / seen but different, in the owner's words) and for any weakness not on the list; do not rank or characterise anything beyond what is written in the inventory
- [x] T020 [US1] Write the owner's marks into `inventory.md`, build the Ranking from them (research R4: gain over effort, ties to faces), state in the Ranking which weaknesses depend on the video resolution at D0 (R8), tell the owner the resulting order and ask for the go-ahead for Phase 4 and 5
- [ ] T021 [US1] **Stop point.** Open the pull request for Phases 1 to 3 (branch `031-figure-and-face-quality` to `main`, no squash, conventional commits, no agent mention; description: tools, split, inventory result in words, no images) through the `haexor` account; after the owner's go-ahead, append the step loop below once per confirmed weakness

## Phases 4 and 5: User Stories 2 (faces, P1) and 3 (figures, P2) - the step loop

The loop is written once here; per weakness one copy is appended below this heading with the real weakness id, files and switch. Faces come before figures when the owner's marks tie. **Each copy is one reversible increment** (a commit series or PR of its own).

- [ ] T022 [US2/US3] Step S<nn> design: name the weakness (`W<nn>`), the switch that turns the step on and off (the previous look stays the default until the verdict, constitution X), the files, the gates; re-read the "Extended" entry of [reuse.md](reuse.md) first; a new module over 80 lines gets its own file; anything touching `template.ts` stays at or below 400 lines
- [ ] T023 [US2/US3] Write the failing unit tests for the step (vitest in `web/app/lib/scene/<module>.test.ts` or unittest in `tests/test_<tool>.py`): the switch off gives the previous result, the switch on gives the new, a template or shader text match that stops matching fails loudly (as `skin-light.ts` does)
- [ ] T024 [US2/US3] Implement the step until T023 passes; the template figure rebuild (Blender, Nix, long) is delegated to a subagent and the owner is told first when the machine is needed; no committed absolute path, no image, no secret
- [ ] T025 [US2/US3] Gates before the round, read as pass/fail only: `pnpm test` (count not lower), `typecheck`, `lint`, `generate`; console clean on both scenes; pose, penetration, self-collision and motion checks (`viewer_shot.py --penetration`, `tools/check_motion.py`, `joint-range-check`) not worse; fidelity colour for shirt, shorts and skin against the baseline within noise (`fidelity_report.py --against baseline`); frame time with `tools/frame_time_pair.py` within +10 % (above that the step ships only as a switchable effect off by default); the numbers are stored, not read aloud
- [ ] T026 [US2/US3] Blind round: a shot list of 8 to 12 real pairs over the distances where the step can show and at least four players of different teams and skin tones, clips for anything touching shading, hair or cloth, plus 2 controls; `tools/blind_pairs.py` then `tools/blind_compare.py build`; check by hand that no name, text or metadata shows the side; hand the owner `data/work/figure-face-031/<step>/blind/index.html` with `tools/blind_compare.py serve`, no description of the pairs
- [ ] T027 [US2/US3] After the verdicts: `tools/blind_compare.py reveal`; apply the rule of [research.md](research.md) R5 (new better in more than half of the real pairs, old better in none of a distance group, controls answered "no difference"); write the S<nn> block of `steps.md` in the order of [contracts/records.md](contracts/records.md): verdicts per distance, then controls, then the numbers
- [ ] T028 [US2/US3] Decide with the owner: ships (switch default on, commit series or PR through `haexor`), reworked (back to T024 with a new round), or dropped (code removed, record kept); the dead ends of the avatar decisions (face shape per player, per-player shoes from AI, AI up-scaling, more hair shapes without assets) are not reopened
- [ ] T029 [US2/US3] Update `inventory.md` status of the weakness (fixed / dropped / left open with reason) and add what the step taught to `steps.md`

## Phase 6: User Story 4 - the combined result and the record (P2)

**Goal**: the owner judges the whole before and after and knows what remains.

**Independent test**: the final blind set (start against end, stills at D1, D2 and faces at D3, plus clips) is judged before the reveal; `steps.md` closes with the result and the open weaknesses.

- [ ] T030 [US4] After the last step write the final shot list (`specs/031-figure-and-face-quality/final_shots.py`): panorama stills at D0 plus D1, D2 and D3 stills for several players of both teams in both scenes, 3 to 5 clips of moving players, 2 controls; build the end state and render start against end with `tools/blind_pairs.py`
- [ ] T031 [US4] Build and serve the final blind set (`tools/blind_compare.py build`, `serve`), hand it to the owner without any description, reveal after all verdicts, write the **Result** section of `steps.md` (verdicts per distance, controls, then numbers: fidelity, frame time, changed pixels)
- [ ] T032 [US4] Write the **Left open** section of `steps.md` and update the Open weakness entries of `inventory.md`: each remaining weakness with the reason (for example video resolution at D0) and what would fix it (a closer or second camera, a new asset); say plainly in German to the owner whether the players still look like bad computer graphics, per distance, in the owner's own terms from their verdicts

## Phase 7: Polish

- [ ] T033 Run the full checks (`pnpm test`, `typecheck`, `lint`, `generate`, `.venv/bin/python -m unittest discover -s tests -t .`) and the privacy check of T018 on the whole branch: no image, no `/home/...` path, nothing from `data/work/` staged, no dependency change (`git diff main -- web/package.json web/pnpm-lock.yaml requirements-test.txt flake.nix flake.lock` is empty)
- [ ] T034 Add one line to `README.md` naming feature 031 and its records, and a line to `specs/029-library-evaluation/summary.md` if a verdict there changed because of a result here (for example a pixel-bound face candidate re-measured on a new distance); keep both files unchanged otherwise
- [ ] T035 Write the memory note `feature-031-figuren-und-gesichter.md` (state, what shipped, what stayed open, how to run a round) and update the index line of `figuren-und-gesichter-deutlich-besser.md`
- [ ] T036 Push and open (or update) the pull requests through the `haexor` account, one per increment where the owner chose it (no squash, conventional commits, no agent mention); the description lists the owner's verdicts per step in words only, no images

## Dependencies and order

- Phase 1 before everything. Phase 2 blocks Phase 3 (the gallery uses `blind_pairs.render_shot`); T009 and T010 block every step.
- Phase 3 ends at the owner's marks (T019 to T021); the step loop starts only after T021.
- T004/T006/T012/T015/T016 are independent files and can run in parallel; T005 follows T004, T007 follows T006, T013 follows T012, T017 follows T014 to T016.
- Within one loop copy the order is fixed: T022 to T029; two copies may overlap only if they touch different files and different weaknesses, but their blind rounds are judged one at a time so verdicts are not mixed.
- Phase 6 after the last step; Phase 7 last.

## Implementation strategy

MVP is Phase 1 to 3: it changes nothing visible, yet answers the owner's question "what exactly looks bad, and why" and fixes the order of work. Then one step at a time, highest visible gain first; stop at any point where the owner is content. The feature counts as successful only on the owner's overall blind verdict in T031 (spec SC-002).
