# Quickstart: Body collision

Validation steps per story, from the worktree root. Python tools run in the devShell (`nix develop`, `.venv/bin/python`); the template
build runs outside it. Clips and renders stay under `data/work/`.

## 0. Templates with the body model (US1)

```bash
for p in youth-14-male youth-14-male-slim youth-14-male-broad adult-male adult-female; do
  python3 tools/template_build.py $p --out "$PWD/data/work/player-body" --work "$PWD/data/work/template-body"   # outside nix develop
done
```

Expected:
- `presets.json` lists `bodyModel` for every built figure ([contract](contracts/body-model.md));
- the build log prints each part's fit. The checked-in measurements meet SC-007 only for the forearm, so this validation is blocked until
  the model fit improves or SC-007 is revised; the current build does not pass that target.

## 1. Unit tests

```bash
.venv/bin/python -m unittest tests.test_template_body tests.test_body_model tests.test_self_collision
pnpm -C web vitest run app/lib/scene/body-model app/lib/scene/self-collision
```

Expected: all pass. Both suites check the shared fixture `tests/fixtures/body-model.json`.

## 2. Baseline measure (US1)

```bash
.venv/bin/python tools/body_collision.py web/data/veo-szene-nah-ki --measure --json data/work/body-collision/baseline.json --presets "$PWD/data/work/player-body/presets.json"
.venv/bin/python tools/check_motion.py web/data/veo-szene-nah-ki --presets "$PWD/data/work/player-body/presets.json"
```

Expected:
- every player measured;
- thigh against thigh, shin against shin and foot against foot among the pairs found;
- `check_motion` lists "Body part in body part" with the same count as the tool.

## 3. Correction (US2)

On a copy of the scene, or through `tools/motion_update.py` so the previous motion stays for the ghost:

```bash
.venv/bin/python tools/body_collision.py data/work/body-collision/veo-szene-nah-ki --json data/work/body-collision/after.json
```

Expected (`meta.bodyCollision`, [data model](data-model.md)):

| Measure | Target |
|---|---|
| player-frames with any pair over 1 cm | 0 (SC-001) |
| frame change | 99th percentile ≤ 1 cm, largest ≤ 3 cm (SC-002) |
| foot slip | not higher than before (SC-003) |
| bone length | < 1 mm (SC-004) |
| limit interventions | not more than before (SC-004) |
| mean joint change | < 1 cm, largest ≤ 15 cm (SC-005) |
| time | < 60 s (SC-010) |

Then the fidelity report against the baseline (`tools/fidelity_report.py veo-szene-nah-ki --against baseline`): at most 2 % worse
(SC-006).

## 4. Clips for the owner (US2)

```bash
.venv/bin/python tools/viewer_shot.py veo-szene-nah-ki data/work/body-collision/PLAYER.mp4 --page compare --clip \
  --query "player=PLAYER&from=S&to=S&speed=0.25"
```

- **Scenes**: crossing steps, arms in front of the body, hands at the head.
- **Angles**: four, turned as in 025.
- **Ghost**: the motion before the correction.

The owner judges them (SC-009).

## 5. Viewer (US3)

```bash
.venv/bin/python tools/viewer_shot.py veo-szene-nah-ki data/work/body-collision/check.png --penetration data/work/body-collision/check.json
```

Expected:
- `selfCollision` of every figure has no pair over 1 cm, without the skull check of the arms (SC-008);
- the frame time in the same run is not higher than before.
