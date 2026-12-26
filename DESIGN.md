# DESIGN.md: how MatchSpace looks and behaves

<!--
  Written by /speckit-design-init. Rules for this document:
  - It names tokens, components and layouts. It repeats no value: a colour,
    a length or a duration lives in the code and is referred to by its name,
    so this document cannot drift from the code.
  - Every component and layout carries the path where it lives.
  - Delete a section that does not apply and say so in one line, so a reader
    knows it was decided and not forgotten.
-->

**Extends**: none. `@haex-space/ui` (a Nuxt layer, `extends` in `web/nuxt.config.ts`) supplies the
theme tokens and the `Shadcn*` and `Ui*` components, but has no design document of its own; this
document states how MatchSpace uses them.

## 1. Character

MatchSpace is a viewer for reconstructed football scenes: the 3D scene is the content, and the
interface stays out of its way. Controls sit in translucent bars over the scene, in small text;
pages without a scene (reports, reviews) are plain documents. Colour carries meaning only through
the state tokens (success, warning, error, destructive); everything else is neutral.

The interface MUST work in both the light and the dark theme. The user chooses with a switch
(`ThemeSwitch`, in the bar of every page); the choice is kept in the browser, and without one the
interface is dark. The class `dark` on `<html>` switches the tokens (`web/app/lib/theme.ts`).

## 2. Colour and tokens

**Values live in**: `@haex-space/ui/assets/css/theme.css` (light and `.dark`), imported by
`web/app/assets/css/main.css`. MatchSpace uses the haex-ui values unchanged, including its primary
colour; a change goes into `main.css` as an override of the token, never into a component.

| Token / role | Use |
| ------------ | --- |
| `background`, `foreground` | page and stage background, body text |
| `background` with opacity, plus `backdrop-blur` | bars and hints over the 3D scene, so the scene stays visible |
| `muted-foreground` | secondary text: labels, units, hints, empty states |
| `primary` | the main action of a view, where there is one |
| `border`, `input`, `ring` | as haex-ui defines them |
| `success` | a measured value within its target, a confirmed answer, a ready state |
| `warning` | a value near its limit, a proposal that still needs confirming |
| `error` | a failed load or check |
| `destructive` | an action that removes or overwrites data |

State colours come only from these tokens (with an opacity step for areas). Palette classes such as
`emerald-*`, `amber-*`, `green-*` and literal colours MUST NOT appear in the interface. Exceptions:
the 3D scene and video backgrounds (section 8).

## 3. Typography

The font and weights are haex-ui's; MatchSpace adds none.

- Pages set the base size to `text-sm`.
- `text-xs` is for overlays on the scene, hints and secondary values.
- `text-base` and `text-lg` are for headings of document pages.
- `tabular-nums` is for every number that changes while you watch it (time, frame, measurements).

## 4. Components

**Shared components live in**: `@haex-space/ui` (`Shadcn*`, `Ui*`) and `web/app/components/`
(MatchSpace's own, grouped by page: `viewer/`, `review/`, `squad/`, `player/`, `play/`,
`compare/`, `fidelity/`).

| Component | Use it for | Variants | States and behaviour | Path |
| --------- | ---------- | -------- | -------------------- | ---- |
| `UiButton`, `UiButtonIcon` | every action | haex-ui's button variants; `outline` is the usual one over the scene | `loading`, `disabled`, `tooltip`, leading and trailing icon | `@haex-space/ui/components/ui/button` |
| `UiSelect` | choosing one of a few values (speed, quality, scene) | – | as haex-ui | `@haex-space/ui/components/ui/select` |
| `ShadcnSwitch` with `ShadcnLabel` | turning a view option or an effect on and off | – | the label is clickable | `@haex-space/ui` |
| `ShadcnSlider` | continuous values (timeline, strength of an effect) | – | – | `@haex-space/ui` |
| `ShadcnInput`, `ShadcnNumberField` | typed values (shirt number, scene id) | – | Enter submits where a form has one action | `@haex-space/ui` |
| `ShadcnSheet` | a side panel over the scene (squad origins) | – | – | `@haex-space/ui` |
| `ShadcnPopover` | a small panel from a button (camera look) | – | – | `@haex-space/ui` |
| `ShadcnSonnerToaster` | the one toast outlet of the app | – | mounted once in `web/app/app.vue` | `@haex-space/ui` |
| `TransportBar` | play, pause, seek, speed, frame step under a scene | – | keyboard: see section 6; the camera select offers the broadcast camera only where the scene has a camera path (`meta.cameraPath`); `modes` limits it to the cameras a page has | `web/app/components/viewer/TransportBar.vue` |
| `SceneInfo` | title, loading text, source line and `OpenAnyway` over the viewer scene | – | shows the loading state of the stage | `web/app/components/viewer/SceneInfo.vue` |
| `ThemeSwitch` | choosing the light or the dark theme | – | in the bar of every page (Document layout: at the end of the header) | `web/app/components/ThemeSwitch.vue` |
| `QualityHint` | a standing hint when the page draws too slowly for its quality level | – | `role="status"`; not a toast | `web/app/components/QualityHint.vue` |
| `OpenAnyway` | offering to open a scene its quality gate refused (too far away, ball jumps) | `overlay`: centred on an otherwise empty stage; without it a small button in a bar | the reason comes as a toast; renders nothing while the scene is not refused | `web/app/components/viewer/OpenAnyway.vue` |

