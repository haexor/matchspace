# Contract: scene file and build command

```text
.venv/bin/python tools/figures/build.py SCENE.json [--only STEP,...] [--players ID,...]
```

The scene file is JSON. Paths are relative to the folder the command runs in, normally the repository root.

| Key | Required | Meaning |
|---|---|---|
| `source` | yes | folder of the finished scene (`meta.json`, `tracks.bin`, `poses/`). Never changed |
| `camera` | yes | calibration of the panorama (`tools/veo_camera.py`) |
| `video` | yes | recording of the scene |
| `detections` | yes | detections of the clip. The files of the ball search and the number reader lie beside it |
| `teams` | yes | kit descriptions of both teams (`tools/team_detect.py`); by hand also `own-gk`, `opponent-gk` and `referee`, without which goalkeepers and referees get no new pictures |
| `match` | yes | name of the match. Scenes with the same name show the same players |
| `rail` | no | railing in front of the camera side, for the page: `y`, `height`, `post` (distance of the posts) and `first` (x of one of them) in metres. `y` and `first` are pitch coordinates from the centre spot: `y` is negative towards the camera, such as -30.5, and `first` negative left of the centre as the camera sees it |

An unknown or missing key is an error that names the key.

Exit code 0: every requested step finished. Exit code 1: at least one failed. `failed.json` holds the end of the log per failure, `logs/` the full
logs. A step whose files exist is skipped. To repeat a step, move its files away. A player whose two pictures were already used in another scene
takes over what was made from them there: the cut pictures, the body shape and the figure.

The step `who` never orders pictures. It writes the crops of players without pictures to `new/` and prints the command that orders them. When the
pictures are there, run `--only who` again. A person can confirm pairs in `data/work/figures/people/MATCH.json`: a list of pairs
`["scene/player", "scene/player"]`. Confirmed pairs come before the comparison.

The models are found through `FIGURES_SAM_PYTHON`, `FIGURES_GVHMR_HOME` and `FIGURES_LHM_HOME`. Their defaults lie under `models/`. A
missing one stops the step that needs it and names the variable.
