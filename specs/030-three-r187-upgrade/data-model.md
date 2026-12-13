# Data Model: Three r187 Upgrade

All files live under `data/work/blind-030/` (git-ignored). Names in the blind folder are neutral on purpose.

## Manifest (`manifest.json`, input of `build`)

| field | meaning |
|---|---|
| `pairs[]` | list of pairs |
| `pairs[].id` | `p01` … (neutral, assigned in random order by `build`; the manifest's own order is not shown) |
| `pairs[].change` | one of `full`, `lighting`, `shadow`, `edges`, `occlusion`, `other` (only in the key) |
| `pairs[].kind` | `image` or `clip` |
| `pairs[].old`, `pairs[].new` | paths to the two renderings of the same scene, time, camera and zoom |
| `pairs[].control` | true when both files are renders of the old build (identical content, separate renders) |

## Blind set (`blind/`)

| file | content |
|---|---|
| `index.html` | the judging page; contains no side or build information |
| `pNN-a.png` or `.mp4`, `pNN-b.png` or `.mp4` | the two sides, neutral names, no metadata (re-encoded); same size per pair |

## Key (`key.json`, stored outside `blind/`)

| field | meaning |
|---|---|
| `seed` | the random seed |
| `pairs[].id` | neutral id |
| `pairs[].a`, `pairs[].b` | `old` or `new` for each side |
| `pairs[].change`, `pairs[].control` | as in the manifest |

## Verdicts (`verdicts.json`, exported by the page)

| field | meaning |
|---|---|
| `verdicts[].id` | neutral id |
| `verdicts[].answer` | `a`, `b` or `none` |
| `verdicts[].note` | optional text |

## Reveal report (`reveal.md`, written by `reveal`)

Per change: the owner's verdicts translated through the key (`new better`, `old better`, `no difference`), then the measured numbers (fidelity colour difference, changed pixels, console
warnings, frame time) read from `numbers.json`, then the control answers (how often the owner saw a difference between identical renders). Not committed (shows minors); a text summary without images goes into
the feature folder as `look-decision.md`.
