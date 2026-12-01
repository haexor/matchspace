# Contract: command-line tools

All tools run from the repository root with `.venv/bin/python`; paths are repository-relative. Tools that render run inside the devShell
(`nix develop --command …`) so the browser gets Mesa llvmpipe (research R7). Nothing here sends footage anywhere; paid image-AI calls
exist only in `tools/kit_sheet.py` (as today, with `--dry-run` and `--max-cost`).

## `tools/fidelity_report.py` (new, US1)

```
python tools/fidelity_report.py SCENE [--camera CAMERA.json --video CLIP.mp4 --detections DET.json]
        [--moments F,F,…] [--every N] [--quality high|standard|low]
        [--against previous|baseline] [--set-baseline [--force]] [--shift DX,DY] [--web WEB_DIR] [--workers 1]
```

- `SCENE`: folder name under `web/data/`. Camera, clip and detections are needed on the first run and stored in
  `web/data/SCENE/fidelity/inputs.json`; later runs read them from there (an argument overrides and updates the file).
- Steps: load scene and calibration → moments (`--moments`, else `fidelity/moments.json`, else 10 evenly spread; `--every` adds) →
  video side (frames, twins, YOLO masks, assignment; cached in `fidelity/video.npz`) → render side (viewer page `/?fidelity=1` through
  `viewer_shot`'s server and browser helpers: per moment `beauty`, `ids`, `background`, `solo` passes) → camera self-check → measures →
  noise floor and tolerances → comparison → write `fidelity/report.json` (previous to `history/`), `crops/`.
- `--set-baseline`: also copies the report to `fidelity/baseline.json`; refuses when one exists unless `--force`.
- `--against`: what the comparison block uses (default `previous`).
- `--shift DX,DY`: trial: every player (not the ball) is moved by DX, DY metres in pitch coordinates before rendering; writes to
  `fidelity/trial/report.json` only, comparing against the latest real report (SC-002).
- Prints: the summary per measure with change and tolerance, the worse list, the largest drop, run time.
- Exit 0 also when measures got worse (the report never blocks a change; spec edge case). Exit 1: inputs missing or unreadable, viewer
  not built (`require_build`), page not ready within 120 s, camera self-check above 1.5 px, a moment outside the scene.
- Repeatability (FR-004): two runs with unchanged inputs produce reports that are equal except for the `run` block.

## `tools/fidelity_camera.py`, `tools/fidelity_measure.py` (new helper modules, no CLI)

- `fidelity_camera`: `region_view(cam, lens, box, scale) -> RenderView` (pinhole camera in Three coordinates fitted to the rays of the
  region, render size), `remap_tables(cam, lens, box, view)` (for `cv2.remap`), `to_three(points)`; pure, tested with a synthetic camera
  (a ray through a region pixel lands on the same render pixel as its projected world point).
- `fidelity_measure`: `decode_ids`, `silhouettes`, `assign_masks`, `base_point`, `position_error`, `iou`, `region_colours`,
  `ciede2000`, `pitch_stats`, `shadow_of`, `ball_error`, `measurable`, `noise_floor`, `tolerances`, `scores`, `compare_reports`; pure,
  tested.

## `tools/provenance.py` (new, US5, also a helper module)

```
python tools/provenance.py web/data/SCENE --derive [--dry-run]
python tools/provenance.py web/data/SCENE --summary
```

- Helper API for the other tools: `ATTRIBUTES`, `SCENE_ATTRIBUTES`, `ORIGINS = ("measured", "image-ai", "default")`,
  `record(meta, player, attribute, origin, source)` (validates the three values; unknown attribute → `ValueError`).
- `--derive`: fills `looks.origin` from the existing fields of a scene built before (rules in research R15); never overwrites an entry a
  tool recorded; `--dry-run` prints what it would write.
- `--summary`: prints the shares per origin and the attributes that are `default` with source `unrecorded`.

## `tools/body_girth.py` (new, US2)

```
python tools/body_girth.py web/data/SCENE CAMERA.json CLIP.mp4 DET.json [--ai-dir AI_DIR] [--every 2] [--dry-run]
```

- Writes `entities[].build.girth`, `build.girthClass`, `build.girthFrames`, `entities[].figure` (when the class preset is built; otherwise
  a warning naming `python tools/template_build.py <preset>`), and `looks.origin.<p>.girth`.
- Players with fewer than 15 usable frames use the image-AI views when `--ai-dir` is given (origin image-ai), otherwise stay `average`
  (origin default, reason).

## `tools/light_estimate.py` (new, US3)

```
python tools/light_estimate.py web/data/SCENE CAMERA.json CLIP.mp4 DET.json BACKGROUND.png [--every 5] [--debug DIR] [--fit-grade [--apply-grade]] [--dry-run]
```

- Writes `meta.light` and `looks.origin.scene.light`. `--fit-grade` runs the grade fit (needs the viewer build: renders calibration frames
  through the same page hook as the report) and stores `light.gradeCandidate` only when the pitch ΔE after normalisation is above its
  tolerance; `--apply-grade` also sets `light.grade`, which the viewer applies to the whole picture (image-AI pictures included: owner
  decision).
- `--debug`: the per-shadow estimates (`shadows.json`) under `DIR` (must be inside `data/work/`). `--dry-run` prints the block without
  writing. The grade fit lives in `tools/light_grade.py`.

## `tools/looks_calibrate.py` (new, US2)

```
python tools/looks_calibrate.py SCENE [--rounds 2] [--attributes skin,hair,boots] [--frames 10] [--quality high] [--dry-run]
```

- Uses the report's inputs and page hook on `--frames` frames outside the report moments (±2 frames left out), one region per lens;
  per frame the render side is the median of the player's region (skin without the face), the video side the median of the part
  found by the person's keypoints (forearms, top of the head, below the ankles), not the render's pixels: they land on shirt or grass
  for thin parts. Skin pixels must have skin colour and differ from the shirt (sleeves); green pixels are not hair. Multiplies the
  tint of each attribute by the median video/render ratio (at most ×1.6 per round, at least 8 frames, else unchanged); writes `looks.skin`, `looks.hair.<p>.colour`,
  `looks.kit.players.<p>.boots`, their origins and `looks.calibration = { frames, rounds }` (listed by the report). Keeps
  `meta.json.pre-calibration`; `--dry-run` restores it. Never touches kit sheets, AI views or AI faces (owner rule).

## `tools/face_video.py` (new, US4)

```
python tools/face_video.py web/data/SCENE CAMERA.json CLIP.mp4 DET.json [--every 2] [--dry-run]
```

- Writes `looks.faceVideo.<player>` and the origins `faceSkin`, `faceShape`, `hairline`; players without a usable face get `source:
  default` with the reason.

## Changed tools

- `tools/team_text.py … --number`: also measures the number print per team (`tools/number_print.py`: per back the pixels far from its
  own fabric colour, averaged over the team's aligned backs; the band of rows standing out is the print) and writes
  `looks.kit.teams.<team>.number` and the origin `numberPrint` (measured, team-stack; not for goalkeepers or kits of their own) into
  each scene folder given with `--scene`. A team without a print that stands out writes nothing (viewer defaults, origin default).
- `tools/kit_sheet.py --check SHEET.png` (`tools/kit_sheet_check.py`): flatness and speck report per garment area of the original sheet
  (`FOLDER/TEAM_kit.png`; the scene's copy has its background filled); exit 1 when a garment fails (the sheet then needs a new
  generation). The prompt gains the line asking for a flat, evenly lit garment without folds, shading or labels (changes the cache
  checksum: existing sheets stay valid until `--redo`). Importing a sheet (`--scene`) keeps the team's measured `number` and records
  `shirt`, `shorts`, `socks`, `sleeves` as image-ai (`kit-sheet`) for the team's outfield players. Collar and shoulder work: see the `kit-collar-and-patches` branch.
- `tools/template_presets.json` / `tools/template_build.py`: girth class presets; skin normal and roughness maps (017 T020) in
  `tools/template_blender.py`.
- `tools/viewer_shot.py`: no new option; its `serve`, `browser_options`, `viewer_url`, `state_problem`, `require_build` are reused by the
  report.
