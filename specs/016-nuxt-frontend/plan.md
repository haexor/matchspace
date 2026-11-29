# Plan: Feature 016 – Nuxt Frontend

> Decisions of 2026-11-28/29 that override the defaults of the plan below:
> - The owner wants Nuxt, i18n and `@haex-space/ui` ("use the current state of haex-ui, release a new version if needed").
>   Version 0.2.0 is tagged but not yet on npm (publishing failed with a 404), so the layer is installed from the git
>   repository at the pinned commit `fdc16888d8c392ab04da2f280d09f66bb8e173d2` (the tag `ui-v0.2.0`); with it `UiSelect`,
>   `UiProgress`, `UiButtonIcon` and the named icon buttons are available, and the local `OptionSelect` is not needed.
>   The dependency becomes the npm version when 0.2.0 is published.
> - The URL parameters `ferne` and `stelle` are already `far` and `spot` (feature 014); the viewer reads
>   `looks.fromPhoto.<player>.front`.
> - Code, identifiers, file names and route names are English; German and English texts live in the message catalogue
>   (`catalogue/i18n_de.json`, `catalogue/i18n_en.json` in this folder are the starting point, 184 entries grouped by page).
> - Dev port, routes, no redirects, history routing: as in the plan. Open decisions 3 to 14 take their stated defaults.

# Migration plan: MatchSpace viewer to Nuxt 4 + @nuxtjs/i18n + @haex-space/ui

Read-only planning; nothing was changed. Planned paths below are relative to the repo root the repository; the existing files that matter most are listed with absolute paths at the end.

## Findings that shape the plan

- **three.js is r170** (`REVISION = '170'` in `web/vendor/three.module.js`). The import map only aliases `three` to the vendored file; the addons in use are OrbitControls, GLTFLoader and SkeletonUtils (BufferGeometryUtils only via GLTFLoader).
- **`web/data` is a hard convention.** README, specs and about 20 Python tools take or document `web/data/<scene>`, and `tools/motion_clips.py` hardcodes `web/models/Xbot.glb`. The main checkout holds 2.1 GB there; this worktree has no `web/data` at all.
- **Published `@haex-space/ui@0.1.0` is much smaller than the layer source you pointed me to.** The only release tag is `ui-v0.1.0` (commit bf4f962, 2026-09-17); I did not query npm.
  - At that tag `Ui*` is only: `UiButton`, `UiButtonPrimary`, `UiDrawerModal`, `UiInput`, `UiInputPassword`, `UiSidebarResizable`, `UiTextarea`, `UiTimePicker`, `UiTooltip`.
  - `UiSelect`, `UiProgress`, `UiButtonIcon`, the named icon buttons and `ShadcnRadioGroup` exist only after the tag.
  - All `Shadcn*` primitives the viewer needs are in 0.1.0: Button, Select*, Slider, Switch, Checkbox, Toggle, ToggleGroup, Tooltip, Card, Table, Progress, NumberField, Badge, Label, ScrollArea, Separator, SonnerToaster.
- **haextension i18n convention** (notes, calendar, mail):
  - `@nuxtjs/i18n ^10.2.1`, `strategy: 'no_prefix'`, `defaultLocale: 'de'`, locales `de` (catch-all) and `en`, `types: 'composition'`.
  - Texts sit in per-component `<i18n lang="yaml">` blocks with `const { t } = useI18n()`.
  - Shared texts are global messages read with `useI18n({ useScope: 'global' })`.
  - Tooling: `nuxt ^4.2.2`, `ssr: false`, Tailwind 4 via `@tailwindcss/vite`, `eslint.config.mjs = withNuxt()`, `tsconfig.json` extending `./.nuxt/tsconfig.json`, Vitest 3 with `app/**/*.test.ts` next to `app/lib/*.ts`.
- **Nuxt's generated tsconfig** has `strict: true`, `noUncheckedIndexedAccess: true` and `allowJs: true`.
- **Tool couplings to the current pages:**
  - `tools/viewer_shot.py` waits on `document.getElementById('status').textContent.indexOf('Lade') !== 0`, i.e. on German text.
  - `tools/avatar_bake.py` uses `window.__bake = { avatars, ENTITIES, setTime }` and reads `document.getElementById('seek').max`.
  - `tools/review_server.py` serves a strict whitelist (`/`, `/review.js`, `/review.css`, `/spots`, `/video`, `/answer`), and its contract says the page loads nothing external and sets no cookies.
  - `tools/bench_server.py` and the `photo_ai_bench.py` report do not touch `web/`; they are out of scope.
- **Other work in flight.** Seven open branches change `web/*.js` (mostly `avatar.js`, `garments.js`, `looks.js`); `main` has also diverged in `web/`. This worktree's HEAD moved while I was reading (17e8b81 to 36c8def) and has uncommitted tool changes, so the migration needs its own worktree and branch.
- **Constitution process rules.**
  - A primary landing goes through speckit, so this is `specs/006-...`.
  - It forbids agent attribution in commits, including `Co-authored-by` trailers.
  - `.gitignore` has an unanchored `models/`, so no source folder may be named `models`.

