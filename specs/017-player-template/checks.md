# Checks: feature 017

Results of the image and measurement checks of the tasks, newest last. Screenshots show minors and stay local.

## T014 – squad page with the previous figure (2026-11-29)

- `tools/viewer_shot.py veo-szene-nah-ki … --page squad --query "turn=0&figure=legacy"` (front) and `side=back` (back),
  1600×900, scene data from the main checkout (`--web`).
- 20 of 20 figures of `veo-szene-nah-ki` shown (`meta.json`: 8 own, 11 opponent, 1 referee): rows own 6 + 2,
  opponent 6 + 5, referee 1; number tags in team colours, `?` for unknown numbers; back view shows the printed back
  numbers 5, 6, 15 (own) and 7, 15 (opponent).
- Time to the ready signal (SC-001, software WebGL in the headless browser): 5.7 s cold, 2.4 s warm (target ≤ 10 s).
- Click on a figure opens `/player?match=…&player=<id>&tpose=1` (picking against invisible cylinders; a drag of more
  than 5 px counts as orbiting, not as a click).

## T055 / T056 – owner findings (2026-11-29)

- Sleeves: close-ups (`/player?…&tpose=1&turn=0&figure=legacy&cam=1.25,2.4,0|180`, scale 2) of referee-1001 (plain shirt)
  and own-6 (kit sheet) show straight sleeve ends front and back after the fix; before, both zigzagged along the
  triangles.
- Head: forearm or hand inside the head (sphere 0.095 m + 0.04 m arm radius around the middle of the ears), frames
  with more than 1 cm: referee-1001 6 → 0 (max 4.7 cm at frame 248). `pose_selfcontact.py` on the scene: frames with
  an arm more than 3 cm in trunk or head 7 → 0. Frames 240 and 248: the hand rests on the back of the head.
- Owner: the arm still passed through the drawn head (the pose fix works on the middle of the ears; the figure's skull and
  hair are larger and the head is scaled for small players). After the viewer-side clearance, referee-1001 frame 248 from
  four sides: arm and hand outside the head; the hand hovers a few cm above the hair (ellipsoid from the bounding box of
  head and hair is generous) – to be tuned on the template figure.
