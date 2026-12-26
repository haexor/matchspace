# Contract: files of the page

`page_scene.py` writes them to `data/work/figures/NAME/web/`, beside the figures (figure-files.md), and links the folder as `web/data/NAME`.
The page is `/photoreal?match=NAME`. All of them are made from the video and stay local.

`scene.json`, positions in metres of the viewer (x along the pitch, y up, z towards the camera side), points on the ground as x, z:

| Key | Content |
|---|---|
| `format` | 1. The page refuses other numbers |
| `players`, `missing` | lists of `id` and `name`. `missing` are players on the pitch without a figure: the page says that the scene is incomplete |
| `frames`, `fps` | length of the scene |
| `camera` | the camera of the recording in `camera-path.bin`, the format of `tools/camera_path.py` |
| `ball` | lowest point of the ball per frame, `null` where it is unknown |
| `ballLook` | `light` and `second` colour (RGB 0 to 255) and the `share` of the second, or `null` when the video does not show them |
| `figureLight` | factor on the colours of the figures |
| `pitch` | `length`, `width`, and `ground` with `file` and its `margin` around the lines |
| `surroundings` | `walls` (`file`, `from`, `to`, `height`), colour of the `sky`, ground on the camera side `near` (`file`, `from`, `to`), `rail` or `null` |

Pictures hold display colours. The page shows them as they are, without lights and tone mapping.

Address of the page: `match`, `mode` (`broadcast`, `free`, `follow`), `t` (seconds), `player`, `orbit`, `ui=0` and `surroundings=0`.
