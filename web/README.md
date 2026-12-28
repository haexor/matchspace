# MatchSpace web app

Nuxt 4 single-page app (`ssr: false`, static `generate`) with `@nuxtjs/i18n` (German default, English) and the UI layer
`@haex-space/ui`. Routes: `/` (match viewer), `/player`, `/play`, `/squad` (every figure of a scene in the T-pose), `/compare` (one player's motion with the previous one as a ghost, from `tools/motion_update.py`), `/review`, `/fidelity` (the
report of `tools/fidelity_report.py`: how close a scene is to its video, per moment and player). The scene data live in `data/<scene>` and the
models in `models/`; both stay next to the app, are git-ignored and are never copied into the build. Third-party software the build
carries (Jolt Physics for the cloth motion, MIT) is listed with its licence in `public/THIRD-PARTY-NOTICES.txt`, served next to the app.

```bash
nix develop --command pnpm -C web install     # first time
nix develop --command pnpm -C web dev         # http://127.0.0.1:8765, serves /data and /models from web/data and web/models
nix develop --command pnpm -C web lint | typecheck | test | generate
```

## The viewer as a package

`app/lib` is also the package `@matchspace/viewer` (`app/lib/package.json`, entry `viewer.ts`): the photorealistic viewer without Vue,
taken by vereinsfunk as `github:haexor/matchspace#<commit>&path:/web/app/lib`. Whatever `viewer.ts` reaches imports by relative path;
`viewer.test.ts` fails otherwise. The application that takes it lists it in Vite's `optimizeDeps.exclude` (it starts a worker) and
in Nuxt's `build.transpile`.

## Conventions

- Code, identifiers and comments are English. Every user-visible string is a catalogue key (`i18n/locales/{de,en}.json`);
  `i18n/locales/catalogue.test.ts` checks equal keys and placeholders, no markup, and that literal `t('...')` keys exist.
- Formatted texts with markup use `<i18n-t keypath="..." tag="p">` with named slots (see `review.hint`, `hintBoxes`, `hintBefore`).
- Feedback: errors are `toast.error(...)` (vue-sonner, `ShadcnSonnerToaster` is in `app.vue`), settings apply on selection,
  no inline success/error lines. Standing state (loading text, scene info line, empty state) may stay inline.
- App code imports with `~/...`. Pure logic lives in `app/lib/**` (no Vue, no DOM, tests next to the file as `*.test.ts`).
  three.js objects are never put into `ref`/`reactive`; per-frame values reach Vue only when the displayed value changes.
- Fetch paths are `useRuntimeConfig().app.baseURL + 'data/<match>/'` (use `sceneBase`), never relative or root-absolute.
- Layer components (`@haex-space/ui` 0.2.0 from git, pinned commit): all `Shadcn*` primitives (Button, Select*, Slider, Switch,
  Checkbox, Toggle, ToggleGroup, Tooltip*, Card*, Table*, Progress, NumberField*, Badge, Label, ScrollArea, Separator, Dialog*,
  Sheet*, Tabs*, ...) and `UiButton` (`icon`, `prependIcon`, `tooltip`, `variant`, `loading`), `UiButtonIcon` and the named icon
  buttons (`UiButtonAdd/Back/Close/Copy/Delete/Download/Edit/Info/Link/Menu/MoveDown/MoveUp/OpenExternal/Refresh/Reveal/Save`),
  `UiSelect` (`v-model`, `:options="[{ value, label }]"`, `label`), `UiProgress` (`:value` 0-100 or null), `UiTooltip`, `UiInput`,
  `UiTextarea`, `UiTimePicker`, `UiRadioGroupTile`, `UiDrawerModal`, `UiSidebarResizable`. Icons come from `@lucide/vue`.
  `ShadcnSlider` takes `v-model` as `number[]`.
- Time-limited exception (spec FR-008): the nine scene modules `app/lib/scene/{stadium,props,ball-trail,contact-shadows,looks,
  avatar,avatar-body,avatar-look,garments}.js` stay JavaScript and keep their code except for import specifiers; do not restyle
  them. Every other scene module, including new ones, is TypeScript.

## Frozen interfaces

### `~/lib/query`

Each parser takes `route.query` and never throws (missing/invalid gives the default; `0` is a value for numbers).

