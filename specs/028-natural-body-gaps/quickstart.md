# Quickstart: Natural body, the remaining gaps

- **Python tools**: run them in the devShell, with `nix develop` and `.venv/bin/python`. A new worktree needs `.venv`, `data`, `models`,
  `web/data` and `web/models` linked to the main checkout's; the pipeline reads `web/models/Xbot.glb` and the YOLO weights next to its own code, and
  `viewer_shot.py --clip` writes only under its checkout's `data/work/`.
- **Clips and frame-time runs**: run them outside the devShell, with `--headed --prime` for the NVIDIA GPU.
- **Scenes, clips and renders**: they stay local (`web/data/`, `data/work/natural-body-gaps/`). Only numbers go into `checks.md` and
  pull requests.

## 1. Tests

```bash
nix develop -c .venv/bin/python -m unittest discover -s tests -t .
nix develop -c bash -c 'cd web && pnpm exec vitest run && pnpm exec vue-tsc --noEmit && pnpm exec eslint .'
python3 .code-checks/check.py
```

Expected:
- **Shared fixture**: Python and TypeScript read `tests/fixtures/joint-angles.json` within 0.1°, including its new cases:
  - a straight leg with the foot turned in;
  - a knee bent 19°, 20° and 21°.
- **No edge at 20°**: the foot's turn reads the same on both sides of the old 20° edge.

## 2. Baseline (before each story)

```bash
for s in nah-ki nah2-ki wurf-ki 705 722 4928-luft; do
  nix develop -c .venv/bin/python tools/check_motion.py web/data/veo-szene-$s --listing 3 | sed -n '/Joint range/,$p'
  nix develop -c .venv/bin/python tools/motion_report.py web/data/veo-szene-$s --previous
done
```

Expected on the merged scenes (2026-12-08):
- beyond a range with the new readings: 0.56–1.97 %, up to 136°;
- crouch: 5.1–12.4 %;
- arms against legs: 75–90 %;
- with the new rule: "Facing back" on nah-ki 0.5 %.

The numbers before each story go into `specs/028-natural-body-gaps/checks.md`.

## 3. Candidate build (US1–US4)

Build each story's candidate into a copy of the scene, as in 027:
- `web/data/veo-szene-SCENE-028-us1`, and so on (`-028-us2`, `-028-us3`, `-028-us4`) for the later stories;
- the ghost is the merged motion;
- tools/motion_update.py with the run arguments recorded in `specs/027-natural-body/checks.md`;
- --match-tracks for 4928-*.

Run section 2 on the candidate paths. Change `story_suffix` to the story being checked:

```bash
story_suffix=028-us1 # use 028-us2, 028-us3 or 028-us4 for later stories
for s in nah-ki nah2-ki wurf-ki 705 722 4928-luft; do
  scene="web/data/veo-szene-$s-$story_suffix"
  nix develop -c .venv/bin/python tools/check_motion.py "$scene" --listing 3 | sed -n '/Joint range/,$p'
  nix develop -c .venv/bin/python tools/motion_report.py "$scene" --previous
done
```

Expected per story:
- **US1**: at most 0.5 % beyond a range, none more than 5° beyond (SC-001). "Bone spin" counts no more than before 027.
- **US2**: crouch at most 5 % (SC-003). 4928-luft own-1009 still crouches at 31.0–33.4 s.
- **US3**:
  - push-off: the heel rises inside the published range in at least 90 % of steps (SC-004);
  - arms against legs: at least 90 % (SC-005).
- **US4**: "Facing back" at most 0.1 % (SC-006).
- **Every story**: SC-008 holds.
  - Fidelity report at most 2 % worse. It runs 20–28 min per scene: delegate it.
  - Contact slip median ≤ 0.05 m/s.
  - The 026 overlap measure no worse.
  - Legs crossed, arm in shirt, leg sideways no worse.

## 4. Viewer figure check (US1, US5)

```bash
nix develop -c pnpm -C web generate
.venv/bin/python tools/viewer_shot.py SCENE data/work/natural-body-gaps/check-SCENE.png --build web/.output/public \
  --penetration data/work/natural-body-gaps/check-SCENE-penetration.json --headed --prime
```

Expected:
- **US1**: the joint range of the figure is 0 % (SC-002).
- **US5**:
  - arm in trunk at most 1 % (SC-007);
  - the `hand contact` line lists resting hands on nah2-ki (own-1003, hands on the hips) and the ball held at the throw-in of wurf-ki.

## 5. Owner clips

```bash
.venv/bin/python tools/viewer_shot.py SCENE data/work/natural-body-gaps/usN/NN-SCENE-PLAYER-VIEW.mp4 --page compare \
  --query "player=ID&from=S&to=S&view=front" --clip --headed --prime
```

- Four angles (front, left, back, top) for each case the story names, with the ghost showing the merged motion.
- Watch every clip yourself before handing it over, and note what moves over several frames.
- US5 uses close stills from the match viewer instead.
