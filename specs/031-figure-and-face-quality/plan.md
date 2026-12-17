# Implementation Plan: Figure and Face Quality

**Branch**: `031-figure-and-face-quality` | **Date**: 2026-12-17 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/031-figure-and-face-quality/spec.md`

## Summary

The owner's strongest wish after feature 030 is that the players, above all their faces, stop looking like bad computer graphics. Nothing is known yet about *which* part makes them look so, so the
plan is built as four stages with a stop for the owner after the first:

1. **Prepare** (small, no visible change): split the 500-line `template.ts` so material work has room, draw the pair loop and the interleaved frame-time run out of feature 030 into `tools/`, and measure the
   baselines (fidelity colour, frame time) of the start state.
2. **Inventory** (the first deliverable, mergeable alone): a locally stored gallery of current players at four fixed viewing distances, standing and moving, and a written, ranked list of weaknesses with
   cause and place of cause. The owner marks each weakness seen / not seen / different; that fixes the order of stage 3.
3. **Steps**: one small switchable improvement per confirmed weakness, highest visible gain first; each is judged by the owner in a blind round with controls (`tools/blind_compare.py`), ships only on the
   verdict, and is checked against fidelity colour, frame time, pose/contact checks and the unit tests.
4. **Final comparison and record**: the complete start state against the end state as stills at two distances and clips, judged blind; what was done, dropped and left open is written down.

The visible gain is judged by the owner's eye alone (spec: the owner's verdict is the measure); measured numbers guard against regressions and are shown only after the verdicts (FR-006).

## Technical Context

**Language/Version**: TypeScript 5 / Nuxt 4 / three 0.187.0 (viewer, vitest), Python 3.12 (tools, unittest), Blender scripts run through `tools/template_build.py` (template figure rebuilds)

**Primary Dependencies**: none new. Existing: three, OpenCV/NumPy (tools), Blender with MPFB through the Nix build, MediaPipe landmarks in `tools/face_atlas.py`

**Storage**: images and renders only under `data/work/figure-face-031/` (git-ignored; they show minors). In the repository: `inventory.md`, `steps.md` and `research.md` (text, numbers, pixel sizes, no images of people),
the shot lists and scripts. Rebuilt template figures go to `web/models/player/` as today (git-ignored builds, fingerprinted by their inputs)

**Testing**: `pnpm test`, `pnpm typecheck`, `pnpm lint`, `pnpm generate` in the Nix devShell; `.venv/bin/python -m unittest` for the tools (cv2 lives in the venv); pose/contact checks `tools/check_motion.py`, `viewer_shot.py --penetration`;
fidelity `tools/fidelity_report.py --against baseline`

**Target Platform**: browser viewer. Stills and frame time on the NVIDIA card, outside `nix develop`, with `.venv/bin/python` and `env -u PLAYWRIGHT_BROWSERS_PATH -u PLAYWRIGHT_GL_LIBRARY_PATH`, `--prime --headed` (feature 030 note)

**Project Type**: web application plus Python tools (existing layout)

**Performance Goals**: frame time on the NVIDIA card with the default setting within +10 % of the start of the feature (baseline about 13 ms, high quality); a step above that ships only as a switchable effect off by default

**Constraints**: every file at most 500 lines; no new dependency; no paid call and no rented card without an approved limit; face images and renders of possible minors never leave the machine and never enter git;
nothing is said about which side of a pair is better before the verdict; poses stay possible and complete; every effect is switchable (constitution X); English in code and docs, i18n for any user text

**Scale/Scope**: inventory gallery: 4 distances × about 8 players (both teams, light and dark skin, several hair colours, a goalkeeper) × standing/moving, from two scenes (`veo-szene-nah-ki` with face images for
19 players, `veo-szene-722` the panorama scene with standard faces only). Each step: 8 to 12 real pairs plus 2 controls. Expected 5 to 8 steps; the plan fixes the loop, not the number

## Reuse

Matched against the code on 2026-12-17 (main at 461f935). The specific weaknesses to fix come out of the inventory (User Story 1), so the "Extended" list
names the places a step is expected to land; the plan has one task per step added after the owner has confirmed the inventory, and each step re-reads
the entry here before it changes anything.

### Reused as it is

| Need | Existing artifact |
|------|-------------------|
| Render stills and clips of the real viewer on the NVIDIA card, a single player at a distance (`--player`, `--zoom`, `--scale`, `--page player\|squad\|compare`, `--clip`, `--frame-time`, `--build`) | `tools/viewer_shot.py` (477 lines; `--page`, `--query`, `--zoom`, `--scale`, `--clip`) |
| Pages that show one figure or the whole squad without the pitch, front and back, standing and posed (gallery source for the inventory) | `web/app/pages/player.vue`, `squad.vue`, `compare.vue`; studio light `web/app/lib/scene/studio.ts`; camera angles `compare-view.ts` |
| Blind comparison: neutral files, random sides, controls, key apart, saving server, reveal only after all verdicts | `tools/blind_compare.py` (`build`, `serve`, `reveal`), `tests/test_blind_compare.py` |
| Shirt, shorts and skin colour distance to the video (must not get worse) | `tools/fidelity_measure.py`, `fidelity_render.py`, `fidelity_report.py`, `fidelity_crops.py` (crops of minors stay in the scene folder, git-ignored), baselines in `web/data/` |
| Side-by-side sheets of render and video at chosen moments (owner's judgement against the video) | `tools/look_compare.py` (`compare`, `side_by_side`) |
| Frame time interleaved old/new on NVIDIA | `specs/030-three-r187-upgrade/frame_time.py` (48 lines, copied and pointed at the two builds; see "New") |
| Existing checks that must not get worse: pose limits, garment penetration, self collision, figure frames, motion and gait | `web/app/lib/scene/joint-range-check.ts`, `penetration.ts`, `self-collision.ts`, `figure-check.ts`, `tools/check_motion.py`, `tools/gait_measure.py`, `tools/visible_faults.py` |
| Skin tone per player from the video (stays the only allowed per-player adjustment) | `tools/skin_video.py`, `tools/body_colour.py`, `web/app/lib/scene/looks.js` |
| Individual face gate and standard faces (default faces unless the video has enough information) | `tools/face_standard.py` (`gate`, `pick`), `tools/face_video.py`, `tools/template_faces.py` (standard faces as morph targets), `web/app/lib/scene/face.ts` (`setStandardFace`, `FACE_SHIFT_LIMIT`) |
| Face image of a player from the AI front view, placed on the template head, unchanged except skin tone | `tools/face_atlas.py`, `tools/photo_ai.py`, `tools/image_api.py` (price ledger and limit) — the owner's "AI images unchanged" rule is already enforced here; this feature does not touch it |
| Cost guard for any paid image call | `tools/image_api.py` (spending limit, ledger) |

### Extended

Each entry: artifact, where it lives, what it is expected to gain, which callers it touches. All of them stay switchable (constitution X) and are only touched
after the owner has confirmed the weakness it answers.

| Artifact | Location | Expected change | Callers affected |
|----------|----------|-----------------|------------------|
| Skin shading (wrapped diffuse, transmission, thickness) | `web/app/lib/scene/skin-light.ts` (116 lines), `fabric.ts` `skinMaterial`, `tools/template_skin.py` (normal and roughness maps) | stronger skin realism candidates: finer pores and micro-relief, per-region roughness, subsurface strength per skin tone, cheek and ear warmth | `template.ts` (skin material), `face-skin-light.test.ts`, `skin-light.test.ts`, `fabric-skin-maps.test.ts` |
| Eyes | `web/app/lib/scene/template.ts` `eyeMaterial` (recolours the MakeHuman iris, desaturates the white) | wet/clear-coat look, limbal ring, iris depth (the never-built 022 US3 tasks T032, T036) | template figure only; `eye-shading.ts` would be new (see below), `template.ts` is 500 lines at the limit and must be split first |
| Hair | `template.ts` hair cards (two passes: core with depth, blended edge), `tools/hair_style.py`, hair assets built by `tools/template_blender.py` | strand-direction highlight (022 T031, T034, T035), better colour and edge | `looks.js` (`hair`, `hairStyle`), `hair_style.py` tests, `template.ts` |
| Face geometry and texture | `tools/template_faces.py` (morph targets), `tools/template_blender.py` (head, eye, eyebrow, eyelash assets), `tools/face_atlas.py` (warp of the AI face to the template head) | resolution of the face map and the head mesh where the pixels allow it; seams at the face edge; the dead-end "face shape per player" stays closed | `face.ts`, `face-standard.test.ts`, `face.test.ts`, template builds under `web/models/player/` (rebuild through `tools/template_build.py`) |
| Body, proportions, silhouette | `tools/template_body.py`, `tools/template_presets.json`, `tools/template_build.py`, `web/app/lib/scene/presets.ts` | shape of shoulders, neck, hands and feet; youth proportions | `presets.ts`, `presets-figure.test.ts`, every scene shown (builds are fingerprinted) |
| Garments and fabric | `tools/template_garments.py` (417), `template_hem.py`, `template_cloth.py`, `web/app/lib/scene/garments.js`, `fabric.ts` (knit normal map, sheen), `creases.ts`, `collar.js` | fabric look and folds where inventory shows them; hems, collars | cloth physics tests (feature 025), `garments.test.ts`, `creases.test.ts` |
| Light on figures | `web/app/lib/scene/sky-light.ts`, `lighting.ts`, `contact-shadows.js`, `postfx.ts` (ambient occlusion, edges, `camera-look.ts` softness) | only where the inventory ties a weakness to light or edges | match view only (stage option `film`); `postfx*.test.ts`, `lighting*.test.ts`, `sky-light.test.ts` |
| Judgement pairs built per step | `tools/blind_compare.py` | none expected; if a gap shows (for example a face-only crop size) it is added there with a test, not copied | `tests/test_blind_compare.py` |

### New

| What | Candidates looked at and why none can be extended | File |
|------|----------------------------------------------------|------|
| Inventory gallery script: renders a fixed list of players × distances × standing/moving through `viewer_shot.py` into the git-ignored work folder and writes a contact sheet | `specs/030-three-r187-upgrade/render_pairs.py` (123 lines) hardwires feature 030's scenes, shots and the `old`/`new` build names; `tools/look_compare.py` puts render next to the video for one moment, not a grid of players and distances. The shared part (scene/time/player/zoom list → `viewer_shot` calls → blind manifest) is drawn out, see next row | `specs/031-figure-and-face-quality/gallery.py` (thin: only the shot list) |
| Shared blind-pair renderer: shot list + two builds → renders → manifest for `blind_compare.py build` | `render_pairs.py` of 030 holds it in one 123-line script together with its shot lists; the shot list is feature specific, the loop is not | `tools/blind_pairs.py` (the loop moved out of `specs/030-…/render_pairs.py`; 030's script then imports it, its behaviour and results unchanged) |
| Interleaved frame time of two builds | `specs/030-three-r187-upgrade/frame_time.py` (48 lines) hardwires `old`/`new` of 030; `tools/viewer_shot.py --frame-time` measures one build | `tools/frame_time_pair.py`, with the 030 script reduced to a call |
| Inventory record (weaknesses, causes, ranks, owner marks) | no existing record type: `docs/` holds reports per feature, `specs/022-photoreal-rendering/research.md` records render decisions but not a ranked weakness list | `specs/031-figure-and-face-quality/inventory.md` |
| `web/app/lib/scene/eye-shading.ts` and `hair-shading.ts` (only if the inventory ranks them) | `template.ts` is 500 lines (limit); `skin-light.ts` is skin only; 022's planned files were never written (T031–T036 open) | those two files, each with its test; `template.ts` calls them and loses lines to a split first |
| Step records: one block per step with verdict, controls, then numbers | none | `specs/031-figure-and-face-quality/steps.md` |

### Placement notes

- `template.ts` is exactly 500 lines. Any step that touches eyes, hair, skin or materials MUST first move the material setup (`eyeMaterial`, `browColour`,
  hair passes) into modules of their own; the plan has that split as a first task of the step phase, before any visible change.
- `tools/template_garments.py` (417) and `tools/template_cloth.py` (341) are below the limit but near it; a garment step adds a new file when it needs more than ~80 lines.
- `tools/blind_compare.py` is at 378 lines; a new need goes in a new module, not into it.
- Moving the pair loop and the frame-time run out of the 030 spec folder into `tools/` changes only where the code lives: 030's results are stored and its scripts must
  still run (a test or a dry call covers it).

### Stop for the owner

None. No candidate is "the same but different": each reuse above is a plain match, and every extension is behind a switch with the existing callers unchanged
by default. Two things the plan must not do and that look like reuse: re-opening the closed dead ends (face shape per player from AI views, per-player shoes from AI,
AI up-scaling of the texture, more hair shapes without new assets; see the avatar decisions of feature 017/019) and calling the AI image tools on faces of minors
from outside the machine (the existing face tools run locally on the already generated images; any new external call needs the owner's approved limit).

## Constitution Check

*GATE: passes before Phase 0 research and after Phase 1 design.*

| Principle | Touched | How the plan complies |
|-----------|---------|-----------------------|
| I. Video is the only source of match information | No | No match information is added; the figures only change how what the video gave is drawn |
| II. Own tracking, Veo second opinion | No | Not touched; no Veo data enters the gallery or any measure |
| III. Nothing disappears | No | Poses and tracks unchanged; the frame-completeness check (`figure-check.ts`) stays in the gates |
| IV. Physically possible bodies | Yes (body steps) | Every body step runs `joint-range-check`, penetration and self-collision checks plus the visible-faults rules; limb, hand and foot completeness is checked in the gallery (standing, running, falling, lying) |
| V. Contact stays representable | Yes (body/garment steps) | Garment and body changes keep the cloth and contact tests of features 025/026 green; the gate list includes them |
| VI. Quality over quantity | Yes | Two reference scenes, a handful of players, one step at a time; no widening to more scenes before the steps hold |
| VII. Appearance comes from the video | Yes | AI faces stay unchanged except skin tone per player and global grade (existing tools unmodified for that rule); no bought models; no per-player face invented without the gate (`face_standard.gate`) |
| VIII. English everywhere, i18n | Yes | All new files, switches and data values in English; any new viewer text goes through i18n (none planned) |
| IX. External services allowed | Yes, with limits | None planned. Faces of minors never go to an external service (owner's rule); any paid call needs an approved limit through `tools/image_api.py` |
| X. Modular, switchable effects | Yes | Each step sits behind its own query/quality switch with the previous look as the default until the owner's verdict; effects get their own modules (eye shading, hair shading), not growth of `template.ts` |

No violation; the Complexity Tracking table is not needed.

## Phases and design decisions

Details and reasons are in [research.md](research.md). The decisions the tasks follow:

- **Phase 0 Prepare** (no visible change, small commits): split `template.ts` below 400 lines (R1); move the pair loop to `tools/blind_pairs.py` and the interleaved frame-time run to `tools/frame_time_pair.py` with
  030's scripts calling them (R2); freeze the start state as a build named `start` under `data/work/figure-face-031/builds/start`; set the fidelity baseline from it on a private copy of the two scenes (as in 030, so the
  owner's baseline in the main checkout is untouched); measure the start frame time.
- **Phase 1 Inventory**: gallery shots of four distances (R3) through `gallery.py`; contact sheets kept locally; measurements per distance (pixel height of the player and head, face map size, mesh sizes, texture
  sizes) written to `inventory.md`; ranked weaknesses with cause, place of cause, expected gain, effort and the judging method (R4). A short check against the video (render next to the video crop through
  `tools/look_compare.py`) shows what the video itself can supply at each distance. The owner confirms or corrects; the confirmed list is part of `inventory.md`. **Stop**: PR for the inventory, nothing visible changed.
- **Phase 2 Steps** (repeated per confirmed weakness, order from the owner's marks): build step → unit tests → gates (fidelity, frame time, pose/contact, console) → blind round (R5) → verdict → ship or drop or
  rework → record in `steps.md`. A step is one PR or one commit series that can be reverted alone.
- **Phase 3 Final**: final blind set start against end (R6), reveal after verdicts, `steps.md` closed with the open weaknesses and their reasons.

### Scoping rules the tasks must carry

- Decisions at each stop belong to the owner: the confirmed inventory, each verdict, any threshold change. The assistant does not decide visible quality and does not comment on a pair before its verdict.
- Results are labelled per camera and distance; a pair at the panorama distance is never counted for the close distance, or the other way round.
- Rendering is not bit-exact between runs (030: 0.17 % of pixels); controls are always real second renders, never copies.
- Rebuilding template figures (Blender, Nix) is a long run: delegated to a subagent, the owner is told before it starts if the machine is needed (GPU or CPU load).

## Project Structure

### Documentation (this feature)

```text
specs/031-figure-and-face-quality/
├── plan.md              # this file
├── research.md          # R1-R8: decisions and reasons
├── data-model.md        # gallery shot, weakness, step, verdict, open weakness
├── quickstart.md        # how to render the gallery, run a round, read the result
├── contracts/
│   ├── gallery.md       # the gallery shot list and its command
│   ├── records.md       # format of inventory.md and steps.md
│   └── pairs.md         # the shared pair renderer and the pair frame-time command
├── reuse.md             # the reuse check (copied into this plan)
├── inventory.md         # Phase 1 output (written during implementation)
├── steps.md             # Phase 2/3 output (written during implementation)
├── gallery.py           # Phase 1: the shot list of the gallery (thin)
└── tasks.md             # /speckit-tasks output (inventory tasks only at first; step tasks added after the owner's confirmation)
```

### Source Code (repository root)

```text
tools/
├── blind_pairs.py            # new: shot list + two builds -> renders -> manifest for blind_compare.py (moved out of specs/030 render_pairs.py)
├── frame_time_pair.py        # new: interleaved frame time of two builds (moved out of specs/030 frame_time.py)
├── blind_compare.py          # unchanged (gap fixes only, with tests)
└── viewer_shot.py            # unchanged (gap fixes only)

tests/
├── test_blind_pairs.py       # new
└── test_frame_time_pair.py   # new

web/app/lib/scene/
├── template.ts               # lost lines: material setup moved out (<= 400 lines)
├── template-materials.ts     # new in Phase 0: eye, brow, hair, skin material setup moved from template.ts (no behaviour change)
├── eye-shading.ts            # new, Phase 2, only if the inventory ranks eyes
├── hair-shading.ts           # new, Phase 2, only if the inventory ranks hair
└── (skin-light.ts, fabric.ts, ... extended per the reuse list, one step at a time)

tools/ (template side, extended only per step)
└── template_skin.py, template_faces.py, template_garments.py, template_body.py, face_atlas.py   # see reuse.md "Extended"

specs/030-three-r187-upgrade/   # render_pairs.py and frame_time.py reduced to calls of the tools above; results unchanged
```

**Structure Decision**: the existing web application plus Python tools layout is kept. New shared tooling goes to `tools/` with tests; one-off shot lists stay in the feature folder; nothing is added to
`tools/blind_compare.py`, which is already 378 lines.

## Complexity Tracking

Not needed: the Constitution Check shows no violation.