```ts
parseMatchQuery(q): MatchQuery   // match='game1', far, player|null, kit, t|null (seconds), mode, look, zoom=1, orbit=0, tilt=1,
                                 // topView, ui, labels, trail, reference (ref=0 -> false), bake (any value), layer
parsePlayerQuery(q): PlayerQuery // match, far, player|null, kit, figure, fx, frame|null (null: middle of the scene), tpose, turn, layer, cam|null
parseSquadQuery(q): SquadQuery   // match, far, kit, figure, fx, turn, side ('front' | 'back'), origins (origins=1: the origins sheet open)
parsePlayQuery(q): PlayQuery     // the parameters of every scene query: match, far, player|null, kit, figure, fx, quality, face, cloth|null
carriedSettings(q): RawQuery     // far, quality, fx, face, figure, kit as the address gives them, for links to another scene page
parseCompareQuery(q): CompareQuery // match, far, player|null, kit, figure, fx, from|null, to|null (scene seconds), speed (0.25 | 0.5 | 1, default 0.25), ghost
parseReviewQuery(q): ReviewQuery // spot|null (1-based; the page checks the upper bound)
type CameraMode = 'free' | 'follow' | 'fp'; type LookMode = 'body' | 'sticks' | 'simple'; type Layer = 'both' | 'skin' | 'cloth'
type CameraShot = { height; distance; turn; aside }   // cam=height,distance,turn[,aside]
```

`far` is read by every scene page (as the old track loader did), not only by `/`. Every scene query also carries (019):
`quality` (`high | standard | low`, `lib/scene/quality.ts`; default `standard`; `fx=0` is `low`, `fx=1` `high`; `fx` stays as
`quality !== 'low'`) and `face` (`ai | video`; `video`: every figure shows its standard face, no image-AI face). `/` also reads
`fidelity=1`: the page exposes `window.__fidelity` (`lib/scene/fidelity-hook.ts`: `setView`, `setFrame`, `capture`, `legend`, `shift`)
for the report, runs deterministically and hides the UI.

### `~/lib/scene/track` (and `~/lib/scene/meta`)

```ts
loadTrack(base: string, fetchFn: Fetcher, options?: { allowFar?: boolean, onWarning?: (w: { code: 'poseChunk', chunk, cause }) => void }): Promise<Track>
sceneBase(baseURL: string, match: string): string       // '<baseURL>data/<match>/'; throws SceneLoadError('notFound') for names outside [A-Za-z0-9._-]+
class SceneLoadError extends Error { code: 'notFound' | 'truncated' | 'tooFar' | 'ballJumps'; params: Record<string, string | number>; cause?: unknown }
parseMeta(raw: unknown): SceneMeta                       // defined in meta.ts, re-exported; throws TypeError naming the bad field
interface Track {
  meta; frames; entities: Entity[]; length; width; poses: PosesMeta | null
  playerSlots: Map<entityIndex, slot>; joints: JointDef[]; bones: BoneDef[]; jointIndex: Record<name, index>
  sample(entity, t, out: Point): boolean                 // Three coordinates, fractional frame t, false where missing
  samplePose(slot, t, root: { x, z }, out: Point[]): boolean
  preload(frame): void                                   // start loading the pose chunk of a frame (call with t + poses.chunkFrames)
  clockParts(frame): { period: number, time: 'mm:ss' }   // i18n: t('viewer.clock', { period, time })
}
```

Entities are `PlayerEntity` (`kind: 'player'`, `team`, `number?`, `label?`, `role?`) or `BallEntity`; teams, pitch, looks and
the like are typed for what the viewer reads and passed through otherwise. `Point` is anything with `set(x, y, z)` (a `Vector3`).

### `~/lib/scene/lighting`

```ts
createLighting(scene, meta, { fog: { near, far }, skyDome: boolean, shadow: { mapSize, far, half? } }): Lighting
// Lighting = { hemi, sun, sunDir, groundLight, skyDome: Mesh | null, overcast, light: SceneLight, dispose() }
// meta.light (tools/light_estimate.py, parseLight): a measured sun sets sunDir and splits today's ground irradiance by its sky share;
// a missing, invalid or sun-less (overcast) block keeps today's lighting; light.grade goes to stage.setGrade (match viewer).
// Match viewer: fog 70/420, skyDome true, mapSize min(maxTextureSize, innerWidth < 800 ? 2048 : 4096), far 400, no half (fit the shadow yourself,
// keep skyDome.position at the camera). Play preview: fog 90/420, skyDome false, mapSize 2048, far 120, half 14.
```

### Scene modules (JS, minimal changes)

