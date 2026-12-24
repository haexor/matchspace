# Quickstart: Practice Scenes from Broadcast Footage (032)

Prerequisites: the four videos under `data/raw/videos/`, the project `.venv`, the SAM 3D Body environment, `models/` as for panorama scenes, an OpenRouter key in `.env`
for the image AI. All outputs stay in `data/work/broadcast/` and `web/data/` (git-ignored). Commands: [contracts/cli.md](contracts/cli.md).

## 1. Shots and camera (US1)

```sh
V="data/raw/videos/<video>.mp4"; W=data/work/broadcast/den-nor
.venv/bin/python tools/shot_list.py "$V" $W/shots.json --sheet $W/shots
.venv/bin/python tools/broadcast_camera.py "$V" $W/shots.json START END $W/camera.json --overlay $W/lines.mp4
```

Expected: `shots.json` lists the scene's shot as `main` with the limits of [research.md](research.md) R1; `lines.mp4` shows the drawn pitch lines on the real lines in every
frame; the tool prints the median and maximum line distance (SC-001: ≤ 3 px median in 95 % of frames, ≤ 10 px max).

## 2. Scene (US2)

Base match folder from a local `$W/match.json` (name, teams with colours seen in the video, one period) and the camera file, then the scene chain as for a
panorama scene without Veo (README "Own matches from Veo", step 5 onward) on the scene clip `$W/clip.mp4` (written by `broadcast_camera.py --clip`), with the
broadcast camera file:

```sh
.venv/bin/python tools/own_match.py $W/match.json $W/camera.json web/data/broadcast-den-nor-base
.venv/bin/python tools/camera_path.py $W/camera.json web/data/broadcast-den-nor-51
```

Expected: `/?match=broadcast-den-nor-51&mode=broadcast` shows the scene from the broadcast camera, lined up with the broadcast clip below it; no player or ball vanishes.

## 3. Faces (US3)

```sh
.venv/bin/python tools/closeups.py "$V" $W/shots.json $W/closeups.json
.venv/bin/python tools/closeup_link.py $W/closeups.json web/data/broadcast-den-nor-51
```

Then the image-AI step with `--dry-run` first (plan and cost shown to the owner), the paid run only after the owner agrees; both face variants; blind comparison.

Expected: per linked player a face in `/squad?match=…`; the owner judges likeness side by side with the close-up (SC-006).

## 4. Report (US4)

`fidelity_report.py` on the scene as for panorama scenes. Expected: `fidelity/report.json` with camera, coverage and overlap measures and the comparison with the best panorama scene, plus the side-by-side video.

## Regression

Rebuild one panorama scene (`veo-szene-nah-ki`) after the foundation step: output identical to before (FR-021).