## 1. Target layout

**Convert `web/` in place; it becomes the Nuxt project root.** `web/data/` and `web/models/` stay exactly where they are, so every tool path and README command keeps working.

```
web/
  package.json  pnpm-lock.yaml  nuxt.config.ts  tsconfig.json  eslint.config.mjs  vitest.config.ts  .gitignore
  i18n/locales/de.json  en.json        shared catalogue
  app/
    app.vue   assets/css/main.css
    pages/        index.vue  player.vue  play.vue  review.vue
    components/   OptionSelect.vue  viewer/  play/  review/
    composables/  useThreeStage.ts  useSceneAssets.ts
    lib/          query.ts  scene/  play/  review/     framework-free, tests colocated as *.test.ts
  data/  models/                        unchanged, git-ignored, never copied into the build
```

**SPA with static generate.** `ssr: false`, since everything is WebGL plus client-side fetches. `nuxt generate` writes `web/.output/public`. History-mode routing with `nitro.prerender.routes: ['/', '/player', '/play', '/review']` gives each route its own shell, so the main URL `/?match=...&t=...` stays byte-identical and `viewer_url()` with its tests does not change. Hash mode (as the haextension apps use) would move the query behind `#` and break every documented URL.

**Data in dev.** Dev-only extra public dirs; I read the nitropack 2.12.9 dev server: it uses `serve-static` (Range support) and returns a real 404 for missing files under a non-root base.

```ts
// web/nuxt.config.ts (core)
const local = (p: string) => fileURLToPath(new URL(p, import.meta.url))
export default defineNuxtConfig({
  compatibilityDate: '2025-07-15',
  extends: ['@haex-space/ui'],
  modules: ['@nuxt/eslint', '@nuxtjs/i18n'],
  ssr: false,
  devServer: { port: 8765 },                      // README links keep working
  css: ['~/assets/css/main.css'],
  build: { transpile: ['reka-ui'] },
  app: { head: { htmlAttrs: { class: 'dark' } } },
  experimental: { appManifest: false },           // no /_nuxt/builds/* requests (review whitelist, console errors)
  ignore: ['data/**', 'models/**'],
  nitro: { prerender: { routes: ['/', '/player', '/play', '/review'] } },
  vite: {
    plugins: [tailwindcss()],
    server: { watch: { ignored: ['**/web/data/**', '**/web/models/**'] } },
    optimizeDeps: { include: ['three', 'three/addons/controls/OrbitControls.js',
      'three/addons/loaders/GLTFLoader.js', 'three/addons/utils/SkeletonUtils.js'] },
  },
  $development: { nitro: { publicAssets: [
    { dir: local('./data'), baseURL: '/data', maxAge: 0 },
    { dir: local('./models'), baseURL: '/models', maxAge: 0 },
  ] } },
  i18n: { strategy: 'no_prefix', defaultLocale: 'de', types: 'composition',
    detectBrowserLanguage: { useCookie: false },  // review contract: no cookies
    locales: [{ code: 'de', language: 'de-DE', file: 'de.json', isCatchallLocale: true },
              { code: 'en', language: 'en-US', file: 'en.json' }] },
  typescript: { strict: true, tsConfig: { compilerOptions: { noUncheckedIndexedAccess: false } } },
})
```

**Data in the static build.** Nothing is copied. The Python server overlays the two trees, about six lines in `viewer_shot.serve()`:

```python
BUILD = WEB / ".output" / "public"
class Viewer(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        local = path.split("?", 1)[0]
        self.directory = str(WEB if local.startswith(("/data/", "/models/")) else BUILD)
        return super().translate_path(path)
```

**Fetch paths.** Never relative (`data/...` breaks on `/player/`) and never root-absolute (breaks under a sub-path). Build them from `useRuntimeConfig().app.baseURL`: `${baseURL}data/${match}/` and `${baseURL}models/player/player.glb`. For sub-path hosting, build with `NUXT_APP_BASE_URL=/x/` and copy the chosen `data/<scene>` and `models/player` next to the output. Validate `match` against `^[A-Za-z0-9._-]+$`; today it goes into the path unchecked.

**Tool code that must change:**

| File | Change |
|---|---|
| `tools/viewer_shot.py` | Add `BUILD` and the overlay `serve()`. Exit with "build the viewer first: `nix develop --command pnpm -C web generate`" when `BUILD/index.html` is missing. Replace `LOADING` with `document.documentElement.dataset.viewerState` being set and not `'loading'`. Pass `locale="de-DE"` to `new_page` so screenshots stay German. `viewer_url()` is unchanged. |
| `tools/avatar_bake.py` | Call `viewer_shot.serve()`; read the last frame from `window.__bake.frames - 1` instead of `#seek`. |
| `tools/review_server.py` | `WEB` becomes the build dir. `GET /` answers 302 to `/review`. `GET /review` and `/review/` serve `review/index.html`. `GET /_nuxt/<name>` serves only names matching `[A-Za-z0-9._-]+` that exist, with type by suffix. Everything else stays 404; Host and Origin checks are untouched. Print `http://127.0.0.1:PORT/review`. |
| `tests/test_viewer_shot.py`, `tests/test_review_server.py` | Add overlay cases; change the fixture to a fake build (`review/index.html`, `_nuxt/app.js`); assert the redirect, the asset route, and 404 for `/_nuxt/../x` and `/_nuxt/sub/x.js`. |
| `README.md`, `docs/play/README.md`, `specs/003-own-reference/contracts/review-api.md` | New start commands, routes, the `far` and `spot` parameters, viewer structure. |
| `.gitignore` | Unchanged; add `web/.gitignore` with `node_modules/ .nuxt/ .output/ dist`. |

