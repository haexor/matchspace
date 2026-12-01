# Contract: viewer pages, query parameters and page hooks

## Fidelity hook on the match page

`/?match=SCENE&ui=0&labels=0&trail=0&fidelity=1&quality=standard` behaves as the match viewer and, once `<html data-viewer-state>` is
`ready`, exposes:

```ts
window.__fidelity = {
  frames: number,                               // scene frames
  legend(): { entities: string[], regions: RegionName[] },   // slot → entity id; region code → name
  setView(view: {
    position: [x, y, z], quaternion: [x, y, z, w],           // Three coordinates (x length, y up, z −width)
    frustum: { left, right, top, bottom, near, far },        // off-axis pinhole (metres at `near`)
    width: number, height: number,                           // render size in CSS px (device pixel ratio 1)
  }): void,
  shift(dx: number, dy: number): void,          // trial: moves every player (not the ball) by metres in pitch coordinates
  setPass(pass: 'beauty' | 'background'): void, // 'background' hides players and ball in the normal picture (the canvas)
  setFrame(frame: number): Promise<void>,       // integer frame; resolves once poses of exactly that frame are sampled, every
                                                // figure of the frame exists and its textures are loaded
  capture(pass: 'ids' | 'solo', id?: string): { width, height, png: string /* lossless PNG data url */ },
}
type RegionName = 'other' | 'skin' | 'hair' | 'shirt' | 'shorts' | 'socks' | 'boots'
```

- `beauty` and `background` are the page's normal picture (the tool takes a screenshot of the canvas after `setFrame`); `setPass`
  switches between them. The page must have the view's size at device pixel ratio 1.
- `ids`: unlit flat colour per mesh, `r` = entity slot + 1 (ball = 255), `g` = region code, `b` = 0, drawn without post-processing,
  tone mapping, fog and colour-space conversion into a non-multisampled RGBA8 target; background `0,0,0`. Materials are clones of the
  figure's materials with the colour output replaced (alpha test of hair cards and the body's `cover` discard kept); they are restored
  after the pass. Blended meshes (hair edges, eyebrows) are left out of the pass.
- `solo`: as `ids` with only the player `id` drawn.
- Fidelity mode: playback paused, controls disabled, follow-camera blending and ball trail off, ball spin reset per frame, shadow camera
  fitted to the ground centre of the view; every capture is a pure function of (frame, view, pass, shift).
- Without `fidelity=1` nothing of this exists and the page is unchanged.

## `/fidelity` (new page, US1, FR-006)

| Parameter | Meaning | Default |
|---|---|---|
| `match` | scene folder | `game1` |
| `run` | `latest`, `baseline` or a history stamp | `latest` |
| `moment` | frame of the moment shown in detail | the moment of the largest drop, else the first |
| `player` | player highlighted in that moment | worst measured player of the moment |

- Reads `data/<match>/fidelity/report.json` (or `baseline.json`, `history/<stamp>.json`); parsed by `parseFidelityReport` in
  `~/lib/fidelity/report` (validates, never trusts the file).
- Shows: summary per measure with change against the compared run and its tolerance (worse ones marked), the score, origin shares; the
  moments as a strip (side-by-side thumbnails); for the chosen moment the players sorted worst first with their strip image (video crop |
  render | difference) and their numbers; not-measurable players with the reason; the circularity note of research R3 as standing text.
- No report: a standing empty state naming the command. Load errors: `toast.error` (project rule).
- Texts: namespace `fidelity` in `web/i18n/locales/{de,en}.json` (title, heading, run.*, measure.*, region.*, reason.*, change, worse,
  tolerance, score, origins.*, empty, circularity, moment, player).

## Squad page additions (US2, US4, US5)

| Parameter | Meaning | Default |
|---|---|---|
| `face` | `ai` (image-AI face detail) or `video` (video-only face) | `ai` |
| `origins` | `1` opens the origins sheet | off |

- `SquadBar`: a switch "image-AI face detail" (`face`), a button opening the origins sheet.
- Origins sheet (`SquadOrigins.vue`, `ShadcnSheet`): the scene summary (shares measured / image-AI / default, adding up to 100 %), a figure
  select (`UiSelect`), the figure's attributes with value (where it has one: height in m, girth class, colours as swatches) and an origin
  badge; attributes `default` with source `unrecorded` are shown as such.
- `face` is also read by `/player` and `/` (through `useSceneAssets`), so the same figure shows the same layer everywhere.
- Texts: `squad.origins.*` (title, summary, attribute.<name>, origin.measured | imageAi | default, source.unrecorded), `squad.face`.

## Quality levels (FR-014)

- `quality=high|standard|low` on `/`, `/player`, `/squad`, `/compare`, `/play` (`parseQuality` in `~/lib/query`, default `standard`);
  `fx=0` = `low`, `fx=1` = `high`. `postfxOptions` takes the level (`~/lib/scene/quality.ts` maps it to post-processing, shadow map size,
  physical materials and creases).
- The scene info line shows the frame time once measured; after two 5 s windows above 33 ms a standing hint names the lower level
  (`scene.quality.slow`). Not a toast: it is a standing state.

## Light (`meta.light`)

- `createLighting(scene, meta, options)` reads `meta.light` when valid (`parseMeta` validates it): sun direction from azimuth and
  elevation, sun and sky colours and intensities, `sun.shadow.intensity`, PCF radius from the penumbra; otherwise today's values.
  `Lighting` gains `grade: { matrix, offset } | null`; `createPostfx` adds a colour-grade pass after the OutputPass when it is set
  (not at `quality=low`).
