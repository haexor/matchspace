# Quickstart: Natural body

Python tools in the devShell: `nix develop` and `.venv/bin/python`. The viewer's frame-time runs go outside the devShell (`--prime
--headed` for NVIDIA). Scenes, clips and renders stay local (`web/data/`, `data/work/`); only numbers go into `checks.md` and PRs.

## 1. Tests

```bash
nix develop --command bash -c '.venv/bin/python -m unittest discover -s tests -p "test_joint_*.py" && \
  .venv/bin/python -m unittest tests.test_gait_nature tests.test_check_motion_nature tests.test_foot_pose tests.test_entity_align'
nix develop --command bash -c 'cd web && npx vitest run app/lib/scene/joint-angles.test.ts app/lib/scene/joint-range-check.test.ts'
```

Expected:
- Python and TypeScript read the fixture's angles within 0.1°;
- a synthetic crouched walk fails `crouch`.


## 2. Baseline (US1)

```bash
for s in veo-szene-nah-ki veo-szene-nah-foto veo-szene-722 veo-szene-705 veo-szene-nah2-ki \
         veo-szene-4928-luft veo-szene-wurf-ki; do
  scene=web/data/$s
  motion=$scene
  if [ -d "$scene/motion.previous" ]; then motion=$scene/motion.previous; fi
  .venv/bin/python tools/check_motion.py "$motion" --listing 3 | sed -n '/Joint range/,$p'
done
.venv/bin/python tools/check_motion.py web/data/veo-szene-nah-ki/motion.023-steps --listing 3 | sed -n '/Joint range/,$p'
.venv/bin/python tools/motion_report.py web/data/veo-szene-nah-ki --previous | sed -n '/^joint range/,$p'
```

The 023 US2 motion set aside (`web/data/veo-szene-nah-ki/motion.023-steps/`) is a separate baseline. For rebuilt scenes, the loop
checks `motion.previous/` when it exists; otherwise it checks the current motion. The motion report needs the scene's body-model
readings (`motion/raw.npz`), and `--previous` compares those readings with the scene's previous and current motions.

Expected (SC-002):
- the 023 US2 motion shows the folded feet (about 20 % of feet) and more crouching than the current motion;
- the 018 motion has no violations from the 14 older rules; the 023 US2 motion has three (bone spin, balance, and body part in body part).

Record per scene in `checks.md`: violations per joint and direction, and the gait measures per band.

## 3. Rebuild and compare (US2, US3)

```bash
SCENE_NAME=veo-szene-name
SCENE_PATH=web/data/$SCENE_NAME
.venv/bin/python tools/motion_update.py "$SCENE_PATH" -- <arguments of tools/veo_scene.py for the run the scene came from>
.venv/bin/python tools/motion_report.py "$SCENE_PATH" --previous
.venv/bin/python tools/check_motion.py "$SCENE_PATH"
.venv/bin/python tools/fidelity_report.py "$SCENE_NAME" --against baseline
```

- **Arguments**: the run arguments of every rebuilt real scene are in `checks.md` ("Run arguments of the real scenes"). `wurf-eigen`
  remains unresolved: its source is at second 942, but the original run arguments have not been established. A scene built with
  other entity ids than the pipeline gives today (4928-eigen, -koerper, -luft: built before the shirt numbers were read) needs
  `motion_update.py "$SCENE_PATH" --match-tracks -- …`: the rebuilt tracks are paired with the scene's by position and keep its ids.
- **Before rebuilding**: confirm `fidelity/baseline.json` represents the current SC-006 motion. If it is missing or stale, create it with `.venv/bin/python tools/fidelity_report.py "$SCENE_NAME" --camera CAMERA.json --video CLIP.mp4 --detections DETECTIONS --set-baseline`; these inputs are needed on the first run and then saved in `fidelity/inputs.json`. Use `--force` only to replace an existing baseline.
- **Previous motion**: inspect `motion.previous/` before the first rebuild. Keep it if it is the intended comparison baseline; otherwise archive or remove it after owner acceptance. `motion_update.py` preserves an existing snapshot instead of replacing it.
- **Overlap correction**: the 026 correction runs at the end of the build.

Expected:
- US2: SC-001 (at most 0.5 % of player-frames beyond a range, none more than 5°);
- SC-006: fidelity at most 2 % worse, no extra slip;
- SC-007: the overlap measure no worse;
- SC-010: at most 1 minute longer to build;
- US3: SC-003–SC-005.

## 4. Clips for the owner

```bash
.venv/bin/python tools/viewer_shot.py veo-szene-nah-ki data/work/natural-body/PLAYER.mp4 --page compare --clip \
  --query "player=PLAYER&from=S&to=S&speed=0.25"
```

The compare page currently exports one camera angle per clip, with slow motion and the previous motion as a ghost. T024a remains open
until the page can choose camera angles; add that parameter before recording four angles for the owner. The tasks pick the worst and the
most typical cases from the report:
- folded feet;
- crouched walking;
- arms in step with the legs;
- running, turning and kicking players.

## 5. Viewer (US4)

```bash
.venv/bin/python tools/viewer_shot.py veo-szene-nah-ki data/work/natural-body/check.png --penetration data/work/natural-body/check.json
```

Expected:
- `armInTrunk`: forearms and hands outside the drawn trunk except where a hand rests on the hip or belly;
- `jointRange.share` has a 0% target (SC-008); the current check reports 0.7% and does not meet it. The measured share includes
  contributions from scene joints in the scene data;
- the frame time is unchanged within the measuring noise (`--frame-time --headed --prime`).
