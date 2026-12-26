# Contract: figure files for the browser

`tools/figures/export_figure.py` writes three files per player to `data/work/figures/<scene>/web/`. All numbers are little endian. Lengths
are metres in the axes of the viewer: the pitch centre is the origin, x runs along the touchline, y points up, z towards the near touchline.

`<player>.json`

| Key | Meaning |
|---|---|
| `levels` | levels of detail, finest first: `n` splats, starting at byte `offset` of `<player>.bin` |
| `frames`, `fps` | length and rate of the movement |
| `hip` | per frame x and z of the hip centre |
| `madeFrom` | checksum of everything the files were made from. `export_figure.py` compares it to decide whether to write again |

It is written last. When it exists, the other two files belong to it.

`<player>.bin` holds the levels one after the other. Each level holds these arrays one after the other, `n` rows each:

| Array | Type | Meaning |
|---|---|---|
| place | 3 × float32 | centre of the splat on the body with straight arms and legs |
| colour | 4 × uint8 | red, green, blue as shown on the screen, and opacity |
| spread | 6 × float16 | covariance xx, xy, xz, yy, yz, zz in cm² |
| bones | 4 × uint8 | the bones that move the splat most, strongest first |
| weights | 4 × uint8 | their shares, 255 = 1. They add up to about 255 |

`<player>.bones` holds `frames` × 55 × 12 float32: per frame and bone the first three rows of the matrix (row by row) that moves a place on the
body with straight arms and legs into the scene. The place of a splat is the weighted mean over its bones. Its covariance is turned by the
weighted mean of the matrices.
