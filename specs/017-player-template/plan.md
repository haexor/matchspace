# Implementation Plan: Player Template Figure and Squad Page

> Changes during implementation (2026-11-29):
> - The kit sheet is mapped onto the template garments at run time by `garmentUv` in `web/app/lib/scene/garments.js` (the same mapping as
>   for the previous figure: the template has the same axes and T-pose). The fixed atlas and `tools/kit_atlas.py` are not needed.
> - The built figures are not committed: `web/models/` is git-ignored as before; `tools/template_presets.json` is.
> - Garments hang instead of copying the skin: the shirt's lower part and the shorts are moved onto profiles from the convex hull of horizontal
>   slices, the boots onto the hull of slices across the foot (`tools/template_garments.py`).

**Branch**: `017-player-template` | **Date**: 2026-11-29 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `specs/017-player-template/spec.md` (approved and clarified 2026-11-29)

## Summary

A squad page shows all figures of a scene in the T-pose (first, works with the current figure). A new template figure is
built offline with MPFB in Blender (CC0 data): body preset per team (first: 14-year-old boy), real face parts, three
hair styles, generated skin maps, garments with plane-cut hems in one fixed atlas, and a `cover` mask that hides the
body under the garments. The viewer loads it instead of the reshaped Quaternius model, adapts it per player from
measured values (skin, hair colour and style, number, base layer, gloves, boots; build via the existing joint
positions), and renders with ambient occlusion, SMAA and physical skin and fabric. Stage 2 warps the image-AI front
face into the skin atlas by facial landmarks. Research: [research.md](research.md).

## Technical Context