## 2. Route map

No redirects: static hosting cannot redirect, and the docs are updated in the same change.

| Old | New | Query |
|---|---|---|
| `/` or `/index.html` | `/` | Unchanged: `match` (default `game1`), `t`, `mode=free\|follow\|fp`, `player`, `look=body\|sticks\|simple`, `zoom`, `orbit`, `tilt`, `view=top`, `ui=0`, `labels=0`, `trail=0`, `ref=0`, `bake=1`, `kit=0`, `layer=skin\|cloth`. Renamed: `ferne=1` becomes `far=1`. |
| `/spieler.html` | `/player` | `match`, `player`, `frame`, `tpose=1`, `layer`, `kit=0`, `cam=h,d,turn[,aside]`; all unchanged. |
| `/spielen.html` | `/play` | `match`, `player`, `kit=0`. |
| review server `/` | `/review` | `stelle=N` becomes `spot=N`, written with `router.replace`. |

- `app/lib/query.ts` parses each page's query once into a typed options object. It keeps today's `numberParam` rule: missing, empty or non-numeric gives the fallback, and 0 is a value.
- `/player` keeps writing `player`, `frame`, `layer`, `tpose` and `kit` back to the query, but without a page reload.
- Links between pages are `<NuxtLink :to="{ path: '/play', query: { match, player } }">`.

## 3. Modules, components, composables

**Principle:** three.js stays imperative and non-reactive; Vue owns only UI state. No THREE object goes into `ref` or `reactive` (plain variables or `shallowRef`). Per-frame values reach Vue only when the displayed value changes: the rounded frame for slider and clock, and about 10 Hz for speed and stamina.

**three.js source.** `three` pinned exactly to `0.170.0` (no caret: `avatar.js`, `garments.js` and `stadium.js` patch r170 shader chunks by string in `onBeforeCompile`) plus `@types/three 0.170.0`. Imports become `three/addons/...`; `web/vendor/` is deleted. Before deleting, diff the vendored files against `node_modules/three` to confirm they are unmodified.

**Framework-free modules in `app/lib/`:**

| New | From | Notes |
|---|---|---|
| `scene/track.ts` + test | `track.js` | No top-level await, no DOM, no module state. `loadTrack(base, fetchFn)` returns an instance with `sample`, `samplePose`, `preload`, slots, joints and `clockParts(frame)`. `parseMeta(unknown)` validates the fields the viewer relies on. Throws `SceneLoadError` with code `notFound`, `truncated`, `tooFar` or `ballJumps` and a `cause`. Adds a byte-length check for pose chunks, which today has none. |
| `scene/match-scene.ts` | `main.js` | `createMatchScene(stage, track, options, callbacks)`: actors, skeleton instancing, marker, follow and first-person camera, shadow fitting, picking. Returns `{ update(dt), setTime, setPlaying, select, setMode, setLook, topView, avatars }`. Callbacks: `onFrame(frame)`, `onChange(state)`. Target under 400 lines. |
| `scene/lighting.ts` | `main.js`, `spielen.js` | Hemisphere light, sun, sky dome and `groundLight`. It is duplicated today, and the comment says it must match. |
| `scene/{stadium,props,ball-trail,contact-shadows,looks,avatar,avatar-body,avatar-look,garments}` | same names | Moved with `git mv`. `avatar` loses its `location` reads: `loadAvatars(url, { kit, layer })`. `looks` gains `avatarFor(entity, factory)` (the 4-line build is repeated three times today) and an `onWarning(code)` callback instead of German `console.warn`. |
| `play/{profile,movement,runner}.ts` + tests | same names | Already pure. `ATTRIBUTES` becomes keys only. |
| `review/{geometry,draw,api}.ts` + tests | `review.js` | Crop and zoom, box interpolation (gap of 2 s at most), next open spot, canvas drawing with the translated "estimated" label passed in, `fetchSpots` and `postAnswer` with shape checks. |
| `query.ts` + test | all four | See section 2. |

**TypeScript or JS.** The end state is TypeScript everywhere with `strict: true`, reached in two phases.

- **Phase A (the migration).** Everything new and all pure logic is strict TS without `any`: `track`, `query`, `play/*`, `review/*`, `match-scene`, `lighting`, composables, components. The nine moved scene modules stay `.js`, changed only in import specifiers and the `location` removal. That is an explicit, time-limited opt-out, to be recorded in the spec.
  - Why: seven open branches edit exactly those files, and a pure `git mv` lets them rebase through rename detection.
  - It also follows the constitution's rule to keep mechanical moves apart from behaviour changes.
