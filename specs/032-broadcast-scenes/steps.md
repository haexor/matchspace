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

## US3 Close-ups (first pass, Denmark–Norway)

Data stays local (`data/work/broadcast/<m>/closeups.json`, crops in `closeups-crops/`); no names or faces here.

- 17 close-up shots, 189 sightings after linking per shot, 14 with a usable face (60–170 px wide), many backs.
- Faces: sharp and large in the tunnel, celebration and substitution shots; most frontal score 0.85. Referees and match mascots
  (children) are found too: they are never linked to a scene player.
- Back print is found reliably (name line and number as print that stands out from the shirt colour). Reading is the limit:
  - Numbers: the blocky kit font defeats both local readers on some backs (a 3 read as 1 by TrOCR and by our digit network at
    once). A number counts only when both agree; in the first pass 9, 8, 8, 16 and 3 were right, one 3 was read as 1.
  - Names: 15–25 px high at 720p; TrOCR gets one or two letters wrong per name, which the similarity vote absorbs only when
    several sightings read it. TrOCR (printed) is fine-tuned on shop receipts and turns unreadable print into receipt words
    (CASH, TOTAL, ITEM): these are filtered.
  - Fast replays smear the backs; the sharpest back becomes the crop.
- Consequence: links stay proposals for the owner; the image-AI reading of the back crops is the second opinion for numbers and
  names (paid, only after the owner agrees to plan and cost).
