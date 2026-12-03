# Quickstart: Gait and contact

Validation guide. Commands run from the worktree root. Python tools use `.venv/bin/python`. The viewer runs in the devShell (`nix
develop`). Clips and pictures go under `data/work/` (git-ignored, they show minors).

## 1. Baseline (US1)

```text
.venv/bin/python tools/motion_report.py web/data/veo-szene-nah-ki --contacts 10
```

The expected values on today's motion (SC-001) are:
- planted share by pace band: 0.255 walk, 0.214 jog, and no demo-scene sprint sample (original mean of both feet; scene medians; checks.md);
- slip in stance 0.08–0.70 m/s per player (scene median 0.126 m/s);
- bounce in range 0.20 of steps in the demo scene (0.33 in scene 722), phase 0.49 and 0.54 respectively;
- path / knee / hand jitter 1.58 / 3.33 / 3.43 cm per frame in the demo scene, measured as RMS of the second difference;
- a list of contact events deeper than 2 cm with video times.

A second run gives an identical `motion/report.json`. Write the numbers into `specs/023-gait-and-contact/checks.md`.

## 2. Rebuild and compare (US2, US3, US4)

```text
.venv/bin/python tools/motion_update.py web/data/veo-szene-nah-ki -- <veo_scene.py arguments of the nah run>
.venv/bin/python tools/motion_report.py web/data/veo-szene-nah-ki --previous --contacts 10
.venv/bin/python tools/check_motion.py web/data/veo-szene-nah-ki
nix develop --command bash -c ".venv/bin/python tools/fidelity_report.py veo-szene-nah-ki --against baseline"
```

Before the first rebuild, check whether `motion.previous/` already exists. `motion_update.py` preserves the first previous snapshot, so
archive or remove a stale snapshot with `tools/motion_update.py SCENE --drop-previous` when it is not the 018 baseline. Keep the newly
created snapshot for later comparisons.

The run's arguments are the ones of the 018 rebuild: see `specs/018-natural-motion/checks.md`.

Expected:

| Story | Targets |
|---|---|
| US2 | SC-002 (bounce bands and phase), SC-003 (planted share and slip), SC-004 (cadence) report `ok`; `Path bound` within 0.15 m and 0.05 m (SC-007) |
| US3 | SC-005 `ok` (no overlap deeper than 1 cm, no contact step above 2 cm per frame) |
| US4 | SC-006 `ok` (jitter halved, the 018 quick share down by at most 5 points) |
| every story | fidelity report `worse: none` beyond tolerance; balance violations at most 0.66 %; no player or ball missing (SC-008) |

## 3. Owner judgement (SC-009)

Open the comparison page with the previous motion as a ghost, for a sprint, a jog, a walk, a duel and the moment of the owner's
screenshot:

```text
http://127.0.0.1:8765/compare?match=veo-szene-nah-ki&player=<id>&from=<s>&to=<s>&speed=0.25
```

The report's contact list gives absolute video times. `/compare` and `viewer_shot.py` take seconds from the scene start; subtract the
scene start time (1480 s for `veo-szene-nah-ki`, 722 s for `veo-szene-722`) from a reported video time before using it as `from` or `to`.
Clips for later viewing:

```text
python tools/viewer_shot.py veo-szene-nah-ki data/work/motion/<id>-<moment>.mp4 --page compare \
  --query "player=<id>&from=<s>&to=<s>&speed=0.25" --clip
```

## 4. Foul scene (US3)

Rebuild `veo-szene-722` the same way. Its falls keep their motion (no bounce on the ground). Contact applies there too, and SC-005 holds.
