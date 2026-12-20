# Planned local replay commands

Run `tools/replay_export.py` with `--web` pointing to the built viewer and assets, `--scene`, `--video`, `--camera`, `--player`, `--first`, `--count` and `--out`. Produce the motion pair, source reference, local mesh cache and measurements.

Run Blender in background with `tools/replay_render.py`, followed by `--` and the output directory, `--view recording|side|follow`, `--motion original|corrected` and optional `--still` with a scene frame. Keep lighting, surface detail and sampling configurable. Produce images and encode consecutive frames at scene rate.

Missing assets, invalid ranges, failed figure loads and incomplete frames must fail explicitly. Keep results separate from the input. No remote transfer or application API.
