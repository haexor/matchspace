# Steps of feature 032

Numbers only: the broadcast frames, crops, faces and names stay local (`data/work/broadcast/`, `web/data/`).

## US1 Shots and camera per frame

- Shot lists (`tools/shot_list.py`, CPU): Denmark–Norway 54 shots, Real–Alavés 111, Atlético–Betis 147, Genoa–Milan run. Each scene lies inside one shot of kind
  `main` with hard cuts on both sides.
- Scene ranges (video frames, END exclusive, 25 fps): Denmark–Norway 1269–1599 (330 frames, 13.2 s), Real–Alavés 5732–6010 (278 frames, 11.1 s),
  Atlético–Betis 6563–6853 (290 frames, 11.6 s).
- Camera per frame (`tools/broadcast_camera.py`, CPU, about 6 minutes per scene), median distance of the drawn pitch lines to the line mask at
  1280 px:

  | Scene | Median of frames | Max | Frames ≤ 3 px | Inferred | Zoom jumps > 8 % | Spread of the single-frame positions |
  |---|---|---|---|---|---|---|
  | Denmark–Norway | 1.41 px | 2.49 px | 100 % | 0 | 0 | 0.10 / 0.15 / 0.12 m |
  | Real–Alavés | 1.32 px | 2.42 px | 100 % | 0 | 0 | 0.14 / 0.08 / 0.09 m |
  | Atlético–Betis | 0.96 px | 1.77 px | 100 % | 0 | 0 | 0.05 / 0.26 / 0.05 m |

  SC-001 (median ≤ 3 px in ≥ 95 % of frames, max ≤ 10 px) is met in all three.
- Looked at myself (line overlay, six frames over each scene and full-size crops): penalty area, goal area, arc, goal line and touchline lie on the
  real lines through pan and zoom. The largest offset seen is on the penalty arc of Denmark–Norway near the end, about 2–3 px. A substitution
  graphic covers part of the pitch in the first frames of Real–Alavés (graphics mask, T021).
- What did not work on the way: a joint fit of all frames with a free position stuck about 3 m off on rendered pitches; replaced by the median
  of single-frame positions. The first real run inferred every frame: the grid was too coarse for a zoomed view and the line threshold came from
  bright shirts and boards; fixed with a denser grid and a threshold taken over grass only.
