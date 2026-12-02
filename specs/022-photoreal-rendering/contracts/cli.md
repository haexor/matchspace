# Contract: command-line tools

All tools run from the repository root. Measuring tools that render run in the devShell (`nix develop`), after
`pnpm -C web generate` when the viewer changed. The frame-time run is the exception: it runs outside the devShell, so the browser uses
the machine's GPU (research R1).

## tools/camera_look.py (new, R6)

```text
python tools/camera_look.py SCENE [--frames 10] [--dry-run]
```

- Inputs: the scene's fidelity inputs (`web/data/SCENE/fidelity/inputs.json`: camera, clip, detections) and the report moments.
- Measures at frames away from the report moments, in the video and in the render with the look off:
  - sharpness (gradient energy across pitch lines and turf edges);
  - noise (standard deviation of flat turf after removing its texture);
  - blur length along fast limbs and the ball;
  - corner falloff.
- Then renders with candidate values and keeps the ones within 25 % of the video (SC-004), at most 3 rounds.
- Writes `meta.cameraLook` (data-model.md). `--dry-run` prints and writes nothing.
- Exit: 0 written; 2 too few usable spots (writes `source: default` unless `--dry-run`).
- Output: one line per measure with video, render and chosen value.

## tools/look_compare.py (new, R9)

```text
python tools/look_compare.py SCENE --label before|after-<story>|final [--moments FILE] [--build DIR] [--quality standard]
```

- Renders the owner's moments from the video lens through the fidelity hook (the same framing as the video; camera look off) and puts
  each next to the video frame of the same moment and region. Close-ups are the four players' silhouette boxes, cut from video and
  render and enlarged. Writes PNG sheets to `data/work/look/SCENE/<label>/`.
- Also writes `numbers-<label>.json`:
  - skin colour difference of the close-up players against `before` (SC-003);
  - shadow edge width (SC-005);
  - the frame times of the last frame-time run when present.
- `--build` renders with another viewer build: for `before`, a copy of main's `web/.output/public`. The camera look (US4) is judged
  in the match view itself, not on these sheets.
- Pictures never leave `data/work/`.

## tools/viewer_shot.py --frame-time (existing, R1)

```text
.venv/bin/python tools/viewer_shot.py SCENE OUT.png --frame-time --headed [--prime] --width W --height H [--query "quality=standard&meter=1"]
```

- Run outside the devShell, with the browser installed for the `.venv` Playwright client (`.venv/bin/python -m playwright install
  chromium`) and the new `--headed` option, so the page runs on the GPU. W×H is the laptop display's native size.
- For SC-006, the run is valid only when the printed GPU string names the NVIDIA target GPU. On hybrid-graphics laptops, use `--prime`
  to request NVIDIA render offload.
- Prints the mean frame time and, new, the GPU string (`data-gpu`).
- Three runs per level; the median goes into `checks.md`.

## tools/fidelity_report.py (existing)

`python tools/fidelity_report.py SCENE --against baseline`, after each story (R10). Unchanged. The page it opens has `fidelity=1`, so no
camera look.
