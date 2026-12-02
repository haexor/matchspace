# Contract: viewer pages, address parameters and switches

## Match view (`/?match=SCENE`)

| Parameter | Values | Default | Effect |
|---|---|---|---|
| `quality` | `high` \| `standard` \| `low` | `standard` | as today; the level also selects the effects of research R8 |
| `film` | `1` \| `0` | `1` | camera look as a whole (FR-007); `0` switches every part off. (`look` already chooses the figure display.) |
| `film.softness`, `film.dof`, `film.motionBlur`, `film.grain`, `film.bloom`, `film.vignette` | `1` \| `0` | from local storage, else `auto` | one part of the look; overrides the viewer's stored choice for this page load |
| `sky` | `1` \| `0` | `1` | sky light (US1); `0` brings back today's sky-and-sun lights, for before/after comparison |
| `meter` | `1` | off | shows the mean frame time (5 s windows) and the GPU that serves the page in the scene info panel (R1) |
| `fidelity` | `1` | off | the fidelity hook, as in 019. Forces `film=0` and keeps every picture a pure function of (frame, view, pass, shift) |

Rules:
- `auto` means:
  - on: grain, bloom, softness, vignette at standard and high; DoF and motion blur at high only (R8);
  - off: everything at low.
- With `ui=0` (tool shots) the look follows only the address, never local storage, so tool pictures are reproducible.

## Camera-look panel (match view, `CameraLookPanel.vue`)

- One switch per part, plus one for the whole look.
- A switch applies on selection: no save button, no success message in the panel. The choice is kept in local storage for that viewer.
- Texts come from i18n keys `viewer.film.*` (de, en). Loading or storage errors show as a toast.
- Parts the current quality level does not offer are shown disabled, with a hint naming the level that has them.

## Player, squad and comparison pages

- They keep their studio lights (clarification 2). The sky light is not used there.
- They have no camera look: the stage option that adds its passes is set only by the match view.
- Skin, hair and eye shading (US2, US3) is active at standard and high there, as in the match view.
- No look switches.

## Play mode (`/play`)

- Unchanged in this feature: its own lights, no camera look, no new shading (spec assumptions).

## Page hooks

- `window.__fidelity` (019 contract) is unchanged. With `fidelity=1` the camera look is off whatever other parameters say.
- `<html data-frame-ms>` (existing) is joined by `<html data-gpu>`: the unmasked WebGL renderer string, or `unknown`, read by
  `tools/viewer_shot.py --frame-time`.
- Offline clips (`tools/viewer_shot.py --clip`) may set `quality=high&film.motionBlur=1&mbSamples=8`. `mbSamples` (2 … 16, default 4)
  is honoured only when motion blur is on.