- **Phase B (follow-up, parallel).** Convert them file by file with no behaviour change, each checked by screenshot comparison.
- **Realistic typing level for three.js scene code:**
  - Exported signatures and domain types fully typed: `SceneMeta`, `Entity`, `JointIndex`, `Kit`, `Look`, `Outfit`, `Avatar { root, setPose }`.
  - Scratch vectors typed by inference.
  - Three small helpers that throw instead of casting: `attribute(geometry, name)`, `bone(model, name)` and an `isSkinnedMesh` guard.
  - `Material | Material[]` narrowed once at load.
  - Template-literal keys for the `Left`/`Right` bone maps.
  - `noUncheckedIndexedAccess` off (the explicit opt-out in the config above). It is not part of `strict`, and with it every `Int16Array` read and every `joints[i]` becomes `number | undefined`, which would bury the pose and track maths in assertions.

**Composables:**

- `useThreeStage(host, build)`. This is real duplication: three pages repeat the renderer setup.
  - `onMounted`: create the renderer (pixel ratio capped at 2, neutral tone mapping, shadows), scene and camera. Append the canvas to `host` as `absolute inset-0`. A `ResizeObserver` on `host` replaces today's manual bar and reference-height arithmetic.
  - Then `frame = await build(stage)` and `renderer.setAnimationLoop`. It maintains `status` (`loading`, `ready`, `error`) and mirrors it to `<html data-viewer-state>` via `useHead`.
  - After every `await`, check a `disposed` flag in case the user navigated away.
  - `onBeforeUnmount`: `setAnimationLoop(null)`, run `stage.onDispose` callbacks (`controls.dispose()`), disconnect the observer, `renderer.dispose()`, `renderer.forceContextLoss()`, remove the canvas.
  - Window listeners use `useEventListener` from `@vueuse/core`, which the layer already requires.
  - Rule: no module-level object that owns GPU resources; `bodyGeo` in `main.js` moves into the factory.
- `useSceneAssets(match, { allowFar, kit, layer })`. Loads track, looks and avatar factory, and maps `SceneLoadError` codes and looks warnings to toasts. Three callers.

**Components:**

- `viewer/TransportBar.vue`, `viewer/SceneInfo.vue`, and `viewer/ReferenceVideo.vue` (exposes `sync(frame, playing, speed)`, called from the frame callback).
- `play/Hud.vue`.
- `review/SpotList.vue`, `review/Stage.vue` (canvas, video, timeline), `review/Question.vue`.
- `OptionSelect.vue`.
- The `/player` bar stays inline in its page; that page also keys its stage on `layer` and `kit`, so a change remounts cleanly instead of reloading.

**Hooks kept for tools:** `window.__bake = { avatars, ENTITIES, setTime, frames }` when `bake=1`.

## 4. haex-ui mapping (0.1.0 only)

| Today | Replacement |
|---|---|
| Play/pause, "Von oben", review choice buttons | `UiButton` (`icon`, `tooltip`, `variant="outline"`), icons from `@lucide/vue` |
| `#seek`, `#frame` range inputs | `ShadcnSlider` (model is `number[]`) |
| All `<select>`: speed, camera, player, look, figure, layer, review mapping | `ShadcnSelect` + Trigger, Value, Content, Item, wrapped once in `OptionSelect.vue` (about 25 lines, options array); replace it with `UiSelect` once a newer layer is published |
| "Original" button with `aria-pressed` | `ShadcnToggle` |
| Checkboxes: turntable, T-pose, kit, wireframe, repeat | `ShadcnSwitch` + `ShadcnLabel`; they apply on selection |
| Number input 1 to 99 (review) | `ShadcnNumberField` |
| Spot list | `ShadcnScrollArea`; letter chips as `ShadcnBadge` with inline colour |
| Play HUD panel | `ShadcnCard` |
| Titles on controls | `UiTooltip` |
| Status and error lines | `ShadcnSonnerToaster` in `app.vue`, `toast` from `vue-sonner` |

**Toast rules applied:**

- Load failures, "answer not saved" and server warnings become toasts.
- "Mit &ferne=1 trotzdem öffnen" becomes an "Open anyway" button without a message line.
- Standing state stays inline: the loading text, the scene info line (source, Hz, pitch size, pose provenance), the look status on `/player` and the empty state on `/review`.

**Stays custom:** the canvases, the title and info overlay, help texts with `<kbd>`, the reference video and its tag, the stamina bar and ratings list in the HUD, and the review timeline, phase label and hint.

## 5. i18n

- **Setup.** haextension convention: component-local texts in `<i18n lang="yaml">` blocks (de and en) with short camelCase keys. Texts used by several components or by error codes go into `web/i18n/locales/{de,en}.json` with feature-first keys, read with `useI18n({ useScope: 'global' })`.
- **Locale.** Default `de`; browser language detection without a cookie; no switcher. `app.vue` sets `<html lang>`.
- **Numbers.** Speed options are formatted with `n()` ("0,25×" and "0.25×"), not keys.
- **Check.** A small Vitest test asserts that both JSON files have the same key set.
- **Not covered.** `res.error` and `warnings` come from Python in German and are shown verbatim in the toast.