**Language/Version**: Python 3 (tools, `.venv`); Blender 5.2.3 Python (build only); TypeScript/JavaScript (Nuxt 4,
three.js 0.170)
**Primary Dependencies**: MPFB 2.0.18 (build time, pinned commit), MakeHuman 1.3.0 data (CC0), three.js addons
(`GTAOPass`, `SMAAPass`, `EffectComposer`), `@haex-space/ui`, `@nuxtjs/i18n`; `mediapipe` only for US5
**Storage**: files: `tools/template_presets.json` (committed), `web/models/player/` (built GLB and `presets.json`, git-ignored like today), `web/data/<scene>/` (local scene data)
**Testing**: unittest (`tests/`), Vitest (`web/app/**/*.test.ts`), headless screenshots (`tools/viewer_shot.py`)
**Target Platform**: browser (owner's laptop, RTX A2000 8 GB, Linux); build on Linux with Nix
**Project Type**: web viewer plus offline Python tools
**Performance Goals**: ≥ 30 fps in the demo scene with `fx=1`; squad page ready in ≤ 10 s
**Constraints**: template download ≤ 15 MB; no purchased models; data only from video and image-AI views; AI images
unchanged; minors' images and face textures stay local
**Scale/Scope**: one demo scene (20 figures), one tuned preset, one proof preset

## Constitution Check

Checked against `.spaex/constitution.md` (the Spec Kit constitution file is an empty template).

| Rule | How the plan complies |
|---|---|
| Worktree and topic branch, PR to `main`, no squash | worktree `../matchspace.worktrees/017-player-template`, branch `017-player-template`, PR with rebase merge |
| Conventional Commits, no agent attribution | commit messages `feat(viewer): …`, `feat(template): …`; no trailers or tool lines (project rule) |
| Speckit workflow | specify → clarify → plan → tasks → analyze → implement |
| No local absolute paths, no secrets | tools take repository-relative paths; Blender profile under `data/work/template` (ignored) |
| Cross-repo references pinned | MPFB and MakeHuman by full commit SHA, asset pack by Nix content hash (`presets.json.source`) |
| Phasing discipline | everything targets the demo scene already in daily use; adult presets only as a proof |
| Python / TS guidelines, tests with behaviour | pure helpers (preset mapping, atlas layout, hair measurement, squad layout, query) get unit tests in own files |
| UI feedback rule (toasts) | squad page reports load errors as toasts, no status-line outcomes |
| Graphify first | architecture located via the existing scene modules; graph refreshed after the change |
| Ponytail (minimal code) | reuse `useSceneAssets`, the figure factory, the pose driver, `viewer_shot.py`; no new framework; `mediapipe` only for US5 |
| English code, i18n texts | all identifiers, files and data values English; texts in `web/i18n/locales/{de,en}.json` |
| Project memory: AI images unchanged, data from video only, no purchased models | kit, face and hair use AI views as they are; no Veo metadata; CC0 sources |

No violations. Re-checked after Phase 1: unchanged.

## Project Structure

### Documentation (this feature)

```text
specs/017-player-template/
├── spec.md  plan.md  research.md  data-model.md  quickstart.md
├── contracts/  cli.md  viewer.md
├── checklists/requirements.md
└── tasks.md        (speckit-tasks)
```

### Source Code (repository root)

```text
tools/
├── template_build.py        NEW  CLI: fetch pinned sources, isolated Blender profile, run Blender, update presets.json
├── template_blender.py      NEW  runs inside Blender: MPFB human, rig, T-pose rest, skin maps, hair, face parts, export
├── template_garments.py     NEW  runs inside Blender: garment shells, plane-cut hems, atlas UVs, cover mask
├── template_preset.py       NEW  pure helpers (age/sex → macros, atlas layout, presets.json I/O), tested without Blender
├── template_presets.json    NEW  preset definitions, atlas layout, source pins (committed)
├── kit_atlas.py             NEW  kit sheet → garment atlas per team
├── kit_sheet.py             CHANGED  --scene also writes the atlas; new --figure
├── hair_style.py            NEW  hair length/style from image-AI views
├── face_atlas.py            NEW  (US5) AI front face → skin atlas
└── viewer_shot.py           CHANGED  --page squad, --penetration
tests/
├── test_template_preset.py  test_kit_atlas.py  test_hair_style.py  test_face_atlas.py   NEW
web/
├── models/player/presets.json, template-*.glb  (build output, git-ignored like player.glb; LICENSE text in the build)
├── app/pages/squad.vue                                   NEW
├── app/components/squad/SquadStage.vue, SquadBar.vue    NEW
├── app/lib/squad/layout.ts (+ layout.test.ts)           NEW
├── app/lib/query.ts (+ test)                             CHANGED  squad query, figure, fx
├── app/lib/scene/template.js                             NEW  load preset, materials, per-player adaptation
├── app/lib/scene/avatar.js                               CHANGED  figure option: template or legacy
├── app/lib/scene/looks.js                                CHANGED  atlas kit, hair, face per player
├── app/lib/scene/postfx.ts (+ postfx.test.ts)           NEW  composer setup and options
├── app/composables/useThreeStage.ts                      CHANGED  optional composer
└── i18n/locales/de.json, en.json                         CHANGED
```

**Structure Decision**: Same layout as before: offline tools in `tools/`, viewer in `web/app`. Blender-only code is split
from pure helpers so that the helpers are tested with unittest without Blender.

## Implementation phases

1. **Squad page (US1)** with the current figure: layout helper, page, stage (one renderer), bar, i18n, link from
   `/player`, `viewer_shot.py --page squad`.
2. **Template build (US2)**: pinned fetch, Blender profile, preset → macros, game rig, rename `Head`, T-pose rest,
   skin choice, generated normal/roughness, eyes/eyebrows/eyelashes, three hair styles, export, `--check`.
   Viewer: `template.js` loads the preset; `avatar.js` drives it with the existing pose code; `figure` switch.
3. **Garments (US3)**: shells with hems and atlas UVs, `cover` mask; `kit_atlas.py`; viewer: garment visibility per
   player (short/long base layer, gloves), number print into the atlas, body discard by `cover`;
   penetration check.
4. **Per-player adaptation (US4)**: skin tint, eyebrow and hair colour, `hair_style.py`, preset per team (`--figure`).
5. **Rendering (US6)**: `postfx.ts`, physical skin and fabric materials, `fx` switch, frame-time check.
6. **Face stage 2 (US5)**: `face_atlas.py`, viewer reads `looks.face`.
7. **Acceptance and clean-up**: owner judges on the squad page; after acceptance remove the legacy figure
   (`player.glb`, reshaping, run-time garment cutting) and update README and docs.

## Risks

- Asset pack only in the Nix cache (R2): a fresh checkout depends on the cache; existing machines keep a copy of the used subset.
- Skin texture flaw on the forehead (spike): choose another diffuse variant or retouch the region in the build.
- Performance of GTAO with 20 figures: lower GTAO resolution first, then make it optional per page.
- Plane-cut hems on strongly bent elbows: the cut is in the rest pose; skin weights of the shell copy the body's, so the
  hem follows the limb; checked by the penetration check.

## Complexity Tracking

None: no constitution violations.
