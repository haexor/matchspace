# Data Model

All files lie in the output folder of a scene, `data/work/figures/<scene>/`, which git ignores.

| File | Content | Written by |
|---|---|---|
| `scene/` | copy of the finished scene, one track per person | `join_tracks.py` |
| `<player>/view/NNNN.jpg` | the player's own view, one picture per video frame | `player_views.py` |
| `<player>/view.npz` | camera of these pictures at the times of the video (`v*`) and at 25 per second (`s*`): `W` rotation, `C` place, `K` focal length and centre, `lens`, `d` distance; `fps` | `player_views.py` |
| `tvcam.npz`, `real.mp4` | camera that follows the ball, and the video seen through it | `player_views.py` |
| `<player>/body.npz` | body readings: `frame`, `kp3d` (70 points, m), `kp2d` (pixels), `cam_t` | `read_bodies.py` |
| `<player>/obs.npz` | the player's readings at 25 per second: `rel` (points around the hip, pitch axes), `k2`, `occluded`, `height`, `syn` (pose of the scene), `track`, camera `W C K`, `view_scale`, `view_frame`. `k2`, `K` and `height` are in pixels of the view scaled so that a player is 110 high; times `view_scale` they are pixels of `view/` | `observations.py` |
| `traits.json` | per player: team, goalkeeper, safe number, number readings, colour of hair, face, arms, knees, socks and boots | `traits.py` |
| `who.json` | `match`; per player `known` (the same person in other scenes) and `pictures` (`present`, `present, of somebody else` when the link shows a person other than the known one, `taken over`, `new`, `missing`, `incomplete` when the folder was put there by hand and a picture is absent) | `who.py` |
| `photos/<player>/` | folder or link with `front.png` and `back.png` | `who.py` |
| `<player>/cut_front.png`, `cut_back.png`, `pictures.json` | the player cut out of their pictures, with alpha, and the checksums of these pictures. A replaced picture deletes everything made from the old one | `cut_out.py` |
| `<player>/photo_pose.npz` | body readings of both pictures: `front_` and `back_` with `kp3d`, `kp2d`, `cam_t`, `focal` | `photo_pose.py` |
| `colours.json` | `skin` and `white`: light of the scene on skin and white cloth; per player `shirt` (RGB) and `hair` (brightness), as the page shows them | `colours.py` |
| `<player>/network.pt`, `shape.npy` | the figure as the network makes it, and the body shape (10 values of SMPL-X). A new shape deletes the solved movement | `fit_figure.py --shape` |
| `<player>/learned.npz` | learned movement at 25 per second: `root`, `body` (rotation vectors of SMPL-X in pitch axes), `betas`, `readings`. Only `readings` for a player hardly seen | `learned_motion.py` |
| `<player>/motion_seen.npz` | movement solved from what was seen: `root`, `body`, `hip`, `hip0`, `scale`, `joints`, `sole`, `low`, `error`, `seen`, `qual`, `blind` | `solve_motion.py` |
| `<player>/fill.npz` | `root`, `body`, `hip` with the unseen stretches filled, `use` where | `fill_motion.py` |
| `<player>/motion.npz` | the finished movement, fields as `motion_seen.npz` | `solve_motion.py --filled` |
| `spacing.npz` | per player and frame how far to move them on the ground (m) | `spacing.py` |
| `ball.npy` | the ball (frames, 3), z above the grass | `ball_path.py` |
| `<player>/figure.npz` | the fitted figure: `standing` (places with the arms down), `points` (with straight arms), `covariance`, `colour`, `opacity`, `weights` of the 55 bones, and the skeleton `joints`, `parents`, `hands` | `fit_figure.py` |
| `<player>/fit.png`, `turn.png` | the pictures beside the figure, and the figure from eight sides before and after the fit, to look at | `fit_figure.py` |
| `web/<player>.json`, `.bin`, `.bones` | figure and movement for the browser ([contract](contracts/figure-files.md)) | `export_figure.py` |
| `check.json` | per player the numbers a viewer would notice, `over` names the limits that are passed | `check.py` |
| `new/` | best crops of players without pictures, `index.json` and `teams.json` for `tools/photo_ai.py` | `who.py` |

Later stories add their files here. Rules: a missing value is NaN, except in `scene/`, whose integer files use the markers named in its `meta.json`. Lengths in space are metres, the pitch centre is the origin, z points up.
