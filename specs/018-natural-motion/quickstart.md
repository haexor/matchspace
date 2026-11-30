# Quickstart: checking natural motion

Prerequisites: `.venv` (numpy, scipy), the body readings of the demo scene (`data/work/veo-2026-11-01/nah/nah.det.json.body.npz`), the
`veo_scene.py` arguments the test scenes came from (README, "Own matches from Veo"), ffmpeg, the viewer build
(`nix develop --command pnpm -C web generate`).

1. Baseline (before any change of the chain): rebuild the motion of both test scenes with the current code so that `motion/raw.npz`
   exists, then measure.

   ```sh
   .venv/bin/python tools/motion_update.py web/data/veo-szene-nah-ki -- <veo_scene.py arguments of the nah run>
   .venv/bin/python tools/motion_report.py web/data/veo-szene-nah-ki --candidates 10
   .venv/bin/python tools/check_motion.py web/data/veo-szene-nah-ki
   ```

   Expected: a table per player and body part; scene mean `kept` well below 0.7 (recorded in `checks.md` as the baseline); 10 candidates
   with video times; violations as today (0.2 % in the close scene).

2. After each step of the chain: rebuild again (the first previous motion stays in `motion.previous/`), measure with `--previous`.
   Expected: `kept` rises towards ≥ 0.7 (SC-001), `jitter` not above the baseline (SC-002), violations not above the baseline (SC-003).

3. Look at the five largest candidates in the comparison page and judge them against the video (SC-004):

   ```text
   http://127.0.0.1:8765/compare?match=veo-szene-nah-ki&player=own-6&from=3.2&to=4.4&speed=0.25
   ```

   Expected: the figure moves with the video; the ghost shows how stiff it was.

4. Clip for the record (stays local):

   ```sh
   python tools/viewer_shot.py veo-szene-nah-ki data/work/motion/own-6-feint.mp4 --page compare \
     --query "player=own-6&from=3.2&to=4.4&speed=0.25" --clip
   ```

5. Foul scene: rebuild and compare its falls (SC-006); running players without readings show arm swing, bounce and lean into curves but
   no feints (FR-013a).

6. Tests: `.venv/bin/python -m unittest discover tests` and `nix develop --command pnpm -C web test`.