Raw `<button>`, `<input>`, `<select>` and `<textarea>` MUST NOT appear outside the shared
components, because the components above exist. `ShadcnButton` is used only inside haex-ui:
pages and components use `UiButton`.

**A missing building block is added to the shared components and to this table first, then used.**
It is not built locally in a page.

## 5. Layouts

| Layout | Use it for | Regions | Path |
| ------ | ---------- | ------- | ---- |
| Stage | pages with a 3D scene: viewer (`index`), `compare`, `play`, `player`, `squad`, `photoreal` | full-window scene; translucent bars over it at the top and bottom (`StageBar`, `at="top"` or `"bottom"`); `overlay` slot centred on the stage for hints and empty states | `web/app/components/layout/StageLayout.vue`, `web/app/components/layout/StageBar.vue` |
| Document | pages without a scene: `fidelity`, `review` | `header` slot; then a centred column that scrolls with the page, or with the `sidebar` slot a sidebar and a content area that fill the window and scroll each on their own (review) | `web/app/components/layout/DocumentLayout.vue` |

A page uses one of these layouts and defines no outer structure of its own. A bar over a scene is a
`StageBar`. Exception: the viewer's `TransportBar` keeps its own frame (a more opaque background and
room for the safe area at the bottom of a phone screen).

[OPEN: spacing and radius steps beyond haex-ui's defaults, the maximum content width of the
Document layout (it keeps the width the fidelity page had), breakpoints and what changes at each.
Mobile use and embedding in vereinsfunk (Nuxt 4, mobile) are planned and have no rules yet.]

## 6. Interaction and feedback

- **Success**: the changed state is the confirmation (the next review question appears, a switch
  stays on). No success toast.
- **Error of an action**: a toast with `toast.error`, carrying an `id` so that a repeated error
  replaces the earlier one instead of stacking. The technical detail goes to the console, the toast
  text through i18n.
- **Wrong input**: [OPEN: no form validates input yet; where a field shows an error.]
- **Loading and empty**: a stage shows its loading text in `SceneInfo` until the scene is ready. An
  empty result is muted text centred on the stage or in the document column, saying what is
  missing and, where there is one, the command that creates it.
- **Destructive action**: none exists today. [OPEN: confirmation or undo, once one is added.]
- **Keyboard and focus**: focus rings as haex-ui draws them. Pages with a timeline take space
  (play and pause), arrow keys and frame steps. A page shortcut MUST NOT fire while the focus is in
  a field, select, slider or switch that uses the key itself. [OPEN: the viewer does this through
  `web/app/lib/scene/match-keys.ts`, the review page with its own selector in
  `web/app/lib/review/keys.ts`; whether both use one helper.]
- **Text**: every user-facing text, including `aria-label` and `title`, goes through i18n
  (`web/i18n/locales/`).
- **Effects**: every visual effect of the scene is a separate, switchable option (constitution X).

## 7. Do and don't

- Do: put controls over a scene in a translucent bar, never in an opaque panel that hides it.
- Do: use the state tokens for every colour that means something.
- Don't: show a toast for a state that lasts (slow drawing, a refused scene): use a standing hint.
- Don't: write user-facing text in a template or script; add an i18n key.

## 8. Exceptions

| Place | What it may do differently | Why |
| ----- | -------------------------- | --- |
| 3D scene colours (sky, grass, light) | literal colours instead of tokens | they belong to the scene, not to the interface. They MUST live in `web/app/lib/scene/`, never in a component: the pitch scene's in `web/app/lib/scene/lighting.ts`, the studio's (player, squad, compare) in `web/app/lib/scene/studio.ts` |
| video areas (`viewer/ReferenceVideo.vue`, `review/Stage.vue`, `viewer/SceneInfo.vue`) | black background | letterboxing around a video, in both themes |
| text straight on the scene or on a video, without a bar (`viewer/SceneInfo.vue`, the label of `viewer/ReferenceVideo.vue`) | dark tokens in both themes (class `dark` on its container) | the scene and the video do not change with the theme |

## 9. Checks

`pnpm -C web lint` (ESLint through `@nuxt/eslint`) and `pnpm -C web typecheck` run in CI; neither
checks these rules yet. The rule that most needs a check: no palette classes and no literal colours
in `web/app/components/` and `web/app/pages/` outside the exceptions of section 8.