**Shared catalogue:**

| Key | de | en |
|---|---|---|
| `scene.loading` | Lade Spieldaten … | Loading match data … |
| `scene.error.notFound` | Spieldaten unter {path} nicht gefunden. Siehe README. | Match data not found at {path}. See the README. |
| `scene.error.truncated` | {file}: {got} Werte, erwartet {expected} | {file}: {got} values, expected {expected} |
| `scene.error.tooFar` | Szene nicht geladen: zu fern (Spieler am Ball {height} px hoch, nötig ab {min}) | Scene not loaded: too far away (player on the ball {height} px tall, {min} needed) |
| `scene.error.ballJumps` | Szene nicht geladen: Ball springt in {count} Bildern | Scene not loaded: the ball jumps in {count} frames |
| `scene.openAnyway` | Trotzdem öffnen | Open anyway |
| `scene.warning.modelMissing` | Körpermodell nicht geladen, zeige Skelette. | Body model not loaded, showing skeletons. |
| `scene.warning.looksMissing` | Videotextur nicht geladen, zeige Mannschaftsfarben. | Video texture not loaded, showing team colours. |
| `scene.warning.kitMissing` | Kit-Blatt nicht geladen. | Kit sheet not loaded. |
| `scene.warning.backPatchMissing` | Rückenpartie nicht geladen. | Back patch not loaded. |
| `avatar.face.videoAndPhoto` | Gesicht und Haut aus Video und Foto | Face and skin from video and photo |
| `avatar.face.video` | Gesicht und Haut aus dem Video | Face and skin from the video |
| `avatar.face.none` | keine Videotextur | no video texture |
| `avatar.face.default` | Standardkörper | Default body |
| `avatar.clothing.kit` | Kleidung vom Kit | clothing from the kit |
| `avatar.clothing.bodyTexture` | Kleidung aus der Körpertextur | clothing from the body texture |
| `avatar.clothing.defaultWithKit` | Standardkörper mit Kit | default body with kit |
| `review.kind.*` | Verdeckung, Spurende, Spurbeginn, Trennung, Verbindung, Nummer prüfen, Nummer unsicher, Veo sieht anders, Kontrolle | Occlusion, Track end, Track start, Split, Link, Check number, Number uncertain, Veo differs, Control |

The `review.kind` keys are `occlusion`, `end`, `start`, `split`, `link`, `number`, `numberUnsure`, `veo`, `control`, in that order.

**`/` (index.vue, TransportBar, SceneInfo, ReferenceVideo):**

| Key | de | en |
|---|---|---|
| `title` | MatchSpace Viewer | MatchSpace Viewer |
| `help` | Spieler anklicken zum Auswählen · Leertaste: Start/Stopp · ←/→: 5 s · ,/.: Einzelbild · Ich-Perspektive: ziehen zum Umsehen | Click a player to select · Space: play/pause · ←/→: 5 s · ,/.: single frame · First person: drag to look around |
| `play` | Start/Stopp (Leertaste) | Play/pause (Space) |
| `timeline` | Zeitleiste | Timeline |
| `speed` | Tempo | Speed |
| `camera` | Kamera | Camera |
| `mode.free` / `mode.follow` / `mode.fp` | Frei / Spieler folgen / Ich-Perspektive | Free / Follow player / First person |
| `player` | Spieler | Player |
| `look` | Darstellung | Rendering |
| `lookOption.body` / `.sticks` / `.simple` | Körper / Skelett / Einfach | Body / Skeleton / Simple |
| `reference` | Original | Original |
| `referenceTooltip` | Originalvideo unter der Szene ein/aus | Show or hide the original video below the scene |
| `topView` | Von oben | Top view |
| `topViewTooltip` | Taktikansicht von oben | Tactical view from above |
| `clock` | {period}. Hz {time} | Half {period} · {time} |
| `pose.synthetic` | Körperhaltung: aus den Laufwegen erzeugt (Platzhalter) | Body pose: generated from the running paths (placeholder) |
| `pose.estimated` | Körperhaltung: aus dem Video geschätzt | Body pose: estimated from the video |
| `pose.estimatedShare` | Körperhaltung: {percent} % der Bilder mit im Video erkannten Gelenken, sonst natürliche Bewegung im Takt | Body pose: {percent} % of the frames with joints detected in the video, otherwise natural motion in rhythm |
| `tag` | Original (Veo-Video, nur lokal) | Original (Veo video, local only) |

**`/player`:**

