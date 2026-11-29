# Feature 016: Nuxt Frontend

**Status**: implemented and verified
**Reference**: owner decision of 2026-11-28 ("for the frontend I want Nuxt, i18n and haex-ui"), [plan.md](plan.md)

## Background

The viewer is plain JavaScript with a vendored three.js and no build step. Each page (match viewer, single player,
play preview, review tool) repeats the renderer setup, builds its controls by hand and has German texts written into
the HTML and the scripts. There is no test for any file under `web/`.

## Goal

The frontend is a Nuxt 4 application with `@nuxtjs/i18n` (German and English) and the UI layer `@haex-space/ui`.
Everything the viewer shows today still works, from the same data folders and with the same Python tools.

## Non-goals

- No change to the data format or to what the viewer renders (three.js scene code moves, it is not rewritten).
- No server-side rendering; the app is a static single-page build.
- No language switcher (the language follows the browser, default German).
- Typing of the nine scene modules that are moved without changes is a follow-up.

## User stories

### US1: The same viewer, built with Nuxt (P1)

The match viewer, the single-player page and the play preview behave as before from the same `web/data` folders.

**Independent test**: screenshots made with `tools/viewer_shot.py` from the built app equal the screenshots of the
previous viewer (same scenes, camera modes, with and without controls).

### US2: English and German (P1)

All texts come from message catalogues; the browser language selects German or English.

**Independent test**: both catalogues have the same keys; a page loaded with the English browser language shows no
German text.

### US3: The review tool as a page of the app (P1)

The review tool is served by the existing Python server and works as before (spots, answers, video).

**Independent test**: the review server tests pass with the built page; a spot can be answered end to end.

### US4: Tested logic (P2)

Query parsing, track sampling, play movement and review geometry are unit tested.

## Requirements

- **FR-001**: `web/` is a Nuxt project (`ssr: false`, static generate); `web/data` and `web/models` stay where they are,
  git-ignored and never copied into the build.
- **FR-002**: Routes `/`, `/player`, `/play`, `/review` with the query parameters of the previous pages (English names).
- **FR-003**: three.js comes from the `three` package pinned to the vendored release (0.170.0); `web/vendor` is removed
  after the vendored files are verified unmodified.
- **FR-004**: Controls are `@haex-space/ui` components; feedback follows the UI feedback rule (toasts for errors,
  no inline status lines for the outcome of an action).
- **FR-005**: No text is written into components or scripts: all texts are catalogue keys; German and English
  catalogues have identical key sets.
- **FR-006**: Renderers are created and disposed with the page lifecycle (no leaked WebGL contexts on navigation).
- **FR-007**: `tools/viewer_shot.py`, `tools/avatar_bake.py` and `tools/review_server.py` work with the built app and no
  longer depend on German page text; a language-independent ready signal exists.
- **FR-008**: New framework code is strict TypeScript without `any`. Time-limited exception: the nine moved scene
  modules (`stadium`, `props`, `ball-trail`, `contact-shadows`, `looks`, `avatar`, `avatar-body`, `avatar-look`,
  `garments` in `web/app/lib/scene/`) stay JavaScript, with only import specifiers changed (plus `loadAvatars` options,
  `avatarFor` and `onWarning`), so that open branches rebase through rename detection. Their typing is the follow-up
  (plan steps T1 to T6); until then ESLint turns `no-unused-vars` off for `app/lib/scene/*.js`.
- **FR-009**: Pure logic has Vitest tests; the build, lint, typecheck and tests run through the Nix dev shell.
- **FR-010**: README and docs describe the new start commands.

## Success criteria

- **SC-001**: `nuxt generate`, lint, typecheck and the unit tests pass.
- **SC-002**: Screenshots of three scenes (free, follow, first person; with and without controls) from the built app
  equal those of the previous viewer within a documented tolerance.
- **SC-003**: The Python suite passes, including the adapted viewer and review server tests.
- **SC-004**: No German string remains in `web/app` outside the German catalogue.
