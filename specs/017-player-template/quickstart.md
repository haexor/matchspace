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
python tools/template_build.py youth-14-male --check     # sources, sizes, bones, cover mask
python tools/template_build.py youth-14-male
python tools/template_build.py adult-female             # configurability proof (FR-006a)
.venv/bin/python -m pytest tests/test_template_build.py tests/test_kit_atlas.py
```

Expected: `web/models/player/template-*.glb` exist; `--check` lists `Head`, `pelvis`, … and the garments; total size
of the default preset below 15 MB.

## 3. Kit and per-player data (US3, US4)

```sh
.venv/bin/python tools/kit_atlas.py web/data/veo-szene-nah-ki
.venv/bin/python tools/hair_style.py web/data/veo-szene-nah-ki <AI folder of the scene>
```

Expected: `kit/<team>-atlas.png` per team; `looks.hair` for every player with views.

## 4. Visual checks (owner)

- `/squad?match=veo-szene-nah-ki`: compare template vs legacy, front and back.
- `/player?match=veo-szene-nah-ki&player=own-6&tpose=1&cam=1.33,0.6,0`: face close-up (SC-002).
- Sleeve end, cuff, hem, sock top close-ups at `device_scale_factor` 3 (SC-003).
- `/?match=veo-szene-nah-ki`: playback with `fx=1` and `fx=0`, frame time shown by the viewer (SC-006).

## 5. Garment penetration (SC-004)

```sh
nix develop --command .venv/bin/python tools/viewer_shot.py veo-szene-nah-ki /tmp/pen.json --penetration
```

Expected: share of frames with body vertices outside the covering garment below 1 % per figure.

## 6. Face stage 2 (US5)

```sh
.venv/bin/python tools/face_atlas.py web/data/veo-szene-nah-ki <AI folder> --player own-6
```

Expected: face texture for own-6, opponent-15; on the squad page eyes, nose and mouth sit in place, no seam.