| Key | de | en |
|---|---|---|
| `title` | MatchSpace · Spieler einzeln | MatchSpace · Single player |
| `heading` | Spieler | Player |
| `figure` | Figur | Figure |
| `poseFrame` | Pose (Bild) | Pose (frame) |
| `turntable` | Drehteller | Turntable |
| `tpose` | T-Haltung | T-pose |
| `kit` | Kit aus KI-Blatt | Kit from AI sheet |
| `layer` | Schicht | Layer |
| `layerOption.both` / `.skin` / `.cloth` | Figur mit Trikot / nackt (ohne Kleidung) / nur Trikot, Hose, Stutzen | Figure with kit / bare (no clothing) / shirt, shorts and socks only |
| `wireframe` | Raster der Textur | Texture grid |
| `control` | Steuern (W A S D) → | Control (W A S D) → |
| `restPose` | Grundhaltung (T) | Rest pose (T) |
| `poseLoading` | Haltung wird geladen … (oder in diesem Bild nicht erkannt) | Loading pose … (or not detected in this frame) |

**`/play` (page and Hud):**

| Key | de | en |
|---|---|---|
| `title` | MatchSpace · Spieler steuern | MatchSpace · Control a player |
| `heading` | Spieler steuern | Control a player |
| `figure` | Figur | Figure |
| `viewTpose` | T-Haltung ansehen | View T-pose |
| `speed` | Tempo | Speed |
| `key.shift` / `key.space` | Umschalt / Leertaste | Shift / Space |
| `help.run` / `.sprint` / `.jump` / `.shoot` | laufen / sprinten / springen / schießen | run / sprint / jump / shoot |
| `help.camera` | Maus ziehen: Kamera drehen · Rad: Abstand | Drag the mouse: rotate camera · Wheel: distance |
| `attribute.pace` … `.passing` | Tempo, Beschleunigung, Wendigkeit, Sprungkraft, Ausdauer, Dribbling, Zweikampf, Schuss, Passspiel | Pace, Acceleration, Agility, Jumping, Stamina, Dribbling, Tackling, Shooting, Passing |

**`/review` (page, SpotList, Stage, Question):**

| Key | de | en |
|---|---|---|
| `title` | MatchSpace – strittige Stellen | MatchSpace – disputed spots |
| `titleSpot` / `progress` prefix | Stelle {n} von {total} – {scene} | Spot {n} of {total} – {scene} |
| `progress` | Stelle {n} von {total} · automatisch {auto} · von Hand {manual} · offen {open} | Spot {n} of {total} · automatic {auto} · by hand {manual} · open {open} |
| `repeat` | Wiederholung | Repeat |
| `repeatTooltip` | Zweites Entscheiden zur Prüfung der Wiederholbarkeit (zählt nicht für die Referenz) | Second decision to check repeatability (does not count towards the reference) |
| `hint` | the paragraph | same paragraph in English |
| `empty` | Keine strittigen Stellen in dieser Szene. | No disputed spots in this scene. |
| `autoNote` | Die Auswertung hat diese Stelle selbst beantwortet, weil das Aussehen eindeutig ist. Ändern geht, Weiterblättern genügt sonst. | The evaluation answered this spot itself because the appearance is unambiguous. You can change it; otherwise just move on. |
| `question.numberConfirm` | {kinds}: Trägt {letter} die Nummer {number}? | {kinds}: Does {letter} wear number {number}? |
| `question.numberAsk` | {kinds}: Welche Nummer trägt {letter}? (leer lassen, wenn nicht lesbar) | {kinds}: Which number does {letter} wear? (leave empty if unreadable) |
| `question.control` | Kontrolle: Ist {letter} nach der Marke dieselbe Person wie davor? | Control: Is {letter} the same person after the mark as before? |
| `question.mapping` | {kinds}: Wer ist nach der Marke wer? | {kinds}: Who is who after the mark? |
| `choice.correct` / `.correctWith` | Stimmt (Enter) / Stimmt: {text} (Enter) | Correct (Enter) / Correct: {text} (Enter) |
| `choice.saveNumber` / `.saveMapping` | Nummer speichern / Zuordnung speichern | Save number / Save mapping |
| `choice.unreadable` / `.unclear` | Nicht lesbar (U) / Unklar (U) | Unreadable (U) / Unclear (U) |
| `choice.swapped` / `.otherPerson` | Vertauscht (V) / Andere Person (N) | Swapped (V) / Other person (N) |
| `mapping.sameAs` | Box {letter} nachher sitzt auf derselben Person wie | Box {letter} after sits on the same person as |
| `mapping.before` | Box {letter} vorher | Box {letter} before |
| `mapping.other` | keine der Boxen von vorher (andere Person) | none of the boxes from before (other person) |
| `mapping.unclear` | unklar | unclear |
| `mapping.gone` | Box {letter} gibt es nachher nicht mehr (nichts zu entscheiden) | Box {letter} no longer exists afterwards (nothing to decide) |
| `mapping.proposal` / `.proposalNew` | Box {after} nachher = Box {before} vorher / … = neue Person | Box {after} after = Box {before} before / … = new person |
| `phase.before` / `.after` | vorher / nachher | before / after |
| `estimated` | {letter} (geschätzt) | {letter} (estimated) |
| `saveFailed` | Antwort nicht gespeichert: {message} | Answer not saved: {message} |
| `warning` | Hinweis: {warnings} | Note: {warnings} |
| `keys.*` | stimmt, vertauscht, andere Person (eine Spur), unklar, blättern, Pause, Bild zurück/vor, Zoom, langsam | correct, swapped, other person (one track), unclear, browse, pause, frame back/forward, zoom, slow |

