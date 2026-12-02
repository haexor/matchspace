# Quickstart: validating photorealistic rendering

Scene: `veo-szene-nah-ki`. All commands run from the repository root. Pictures go to the git-ignored `data/work/look/` and are never
committed; only numbers go into `checks.md`.

## Prerequisites

- The worktree has `web/data`, `web/models`, `models`, `data/raw`, `data/work`, `.venv` linked from the main checkout.
- The viewer is built: `nix develop --command pnpm -C web generate`.
- The fidelity baseline of 019 exists (`web/data/veo-szene-nah-ki/fidelity/baseline.json`).

## Step 0: baseline (before any change)

1. Once: `.venv/bin/python -m playwright install chromium` (browser for the GPU run). Then frame time, outside the devShell, with
   `--headed`, at the display's native size, for `quality` in `low`, `standard`, `high`, three runs each:
   `.venv/bin/python tools/viewer_shot.py veo-szene-nah-ki frame.png --frame-time --headed --prime --width W --height H --query "quality=standard&meter=1"`
   - Expected: a frame time and a GPU string.
   - Record the median per level in `checks.md`.
   - Then the owner opens `/?match=veo-szene-nah-ki&meter=1` in full screen and reads the readout.
2. The owner picks 10 moments and the four close-up players (default own-15, own-5, own-1003, own-6) and writes them to
   `data/work/look/veo-szene-nah-ki/moments.json`.
3. `python tools/look_compare.py veo-szene-nah-ki --label before --build data/work/look/build-before` (in the devShell)
   - Expected: sheets under `data/work/look/veo-szene-nah-ki/before/`.

## After each story

1. `nix develop --command bash -c ".venv/bin/python tools/fidelity_report.py veo-szene-nah-ki --against baseline"`
   - Expected: `worse: none` (SC-002).
2. Frame time as in step 0.
   - Expected: standard < 33 ms, high < 50 ms, low not slower than the baseline (SC-006).
3. `python tools/look_compare.py veo-szene-nah-ki --label after-<story>`. The owner compares the sheets with `before` and judges.

### Story-specific checks

- **US1 sky light**: in close-ups, figures are lighter on top than beneath. `sky=0` against `sky=1` shows the difference. Fidelity
  pitch ΔE unchanged within tolerance.
- **US2 skin**: `numbers-after-skin.json` shows the skin colour difference ≤ 3 per close-up player, and the order dark to light kept
  (SC-003). A back-lit shot shows red ears and fingers.
- **US3 hair, eyes**: a 3 s clip in the match view (`viewer_shot.py --clip`) plays without hair flicker. Close-ups show a moving eye
  highlight.
- **US4 camera look**: first `nix develop --command bash -c ".venv/bin/python tools/camera_look.py veo-szene-nah-ki"`. Expected: every
  measure within 25 % of the video (SC-004): sharpness and noise at standard, motion blur at high. Then `film=0` against `film=1`,
  and each `film.*` part off and on. The fidelity report is unaffected.
- **US5 shadows**: in a scene with measured sun, the shadow edge width is within 25 % of `meta.light.softness.penumbraM` (SC-005). In
  the demo scene (overcast), no sharp cast shadows and a contact shadow under every foot.
- **Old scenes** (SC-007): open a scene without `meta.light` and without `cameraLook`. Expected: it renders with the defaults, with no
  black, white or noisy figures and no console errors.
