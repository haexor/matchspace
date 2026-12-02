# Implementation Plan: Photorealistic Rendering of the Reconstructed Scenes

**Branch**: `022-photoreal-rendering` | **Date**: 2026-12-02 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/022-photoreal-rendering/spec.md` (clarified 2026-12-02)

## Summary

The viewer draws the figures, pitch and picture more like footage. The data and measurements stay as they are. Order, as asked by
the owner:

0. Frame-time baseline on the owner's laptop (R1).
1. Sky light from the measured light (R2).
2. Skin with wrapped light and back-light transmission (R3).
3. Anisotropic hair and wet eyes (R4, R5).
4. A camera look tuned to the video by a new measuring tool (R6).
5. PCSS soft shadows following the measured penumbra (R7).

The owner judges each story before the next starts. Every effect is a self-contained module of `web/app/lib/scene/`. Each is switched
by the quality level (R8) and is off on low, so it can later be embedded in vereinsfunk and turned off on weak devices.

## Technical Context

- **Language/Version**:
  - viewer: TypeScript (Nuxt 4, Vue 3), three.js 0.170.0, WebGL 2;
  - measuring tools: Python 3.12 (`.venv`, numpy, OpenCV, Playwright).
- **Primary Dependencies**:
  - three.js addons: EffectComposer, GTAOPass, SMAAPass, OutputPass, BokehPass, UnrealBloomPass, PMREMGenerator;
  - @haex-space/ui and @nuxtjs/i18n for switches.

  No new packages.
- **Storage**:
  - scene `meta.json`: new `cameraLook` block, written by `tools/camera_look.py`;
  - local, git-ignored judgement material under `data/work/look/<scene>/`;
  - viewer switch choices in the viewer's local storage.
- **Testing**:
  - Vitest for the viewer modules (pure functions: sky model, wrap normalisation, thickness weights, pass plan, PCSS light size, look
    options, i18n keys);
  - unittest for the Python tools;
  - fidelity report and frame-time runs as the integration gates.
- **Target Platform**: Desktop browsers. Reference device: the owner's laptop (RTX A2000 8 GB Laptop GPU, Intel UHD 770), full screen
  at native resolution. Phones and the vereinsfunk embedding: low level, later feature.
- **Project Type**: Web viewer plus Python measuring tools (existing monorepo layout: `web/`, `tools/`, `tests/`).
- **Performance Goals**: standard < 33 ms, high < 50 ms per frame on the laptop, full screen (SC-006). Low no slower than today.
  Offline clips: no limit.
- **Constraints**:
  - fidelity report not worse beyond tolerance (FR-012);
  - skin tone kept within 3 ΔE (SC-003);
  - image-AI pictures unchanged on disk;
  - only procedural or own assets (FR-013);
  - minors' images stay local (FR-014);
  - files ≤ 500 lines (`template.ts` already has 461: new shading goes into new modules);
  - one camera, do not over-optimise.
- **Scale/Scope**: About 20 figures per scene, 250 frames for the demo scene. Six shading or post-processing modules, two Python tools,
  one settings panel group.

## Constitution Check

*Gate before Phase 0, re-checked after Phase 1.*

| Principle (spaex constitution, project rules in memory) | Status |
|---|---|
| Work in a dedicated worktree on a topic branch, PR to main, no squash merge | ✅ worktree `022-photoreal-rendering`, one PR per story, rebase merge |
| Conventional Commits; no agent references in commits or files | ✅ |
| Files ≤ 500 LoC, one reason to change per file | ✅ new modules per effect (Project Structure); `template.ts` and `postfx.ts` only get hooks |
| Tests in separate files from production code | ✅ `*.test.ts` and `tests/test_*.py` of their own per behaviour change |
| Consult graphify before naming new functions, modules, tools | ✅ planned as the first step of each story's tasks (R9) |
| TypeScript passes `tsc --noEmit` / project typecheck and lint | ✅ gate per story |
| UI: settings apply on selection, no save button, errors as toasts, texts via i18n (de/en) | ✅ camera-look switches (contracts/viewer.md) |
| No local absolute paths, no secrets in commits | ✅ paths in docs are repo-relative |
| Information only from the video; Veo at most a second opinion | ✅ `camera_look.py` measures the video; no metadata |
| Image-AI pictures unchanged; only skin tone and global grade adjusted | ✅ shading only; the face recolouring of PR #51 is kept (R3) |
| Minors: footage and crops local, numbers only in docs and PRs | ✅ `data/work/look/` git-ignored |
| Phasing discipline | ✅ no later-phase prerequisite; vereinsfunk integration stays a later feature |

No violations, so Complexity Tracking stays empty.

**Re-check after Phase 1**: The design adds no new package and no new page. One meta block and one address parameter group are added
(contracts). Gates still pass.

## Project Structure

### Documentation (this feature)

```text
specs/022-photoreal-rendering/
├── spec.md
├── plan.md              # this file
├── research.md          # R1–R10
├── data-model.md        # cameraLook, sky light, judgement material
├── quickstart.md        # validation per story
├── contracts/
│   ├── viewer.md        # address parameters, switches, frame-time readout, fidelity rule
│   └── cli.md           # tools/camera_look.py, tools/look_compare.py, viewer_shot frame-time run
├── checks.md            # numbers per story (created during implementation)
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
web/app/lib/scene/
├── sky-light.ts          # NEW  R2: CIE sky model, procedural sky scene → environment, irradiance-preserving scale
├── skin-light.ts         # NEW  R3: wrapped diffuse + transmission shader extension, thickness weights per template
├── hair-shading.ts       # NEW  R4: anisotropic hair material, second lobe, root-to-tip darkening
├── eye-shading.ts        # NEW  R5: clear coat, limbal ring, iris parallax
├── camera-look.ts        # NEW  R6: look options from meta + switches, pass plan of the camera look, grain/softness/vignette shaders
├── motion-blur.ts        # NEW  R6: sub-frame accumulation (high, offline)
├── soft-shadows.ts       # NEW  R7: PCSS shadow chunk, light size from measured penumbra
├── postfx.ts             # hooks: camera-look passes in the plan, only when the stage asks for them (match view); fidelity forces them off
├── quality.ts            # levels get the R8 matrix
├── lighting.ts           # match view: sky light instead of the hemisphere
├── fabric.ts, template.ts # hooks: skin-light, hair-shading, eye-shading
└── match-scene.ts        # wiring of the above in the match view
web/app/components/viewer/
├── CameraLookPanel.vue   # NEW  switches per part (FR-007, FR-011)
└── SceneInfo.vue         # frame-time readout with meter=1 (R1)
web/i18n/                 # de/en keys for the switches and the readout
tools/
├── camera_look.py        # NEW  R6: measures sharpness, noise, blur length, corner falloff of the video; writes meta.cameraLook
├── look_compare.py       # NEW  R9: judgement sheets before/after, numbers JSON
└── viewer_shot.py        # existing: --frame-time used for R1 (GPU run outside the devShell)
tests/
├── test_camera_look.py   # NEW
└── test_look_compare.py  # NEW
```

**Shared stage**: Every page builds its post-processing through `web/app/composables/useThreeStage.ts`. The camera look is therefore
a stage option that only the match view sets. Player, squad, comparison and play pages never get it (contracts/viewer.md).

**Structure Decision**: Existing layout. Viewer modules in `web/app/lib/scene/` (pure TypeScript, three.js only, no page coupling, so
they can be embedded in vereinsfunk). Pages and components only wire them. Measuring tools in `tools/`.

## Delivery per Story

| Step | Content | Gate before the owner sees it |
|---|---|---|
| 0 | Frame-time baseline (R1), `meter=1` readout, baseline judgement sheets of main (R9) | numbers in `checks.md` |
| 1 | Sky light (US1) | fidelity report (R10), frame time, sheets |
| 2 | Skin (US2) | SC-003 skin colour check, fidelity, frame time |
| 3 | Hair and eyes (US3) | no flicker in a played clip, frame time |
| 4 | Camera look (US4) | `camera_look.py` values, SC-004, fidelity unaffected (look off) |
| 5 | Soft shadows (US5) | SC-005 edge width, frame time |

Each step is its own PR, so the owner can merge or drop it on its own. A story the owner rejects is reverted without blocking the next.

## Complexity Tracking

None.
