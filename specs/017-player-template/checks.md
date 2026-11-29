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
