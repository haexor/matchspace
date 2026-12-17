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