The hint uses `<i18n-t>` slots for the two `<em>` phrases and the `<kbd>`.

## 6. Tooling

```json
"scripts": { "dev": "nuxt dev", "generate": "nuxt generate", "postinstall": "nuxt prepare",
             "typecheck": "nuxt typecheck", "lint": "eslint .", "test": "vitest run" }
```

- **Run** as `nix develop --command pnpm -C web <script>`. A fresh worktree first needs `pnpm -C web install --frozen-lockfile`.
- **Dependencies:** `nuxt ^4.2.2`, `vue`, `vue-router`, `@nuxtjs/i18n ^10.2.1`, `@haex-space/ui 0.1.0`, `three 0.170.0`, and the layer's peers: `reka-ui`, `@lucide/vue`, `vue-sonner`, `vaul-vue`, `embla-carousel-vue`, `class-variance-authority`, `clsx`, `tailwind-merge`, `@internationalized/date`, `@vueuse/core`, `tailwindcss`, `@tailwindcss/vite`, `tw-animate-css`. The peers are needed because the layer registers every component globally.
- **Dev dependencies:** `@types/three 0.170.0`, `@nuxt/eslint`, `eslint`, `typescript`, `vue-tsc`, `vitest ^3.2`.
- **Left out:** pinia, `@nuxt/icon`, `shadcn-nuxt`, `@nuxtjs/color-mode`, zod, prettier, jsdom, a JS Playwright.
- **`tsconfig.json`:** `{ "extends": "./.nuxt/tsconfig.json" }`.
- **`eslint.config.mjs`:** `withNuxt({ ignores: ['data/**', 'models/**'] })`.
- **`vitest.config.ts`:** as in haex-notes (alias `~` to `app`, environment `node`), include `app/**/*.test.ts` and `i18n/**/*.test.ts`.
- **`main.css`:**
  ```css
  @import "tailwindcss" source("../..");   /* scan web/app only, never data/ */
  @import "tw-animate-css";
  @import "@haex-space/ui/assets/css/theme.css";
  @source "../../../node_modules/@haex-space/ui/components";
  @custom-variant dark (&:is(.dark *));
  ```
- **Vitest targets:** query parsing, track sampling (missing marker, chunk boundary, truncated file, coordinate mapping), clock parts, physics monotonicity and movement bounds, runner foot contact, review geometry, review API shape checks with a stub `fetch`, catalogue key parity.
- **Screenshots** stay with `tools/viewer_shot.py`.
- **Import rule:** app code uses `~/...`, never `@/lib/...`; the layer aliases `@/lib/utils` to its own file.

## 7. Implementation steps

**Sequential:**

- **S0. Spec and baseline.** Owns `specs/006-.../*`. Creates a new worktree and branch. Decides whether the open viewer branches land first. Captures baseline screenshots with the current viewer (three scenes; free, follow and fp; with and without UI) into `data/work/`.
- **S1. Scaffold.** Owns all `web/` config files, `web/.gitignore`, `app/app.vue`, `main.css`, `i18n/locales/*` (the complete shared catalogue above) and four stub pages.
  - Does the `git mv` of the nine scene modules into `app/lib/scene/` with import-specifier changes only, and `git rm -r web/vendor`.
  - Done when `lint`, `typecheck` and `generate` pass, `web/.output/public/player/index.html` exists, a styled `ShadcnButton` renders, and `/data/game1/meta.json` is served in dev.
- **S2. Foundation.** Owns `app/lib/scene/track.ts` (+test, via `git mv web/track.js`), `app/lib/query.ts` (+test), `app/lib/scene/lighting.ts`, `app/composables/useThreeStage.ts`, `app/composables/useSceneAssets.ts`, `app/components/OptionSelect.vue`, the `loadAvatars` options and the `avatarFor` and `onWarning` additions. This freezes the interfaces for the parallel steps.

**Parallel after S2** (each worker owns its SFC `<i18n>` blocks and deletes the old files it replaces):

- **P1. Match viewer.** `pages/index.vue`, `components/viewer/*`, `lib/scene/match-scene.ts`; removes `web/index.html`, `web/main.js`, `web/reference.js`.
- **P2. Player page.** `pages/player.vue`; removes `web/spieler.html` and `web/spieler.js`.
- **P3. Play page.** `pages/play.vue`, `components/play/Hud.vue`, `lib/play/*` with tests; removes `web/spielen.*`, `web/profile.js`, `web/movement.js`, `web/runner.js`.
- **P4. Review.** `pages/review.vue`, `components/review/*`, `lib/review/*` with tests, `tools/review_server.py`, `tests/test_review_server.py`, `specs/003-own-reference/contracts/review-api.md`; removes `web/review/*`.
- **P5. Python viewer tools.** `tools/viewer_shot.py`, `tools/avatar_bake.py`, `tests/test_viewer_shot.py`. Depends only on the contract: `data-viewer-state`, `__bake.frames` and the build dir.