```ts
loadAvatars(url, { kit?: boolean = true, layer?: 'both' | 'skin' | 'cloth' | null }): Promise<factory>   // no longer reads the URL
createLooks(meta, base, onWarning?: (code: 'looksMissing' | 'kitMissing' | 'backPatchMissing', cause) => void, options?: { face?: 'ai' | 'video' })
  -> { loadLooks, lookOf, hairOf, kitOf, outfitOf, avatarFor(entity, factory), standardFaceOf(entity) }   // avatarFor replaces the 4-line build
// kitFor prints the back number at looks.kit.teams.<team>.number (number-print.ts); entity.kit dresses a kit of one's own;
// standardFaceOf: looks.faceStandard (tools/face_standard.py) -> morph target face_<name> of the template body (face.ts setStandardFace)
```

### `useThreeStage(host, build, options?)`

```ts
useThreeStage(host: Ref<HTMLElement | null>, build: (stage: Stage) => Promise<FrameCallback>, options?: { camera?: { fov, near, far }, shadowType?, toneMappingExposure?, fx?, quality? })
  -> { status: Ref<'loading' | 'ready' | 'error'>, error: ShallowRef<unknown>, slow: Ref<boolean> }   // slow: show <QualityHint>
type Stage = { renderer, scene, camera, host, onDispose(fn), onResize(fn(width, height)), setGrade(grade | null), setLook(look, parts) }
type FrameCallback = (dt: number /* s, unclamped */, now: number /* ms */) => void   // the stage renders after it
```

Call it in `setup`; `build` runs after mount (renderer, canvas as `absolute inset-0` in `host`, `ResizeObserver` keeping renderer and
camera aspect in sync). Give `host` a size in CSS (it fills the area you choose). Register `controls.dispose()`, listeners and your own GPU
objects with `stage.onDispose`. The stage mirrors `status` to `<html data-viewer-state>` (the ready signal of the Python tools),
releases the WebGL context on unmount, and rethrows non-`SceneLoadError` errors to Vue's handler. The shadow type is
`PCFShadowMap` unless you pass another. Page workers wire
`window.__bake = { avatars, ENTITIES, setTime, frames }` themselves when `query.bake`.
With `fx: true` (the page's `q.fx`) the stage renders through `lib/scene/postfx.ts` (multisampling, GTAO, OutputPass, colour grade,
SMAA) with the settings of `quality` (`postfxOptions(fx, LEVELS[quality].postfx)`); without it the renderer draws directly. Every stage writes its mean frame time over 5 s to `<html data-frame-ms>`.

### `useSceneAssets(match, { allowFar, kit, layer, figure, fx, face, cloth })`

```ts
const assets = useSceneAssets(q.match, { allowFar: q.far, kit: q.kit, layer: q.layer })   // in setup (uses i18n, route, runtime config)
const { track, base, looks, avatars } = await assets.load(stage.onDispose)      // inside build(); avatars: Promise<factory | null>
assets.canOpenAnyway: ComputedRef<boolean>                       // quality gate refused the scene: show a button with t('scene.openAnyway')
assets.openAnyway(): void                                        // reloads the page with far=1
```

`load()` toasts `scene.error.<code>` (fixed id) for a `SceneLoadError` and rethrows it; texture and pose-chunk problems toast
`scene.warning.*`. `avatars` is `null` without poses or after a `scene.warning.modelMissing` toast; `/` can draw skeletons meanwhile,
`/player` and `/play` await it. Warning: the old `/player` and `/play` failed hard without the model; now they must handle `null`.
`figure: 'template'` (default) loads the template presets the scene's teams wear (`lib/scene/presets.ts`) and falls back to the previous
model with `scene.warning.templateMissing` while none is built; `fx: false` gives the template plain instead of physical materials.

## i18n namespaces

`common` (loading, figure, tpose, key.*), `scene` (loading, error.*, openAnyway, warning.*; shared by
all scene pages), `viewer` (page `/`: title, status.summary, status.pose.*, help, reference.*, play, seek, speed, camera.*, player,
look.*, topview.*, clock), `player` (title, heading, pose, turn, kit, layer.*, wire, play.link, status.*), `play` (title, heading,
tpose.link, hud.speed, help.*, status.*, rating.*), `review` (title, scene.placeholder, repeat.*, hint + hintBoxes + hintBefore,
keys.*, kind.*, empty, documentTitle, progress, autoNote, question.*, button.*, mapping.*, proposal.*, error.notSaved, warning.prefix,
phase.*, box.estimated), `compare` (title, heading, player, range, speed, ghost, play, pause, time, noPrevious, previousFailed, legend),
`squad` (title, heading, scene, turn, back, figure.*, face, girth.*, origins.*, empty, count, list.*), `fidelity` (the report page);
`scene.quality.*` is the slow hint of every 3D page. Add a key to both files in the same change; do not reuse a page's keys from another page except `common` and `scene`.
