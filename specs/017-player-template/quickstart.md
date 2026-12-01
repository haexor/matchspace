# Quickstart: validating feature 017

Prerequisites: main checkout with `web/data/veo-szene-nah-ki` (kit sheets, image-AI views under the scene's AI folder),
`.venv`, Nix. Build the viewer: `nix develop --command pnpm -C web generate`.

## 1. Squad page (US1)

```sh
nix develop --command .venv/bin/python tools/viewer_shot.py veo-szene-nah-ki /tmp/squad.png --page squad
```

Expected: every figure of the scene in the T-pose, two team rows plus referee; `figure=legacy` shows the old figure.
Unit tests: `nix develop --command pnpm -C web test` (squad layout, query parsing).

## 2. Build the template (US2, US3)

```sh
python tools/template_build.py youth-14-male
python tools/template_build.py youth-14-male --check     # size budget, meshes, bones
python tools/template_build.py adult-male               # the referee of the demo scene
python tools/template_build.py adult-female             # configurability proof (FR-006a)
.venv/bin/python -m unittest tests.test_template_preset tests.test_kit_sheet
```

Expected: `web/models/player/template-*.glb` exist; `--check` lists `Head`, `pelvis`, … and the garments; total size
of the default preset below 15 MB.

## 3. Kit and per-player data (US3, US4)

```sh
.venv/bin/python tools/kit_sheet.py ... --scene web/data/veo-szene-nah-ki --figure youth-14-male    # kit sheet and body preset of a team
.venv/bin/python tools/hair_style.py web/data/veo-szene-nah-ki --ai-dir <AI folder of the scene>
```

Expected: `kit/<team>.png` per team; `looks.hair` for every player with views.

## 4. Visual checks (owner)

- `/squad?match=veo-szene-nah-ki`: compare template vs legacy, front and back.
- `/player?match=veo-szene-nah-ki&player=own-6&tpose=1&cam=1.33,0.6,0`: face close-up (SC-002).
- Sleeve end, cuff, hem, sock top close-ups at `device_scale_factor` 3 (SC-003).
- `/?match=veo-szene-nah-ki`: playback with `fx=1` and `fx=0`, frame time shown by the viewer (SC-006).

## 5. Garment penetration (SC-004)

```sh
nix develop --command .venv/bin/python tools/viewer_shot.py veo-szene-nah-ki /tmp/match.png --no-ui --penetration /tmp/penetration.json --step 5
```

Opens the match viewer with `check=1` and runs `window.__figureCheck(step)`: every figure, built as the viewer builds it, is fitted on
the player's first posed frame of the scene (as the viewer played from the start, whatever the step), then posed on every `step`-th frame
and skinned like the renderer; a frame fails for a figure when a body vertex that one of its garments covers at rest lies more than 2 mm
outside every garment covering it, along the body normal. Writes the result (per figure: fit frame, checked frames, failing frames,
share, deepest point with frame, garment, vertex and bone, frames without a pose, frames not loaded) to the JSON file and prints one line
per figure and the verdict. Acceptance target: every figure below 1 % of its frames. The demo scene meets it (0 of 20 figures at or
above 1 % at steps 5 and 1, see checks.md T057); the command exits with status 1 when a figure misses the target and with status 3 when the
check is incomplete (a pose chunk could not be loaded, or a figure has no checked frame). Look at the
deepest frame of a figure with `--page player --query "player=ID&frame=F&turn=0&cam=…"`, where `ID` is the figure's `id` in the JSON,
before tuning anything: hands and forearms entering the shirt and garments through garments (sock through boot) are not measured.

## 6. Face stage 2 (US5)

```sh
.venv/bin/python tools/face_atlas.py web/data/veo-szene-nah-ki --ai-dir <AI folder> --player own-6
```

Expected: face texture for own-6, opponent-15; on the squad page eyes, nose and mouth sit in place, no seam.