**Sequential:**

- **I1. Integration and docs.** Owns `README.md` and `docs/play/README.md`. Runs lint, typecheck, test, generate and the Python unittests; compares `viewer_shot` screenshots against the S0 baselines; does one bake run and one review session against `review_server.py`.

**Parallel follow-up (phase B typing, one PR each, verified by screenshot comparison):**

- **T1.** `props`, `ball-trail`, `contact-shadows`.
- **T2.** `stadium`.
- **T3.** `looks`.
- **T4.** `avatar-body`, `avatar-look`.
- **T5.** `garments`.
- **T6.** `avatar`, after T4 and T5.

**Risks:**

| Risk | Mitigation |
|---|---|
| Per-route shells under `ssr: false` (I expect `nitro.prerender.routes` to emit them but did not run it) | S1 acceptance check. Fallback: serve `200.html` for extension-less paths in the two Python servers. |
| Headless WebGL: `viewer_shot.py` exits 1 on any console error | `appManifest: false`; no missing assets; three pinned exactly. Software GL args are unchanged. |
| Two copies of three in dev (addons importing a second instance) | The `optimizeDeps.include` list above. |
| Missing data file answered with HTML and status 200 on hosts with SPA fallback | `parseMeta`, the existing tracks length check and the new pose-chunk length check. Keep `cache: 'no-cache'`. Nuxt dev returns a real 404 (read in the nitro code). |
| Sub-path hosting | Build-time `NUXT_APP_BASE_URL`; all fetch paths derived from `app.baseURL`. |
| GL context leaks on hot reload and on client-side navigation between pages (new: today every page change is a full load) | The `useThreeStage` teardown with `forceContextLoss()`; no page transitions; no module-level GPU objects. Known ceiling: switching figures on `/player` does not dispose the old avatar (as today); upgrade path is `avatar.dispose()`. |
| Nuxt and Tailwind crawling 2.1 GB in the project root | `ignore`, `watch.ignored`, `source("../..")`, ESLint ignores. |
| Tailwind not seeing layer classes through the pnpm symlink | S1 check; the layer README documents this `@source` path. |
| Review page behind the Python server | Asset whitelist, redirect, no cookie. `/spots`, `/answer` and `/video` stay root-absolute, so `/review` only works behind `review_server.py`; under `pnpm dev` it shows an error toast. |
| Keyboard with reka controls | The global handler must ignore events from `[role=combobox]`, `[role=listbox]`, `[role=slider]` and inputs. With the slider focused, arrow keys step one frame instead of 5 s. |
| Open branches on the moved files | Pure `git mv` commit; land or rebase them before S1. |
| Worktrees without `web/data` | Existing gap; screenshots need a checkout that has the data. |
| `packageManager` pin triggering a pnpm self-download | Leave it out, or pin to the devShell's pnpm version. |
| Vendored three files possibly patched | Diff before deleting. |

## Decisions where you may want a say

1. **Location.** Default: convert `web/` in place. Alternative: a new folder, leaving `web/` as a data-only directory.
2. **Layer version.** Default: build against `@haex-space/ui@0.1.0` with one local `OptionSelect.vue`. Alternative: publish 0.2.0 first and use `UiSelect`, `UiProgress` and the named icon buttons.
3. **Scene module typing.** Default: two phases, moved as JS now and typed in follow-up PRs. Alternative: convert everything in one sweep, at the cost of conflicts with seven open branches.
4. **`noUncheckedIndexedAccess`.** Default: off, stated in `nuxt.config.ts`. Alternative: keep the Nuxt default and accept assertions throughout the numeric code.
5. **i18n shape.** Default: haextension style, SFC blocks plus a small shared JSON catalogue. Alternative: everything in `de.json` and `en.json`, which gives one reviewable catalogue but makes parallel workers collide.
6. **Language selection.** Default: `de`, browser detection without a cookie, no switcher, screenshots pinned to German via Playwright's locale. Alternative: a switcher or a `lang` query parameter. I used `en-US` where haextension writes `en-EN`.
7. **Routing.** Default: history mode with per-route shells and identical main URL. Alternative: hash mode as in the haextension apps.
8. **Old URLs.** Default: no redirects; `ferne` and `stelle` are renamed without aliases, marked as a breaking change.
9. **Static serving.** Default: the Python overlay in `viewer_shot.serve()`, with no Node-free command for humans (they use `pnpm dev`). Alternatives: symlinks in the build output, or a small `tools/viewer_server.py` CLI.
10. **Theme.** Default: always dark via a static `class="dark"`, which also makes the review page dark (today it follows the OS). Alternative: add `@nuxtjs/color-mode`.
11. **Review dev loop.** Default: `/review` works only behind `review_server.py`. Alternative: a dev-only `nitro.devProxy` for `/spots`, `/answer` and `/video` with rewritten Host and Origin.
12. **Server texts.** Default: Python's German errors and warnings are shown verbatim. Alternative: a follow-up that returns codes so they can be translated.
13. **Formatter.** Default: none, ESLint only, as in haextension.
14. **Dev port.** Default: 8765, so README links stay valid.
