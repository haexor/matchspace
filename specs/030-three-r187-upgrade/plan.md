# Implementation Plan: Three r187 Upgrade

**Branch**: `030-three-r187-upgrade` | **Date**: 2026-12-13 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/030-three-r187-upgrade/spec.md`

## Summary

Move the web viewer from three 0.170.0 to 0.187.0 (decision ADOPT of feature 029, `specs/029-library-evaluation/records/three-r187.md`). The code change is small and
already measured: the skin lighting patch, the ambient-occlusion visibility hook and the removed soft-shadow constant. The real work is the owner's blind judgement of every
visible change: a new local tool builds a label-free comparison set (old build against new build, random sides, control pairs, stored key), the owner judges it, and only then
are the key and the measured numbers revealed. What ships follows the owner's verdicts.

## Technical Context

**Language/Version**: TypeScript 5 and Nuxt 4 (web viewer, vitest), Python 3.12 (tools, unittest), three 0.170.0 to 0.187.0

**Primary Dependencies**: `three` and `@types/three` only (version bump, no new package); Python side uses the project's existing OpenCV, NumPy and Pillow-free image code (OpenCV re-encodes images and strips metadata)

**Storage**: files under `data/work/blind-030/` (git-ignored: it shows minors): neutral image and clip files, `index.html`, `key.json`, the owner's `verdicts.json`; report and numbers in `specs/030-three-r187-upgrade/`

**Testing**: `pnpm test`, `pnpm typecheck`, `pnpm lint`, `pnpm generate` (all in the Nix devShell) and `python -m unittest tests.test_blind_compare`

**Target Platform**: browser viewer (Chromium on the Intel GPU in the owner's browser; frame time on the NVIDIA card via `--prime --headed --no-vsync`)

**Project Type**: web application plus Python tools (existing layout)

**Performance Goals**: frame time on the NVIDIA card not worse than +10 % (029 measured 13.46 to 13.26 ms); the blind page loads about 30 pairs without noticeable delay

**Constraints**: no new dependency; every file at most 500 lines; scenes show minors, so the blind set stays on the owner's machine (no upload); the assistant says nothing about
which side is better before the verdict (FR-013)

**Scale/Scope**: 3 source files plus 2 tests change; about 10 pairs and 2 clips of old against new, 2 identical-versus-identical controls; one new tool of under 300 lines

## Reuse

(From the reuse check required before planning; the tasks make every "Extended" change before the code that depends on it.)

**Reused as it is**
- `tools/viewer_shot.py`: stills (`--time`, `--player`, `--mode`, `--zoom`, `--no-ui`, `--query`), clips (`--clip` with `--page compare`), old and new builds side by side (`--build`),
  frame time (`--frame-time --prime --headed --no-vsync --windows`) and the console check (`console_problem`, line 224). Used for every image, clip and frame-time number.
- `tools/fidelity_report.py` and `tools/fidelity_measure.py`: figure colour against the video (`--moments`, `--quality`, `--against baseline`, `--set-baseline`). The old build's report is the baseline.
- The existing web checks (`pnpm test`, `typecheck`, `lint`, `generate`) and the 575 tests.
- `skin-light.ts` already throws when the matched shader line is missing (line 88): the "fail loudly" edge case needs a test for the new text, not new machinery.

**Extended**
- `web/app/lib/scene/skin-light.ts` (115 lines): new text match for the direct-diffuse line and the transmission term; `skin-light.test.ts` gains the new-text case. Callers: the materials that use `skinLightChunk()`; no other caller.
- `web/app/lib/scene/bloom-blur.ts` and `bloom-blur.test.ts`: optional restoration of the r170 blur kernel, defaulting to the legacy look and switchable to the r187 kernel. The existing `postfx.ts` bloom setup is extended to use this option.
- `web/app/lib/scene/postfx.ts` (248 lines): the AO visibility hook, `SMAAPass` construction and `setSize` typing; `postfx.test.ts` follows. Callers: `useThreeStage.ts` only.
- `web/app/composables/useThreeStage.ts` (168 lines): the default shadow type at line 96 (`PCFSoftShadowMap`, removed in r187); the three stage components that pass `PCFShadowMap` (`CompareStage`, `PlayerStage`, `SquadStage`) are unchanged.
- `web/package.json` and `web/pnpm-lock.yaml`: two version numbers and their lock entries.

**New**
- `tools/blind_compare.py` with `tests/test_blind_compare.py`: builds and reveals the blind set. Candidates looked at: `tools/photo_ai_bench.py` (owner stars on image cases) and the web `compare.vue` page (video against render, one scene); neither hides the source of an image, randomises sides, includes control pairs, or keeps a key apart, and extending `photo_ai_bench.py` would load an unrelated 1,000-line tool. A new small tool is the smaller change. It lives in its own file and imports nothing from the benches.
- `specs/030-three-r187-upgrade/render_pairs.py`: one-off renderer for this feature's manifest. Candidates considered: `tools/viewer_shot.py` (single-shot CLI) and `tools/photo_ai_bench.py` (unrelated star-rating workflow); neither builds this feature's paired, multi-scene manifest directly, so the small script stays beside the feature docs.
- `specs/030-three-r187-upgrade/frame_time.py`: one-off interleaved old/new benchmark for this feature. Candidate considered: `tools/viewer_shot.py --frame-time`, which measures one build at a time; the feature-specific wrapper alternates builds and records the comparable rounds, so it stays beside the feature docs.

## Constitution Check

| Principle | Touched | How the plan complies |
|---|---|---|
| I, II (video only source; own tracking) | no | no data or tracking change |
| III, IV, V (nothing disappears, bodies, contact) | no | figures, poses and cloth are not changed beyond what the upgrade forces; the 575 tests stay green |
| VI (quality over quantity) | yes | two reference scenes judged in depth instead of many shallow ones |
| VII (appearance from the video) | yes | a restored old look is a global adjustment, never a per-image fit; AI images are not involved |
| VIII (English, i18n) | yes | the blind page and tool are developer tooling for the owner, in English; no app UI text is added, so no i18n key |
| IX (external services allowed) | n/a | none used; the blind set stays local because the scenes show minors |
| X (modular, switchable effects) | yes | a restoring re-tune stays switchable; each effect is checked on and off |

The spaex constitution (`.spaex/constitution.md`) applies in addition: worktree work, a pull request into `main` without squash, conventional commits, no agent mention in commits, no
committed absolute paths. No violation to justify.

## UI Building Blocks

design: this feature has no user-facing UI in the app, nothing to check. The blind comparison page is generated developer tooling under `data/work/`, not a page of the viewer, and adds no component to `web/app/components/` or line to `DESIGN.md`.

## Project Structure

### Documentation (this feature)

```text
specs/030-three-r187-upgrade/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/blind-compare.md
├── checklists/requirements.md
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
web/
├── package.json, pnpm-lock.yaml                 # two versions
└── app/
    ├── composables/useThreeStage.ts             # shadow type default
    └── lib/scene/
        ├── skin-light.ts, skin-light.test.ts    # new light formula text match
        └── postfx.ts, postfx.test.ts            # AO hook, SMAA construction
tools/blind_compare.py                           # new: build and reveal the blind set
tests/test_blind_compare.py                      # new
data/work/blind-030/                             # git-ignored: pairs, index.html, key.json, verdicts.json
```

**Structure Decision**: the existing web application plus Python tools layout; one new tool file with its test, nothing else new.

## Order of work

1. Upgrade the two versions and run the checks; fix the three code spots (Extended list) with tests first.
2. Build old and new viewer builds (old from `main`, new from this branch), render the reference shots and clips, run the console check and the fidelity report per build.
3. Build the blind set with `tools/blind_compare.py build`, hand it to the owner (nothing is said about the pairs).
4. Collect the verdicts, run `reveal`, then act on them: a restoring re-tune for any change the owner rejects, with a second blind round.
5. Frame time interleaved on the NVIDIA card; dependency-file diff; pull request.

Complexity Tracking: no violations.
