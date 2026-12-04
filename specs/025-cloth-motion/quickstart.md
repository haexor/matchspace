# Quickstart: checking cloth motion

Prerequisites:
- a worktree on `025-cloth-motion`;
- the main checkout's `web/data` (demo scene `veo-szene-nah-ki`);
- `.venv`.

The viewer tools run inside `nix develop`, and the template build outside it.

## 1. Build the templates with cloth parts

```bash
for p in youth-14-male youth-14-male-broad youth-14-male-slim adult-male adult-female; do
  .venv/bin/python tools/template_build.py $p          # outside nix develop
done
```

Expected:
- every glb lists `Cloth_shirt`, `Cloth_shirtLong` and `Cloth_shorts`;
- `presets.json` has `capsules` per preset;
- the build log names the moving points per garment (≤ 1000).

## 2. Unit tests

```bash
.venv/bin/python -m unittest discover -s tests -p "test_template_cloth*"
nix develop --command pnpm -C web test -- cloth
```

## 3. Baseline and after: the cloth report (US1, US2)

```bash
nix develop --command .venv/bin/python tools/viewer_shot.py veo-szene-nah-ki data/work/cloth.png \
  --cloth-report data/work/cloth-report.json
```

Expected:
- with cloth off, swing ≈ 0 everywhere;
- with cloth on:
  - the hem swings 1–4 cm and settles within 0.5 s (SC-003);
  - the held parts stay within 3 mm;
  - `shortsInShirt.frames` is 0 for every player (SC-001);
  - `bodyThrough` is not worse than off (SC-002);
  - `limits` are all 0 (SC-004).

## 4. Garment check with cloth off is unchanged (SC-007)

```bash
nix develop --command .venv/bin/python tools/viewer_shot.py veo-szene-nah-ki data/work/pen.png \
  --penetration data/work/pen-off.json --query cloth=0
```

Expected: the same result as on main.

## 5. Frame time (US3, SC-005)

```bash
nix develop --command .venv/bin/python tools/viewer_shot.py veo-szene-nah-ki data/work/ft.png \
  --frame-time --headed --prime --windows 3 --query "cloth=1&quality=standard"
```

Repeat with `quality=high`.

Expected:
- standard < 33 ms and high < 50 ms;
- the cost per player is in the cloth report.

## 6. Robustness (US4, SC-004)

```bash
nix develop --command .venv/bin/python tools/viewer_shot.py veo-szene-nah-ki data/work/seek.png \
  --cloth-report data/work/cloth-seeks.json --seeks
```

Expected: exit code 0; `limits` are all 0 over the scripted seeks, pauses, scene change and switching.

## 7. Owner's judgement (SC-006)

For chosen players, side-by-side clips with cloth off and on, via `--page compare --clip`, with the `cloth` parameter on each side.
They are written under `data/work/` and stay local.
