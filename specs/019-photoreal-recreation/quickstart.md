# Quickstart: validating feature 019

Prerequisites: a checkout with the local data of the demo scene (`web/data/veo-szene-nah-ki`, `data/work/veo-2026-11-01/`,
`data/raw/veo/2026-11-01/scenes/nah_1466.mp4`), `models/yolo11x-seg.pt`, the built template figures in `web/models/player/`, `.venv`,
Nix. In a worktree, link or pass the main checkout's `web/` with `--web` (as for `tools/viewer_shot.py`). Build the viewer first:
`nix develop --command pnpm -C web generate`. Abbreviation: `W=data/work/veo-2026-11-01`.

Reports, crops and debug images show minors: they stay under `web/data/<scene>/fidelity/` or `data/work/`; only numbers go into
`checks.md`.

## 0. Unit tests

```sh
.venv/bin/python -m unittest tests.test_fidelity_camera tests.test_fidelity_measure tests.test_fidelity_report tests.test_provenance
nix develop --command pnpm -C web test        # fidelity report parsing, provenance summary, quality levels, ids legend, query
```

## 1. Baseline report (US1, SC-001)

```sh
nix develop --command .venv/bin/python tools/fidelity_report.py veo-szene-nah-ki \
  --camera $W/camera.json --video data/raw/veo/2026-11-01/scenes/nah_1466.mp4 --detections $W/nah/nah.det.json --set-baseline
```

Expected: finishes in under 10 minutes; prints the camera self-check (line median ≤ 1.5 px), per measure mean / n / noise floor /
tolerance, the not-measurable count by reason; writes `fidelity/report.json`, `baseline.json`, `inputs.json`, `moments.json`, `crops/`.
Every visible player of every moment has either all measures or a reason.

## 2. Repeatability (FR-004)

```sh
nix develop --command .venv/bin/python tools/fidelity_report.py veo-szene-nah-ki
```

Expected: the comparison against the previous run shows every change 0.0, `worse` empty, `largestDrop` null. The two reports differ only
in `run` (check: load both JSON files in Python, drop `run` and `comparison`, compare for equality).

## 3. Deliberate shift (SC-002)

```sh
nix develop --command .venv/bin/python tools/fidelity_report.py veo-szene-nah-ki --shift 1,0
```

Expected: `fidelity/trial/report.json`; the position mean rises by roughly 1 m (split into across/along according to the viewing
direction), the overlap mean drops, `worse` lists `positionM` and `iou`, `largestDrop` names a moment; report, history and baseline are
untouched.

## 4. Owner view (FR-006)

Open `/fidelity?match=veo-szene-nah-ki` (dev server or built viewer). Expected: summary with tolerances, moments strip, per moment the
players worst first with video crop | render | difference; not-measurable players with their reason; the circularity note.

## 5. Owner confirms targets (SC-003 gate)

The owner reads the baseline summary and confirms or corrects the SC-003 targets (planned −30 % colour difference, +15 points overlap; confirmed 2026-12-01: −30 % colour, +5 points overlap) before
work on US2-US4 starts; the decision goes into `checks.md`.

## 6. Provenance (US5)

```sh
.venv/bin/python tools/provenance.py web/data/veo-szene-nah-ki --derive
.venv/bin/python tools/provenance.py web/data/veo-szene-nah-ki --summary
```

Expected: every player has an origin for every attribute; the summary shares add up to 100 %. `/squad?match=veo-szene-nah-ki&origins=1`
shows the same shares and, per figure, each attribute with its origin.

## 7. Appearance (US2)

```sh
.venv/bin/python tools/body_girth.py web/data/veo-szene-nah-ki $W/camera.json data/raw/veo/2026-11-01/scenes/nah_1466.mp4 $W/nah/nah.det.json
python tools/template_build.py youth-14-male-slim && python tools/template_build.py youth-14-male-broad    # only the classes in use
.venv/bin/python tools/team_text.py data/work/team-text --number --scene <video> <det> <camera> <background> web/data/veo-szene-nah-ki
nix develop --command .venv/bin/python tools/looks_calibrate.py veo-szene-nah-ki
.venv/bin/python tools/kit_sheet.py --check web/data/veo-szene-nah-ki/kit/own.png
nix develop --command .venv/bin/python tools/fidelity_report.py veo-szene-nah-ki --against baseline
```

Expected: girth classes with split-half agreement or `default`; the squad page shows different builds where the video shows them; the
number print in the measured colour and place; the colour difference per player drops against the baseline, no measure worse beyond its
tolerance. After `kit-collar-and-patches` is merged: close-ups at device scale 3 of all 20 figures, front and back (SC-004):

```sh
nix develop --command .venv/bin/python tools/viewer_shot.py veo-szene-nah-ki data/work/closeups/own-6-back.png --page player \
  --player own-6 --query "tpose=1&turn=0&cam=1.33,0.6,180" --scale 3
```

## 8. Light and material (US3)

```sh
.venv/bin/python tools/light_estimate.py web/data/veo-szene-nah-ki $W/camera.json data/raw/veo/2026-11-01/scenes/nah_1466.mp4 \
  $W/nah/nah.det.json $W/background.png --debug data/work/light
nix develop --command .venv/bin/python tools/light_estimate.py ... --fit-grade
nix develop --command .venv/bin/python tools/fidelity_report.py veo-szene-nah-ki --against baseline
```

Expected: `meta.light` with `source: measured` (or `default` with the reason "no shadows found"); in the report the shadow azimuth and
length differences and the pitch ΔE / contrast fall within their tolerances; the owner compares `crops/<frame>/region.jpg` for light
direction, shadow length and overall tone.

## 9. Frame rate (FR-014, SC-008, owner's laptop)

Open `/?match=veo-szene-nah-ki` on the laptop's GPU browser with `quality=standard`, play 10 s, read the frame time in the scene info
line (≤ 33 ms); repeat with `quality=low`. Headless llvmpipe numbers (`viewer_shot.py --frame-time`) only show relative cost.

## 10. Faces (US4)

```sh
.venv/bin/python tools/face_video.py web/data/veo-szene-nah-ki $W/camera.json data/raw/veo/2026-11-01/scenes/nah_1466.mp4 $W/nah/nah.det.json
```

Open `/squad?match=veo-szene-nah-ki&face=video` and `&face=ai`. Expected: with `video` no image-AI face texture is requested (network
panel) and the origins sheet lists face detail as hidden; unreadable faces show the neutral face in the measured tone, marked default.

## 11. Other scenes, untuned (FR-019)

```sh
nix develop --command .venv/bin/python tools/fidelity_report.py veo-szene-wurf-foto --camera $W/camera.json \
  --video data/raw/veo/2026-11-01/scenes/wurf_906.mp4 --detections <the scene's det.json>
```

Expected: the pipeline runs; numbers are recorded, nothing is tuned for this scene.
