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

Keys of later stories are added with them. An unknown or missing key is an error that names the key.

Exit code 0: every requested step finished. Exit code 1: at least one failed. `failed.json` holds the end of the log per failure, `logs/` the full
logs. A step whose files exist is skipped. To repeat a step, move its files away.

The models are found through `FIGURES_SAM_PYTHON`, `FIGURES_GVHMR_HOME` and `FIGURES_LHM_HOME`. Their defaults lie under `models/`. A
missing one stops the step that needs it and names the variable.
