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

## US2 Scene chain on broadcast clips

Measured on the broadcast clips; none of the panorama's tuned values is taken over without a check here.

- Camera smoothing: the per-frame fit moved a still ground point by 6.6 cm from frame to frame; a Gaussian over pan, tilt, roll and
  focal length (σ = 2 frames) brings it to 0.4 cm, at a line fit of 1.44 px median instead of 1.41.
- Gliding (feet sliding over the grass): 66 % of player frames on Denmark–Norway, 56 % and 63 % on the other two, against 75 % on the panorama
  with the same code: a general issue of the gait, not of this camera.
- Shirt colours: kits are clustered per clip (6 to 8 groups); every cluster gets its class after a look at the cluster sheet. On Atlético–Betis a group
  of small, blurred players whose torso crop is mostly grass mixes both teams at 6, 7 and 8 groups; with 8 it holds 10 % of the boxes and stays
  unknown. A track takes the colour of most of its boxes; no bib filter on clustered kits (it took the shading of a kit for a bib).
- Tracking: the duplicate rule merged two players running side by side and absorbed a track that had run on its own for 13 s; fixed (both must be
  seen together in no more than half of their close frames, and the close frames must cover half the younger track's life). On the panorama this
  recovers one lost player (21 → 22 tracks, boxes assigned 5945 → 6228).
- Players: Denmark–Norway 24 tracks (11 + 12 incl. goalkeeper + referee), Real–Alavés 25 (11 + 13 + referee); at most 3 % of the boxes of any
  colour class stay without a scene player on Denmark–Norway. 0 of 693 sampled player frames are without a pose.
- Ball: the detector finds the ball in 10–18 % of the frames after cleaning. Spare balls on stands behind the goal line and at the corner flag
  stay in view for less than the 2 s the fixed-spot rule needs (the camera pans away) and were taken for the match ball for up to 2 s at a time;
  a still ball more than 0.5 m beyond the lines is now a spare ball, except inside the net (Denmark–Norway ends with a goal: the ball rests in
  the net from 10 s on). A higher detector resolution (1920 and 2560 instead of 1280) found the ball at the foot no more often, gave more false
  hits and took 2–5 times as long. The missing stretches are mostly crosses in the air in front of the stands.
- Nearness gate of the viewer: the panorama's 80 px (player at the ball) would refuse all three clips (61–77 px). On sharp 720p frames the fitted
  skeletons lay on the players at 61–62 px, so a broadcast clip counts as near from 60 px; below that nothing was checked.
- Viewer, broadcast camera (Denmark–Norway at 1.0, 4.4, 7.6 and 10.6 s, beside the video frame): pitch lines, goal and box lie where the
  video has them; both teams and the referee stand where the video shows them; at 7.6 s the cross (red player swinging, white player
  blocking, ball between them) matches the video. Open:
  - In long stretches without a ball find the ball runs straight from one find to the next instead of staying at the foot of the
    player who dribbles (at 4.4 s it lies several metres ahead of him). Only a ball in the hands (`tools/ball_carry.py`) follows a player
    today; a ball at the foot through a gap is a general gap, more visible here because the gaps are longer.
  - The goalkeeper wore his team's outfield kit: `tools/keeper_role.py` did not run on broadcast scenes (T006). Now it measures his own
    kit from the clip (Denmark–Norway: ΔE 24.6 from the team's shirt, yellow as in the video) and the viewer shows it.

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

## US3 Close-ups (second pass, all three matches)

- With the receipt-word filter and the sharpest back as the crop: Denmark–Norway 189 sightings in 17 shots (14 with a face, 11 with a number
  or name), Real–Alavés 743 in 40 shots (53, 64), Atlético–Betis 662 in 57 shots (66, 30). On CPU 13–17 minutes per video.
- A crop three pixels high stopped the text reader (it took the rows for colour channels); such strips are skipped.
- Proposed links by team and number: Denmark–Norway 1, Real–Alavés 5, Atlético–Betis 0 (two numbers carried by several close-up persons:
  ambiguous, not linked). Face and number rarely share a shot, and the scenes know a number for only some players, so most faces need the
  owner's link by hand. The faces include referees, mascots and staff; the team of a close-up from its shirt colour is unreliable.
- Image-AI candidates (`tools/broadcast_candidates.py`): on Denmark–Norway 21 players with at least one side, crops mostly 50–90 px high.
  Plan (no call made): Denmark–Norway 56 views from crops + 12 generated from other views, Real–Alavés 56 + 19, Atlético–Betis 55 + 5;
  about 3.90 USD for all three at the measured 0.019 USD per image (upper estimate about 4.80 USD).
- Goalkeepers: the measured own kit (`tools/keeper_role.py`) found one goalkeeper per clip. On Real–Alavés a striped shirt fell into a
  mixed colour cluster in 55 % of its boxes and the track had become a goalkeeper of the other team; a track whose boxes show one team's
  colour at least 25 % of the time now keeps that team (the real goalkeepers show it at most 1 %). Real–Alavés after the fix: 12 + 13
  players, 1 goalkeeper, 1 referee; the player now links to his close-ups by number.

### Yellow match ball (found in the viewer check of the second and third scene)

The viewer showed the ball at the far touchline or at the goalkeeper while a player dribbled it elsewhere. Cause: `veo_ball.py`
dropped every hit that is not white, and two of the three matches use a yellow ball. The detector had found it all along
(confidence 0.5 to 0.8 at most checked spots). A broadcast clip now tells its ball colour itself (`ball_look.ball_colour`:
the colour for which the sure hits collect more confidence); the panorama keeps the white check.

| Scene | Ball colour | Frames with a ball before | after |
|---|---|---|---|
| broadcast-den-nor-51 | white | 18 % | 18 % |
| broadcast-rma-ala-229 | yellow | 14 % | 68 % |
| broadcast-atm-bet-262 | yellow | 10 % | 56 % |

At five spots read by eye from the video the new track lies within a few pixels of the ball.

### Goalkeeper lost after a dive

In broadcast-rma-ala-229 the goalkeeper's track ended at his dive (frame 166); the next piece began 7 frames later, 1 m away, but was
dropped: tracks of unknown colour are never stitched, and on its own it is shorter than the 5 s a goalkeeper needs. The figure lay
on the ground until the end while the real goalkeeper stood up. `own_scene.join_keeper` now continues a goalkeeper across such a gap
(clustered colours only, same reach limits as `stitch`). His track covers frames 0 to 268; the other two scenes keep their players.

### One defender shown twice

In broadcast-rma-ala-229 a defender's track broke while the goalkeeper covered his feet: the next piece began one frame later, but its
ground position lay 2.7 m away, so linking called it unreachable and the viewer showed two figures for the whole scene.
`identity_link.path_cost` now accepts a piece that begins at most 2 frames later when its box overlaps the last one (IoU at least 0.3). The body
size is left out of the comparison there, because it is measured from the same covered feet.

### Demo run with the image AI (one scene)

The owner wants a demo, not a full run: only broadcast-rma-ala-229 was dressed. 23 players, front and back for all, sides for 15
(the cost limit stopped the rest); 1.87 USD for the views and 0.08 USD for two kit sheets. Only one of the five confirmed close-up links
shows a face, the other four are backs; the remaining faces come from the scene crops, so they look real but need not resemble the player.
Broadcast scenes have no video texture (`veo_looks` needs a still camera): the viewer now takes the face without one (`looks.js faceLookOf`).
Known gaps: the AI invented crest and sponsor of the away kit, there are no hair styles for curls or locks, and faces in three-quarter view pick up
background on the far cheek (corrected by hand for one player by mirroring the clean half).

### Shirt of the adult figure

The owner saw at once what the front views had not shown: the shirt of the adult figure was squeezed across the chest, its hem crooked, its back
stood off like an elephant's rear. Broadcast scenes are the first to dress players in `adult-male`; the youth figures had the same faults, weaker.

- `template_profile.hanging_profile` added the way of the moving slice centre to the radius: the back stood 10 cm off at the hem. One upright
  axis now, and the shirt comes back in below a bulge (`HANG_TAPER`).
- `relax_on_profile` applied the blend 160 times, which turned it into a ledge under the armpits. The blend is now applied once, at the end.
- `template_hem`: the weights at the hem are smoothed wider (80 passes) and take 70 % of the legs: no notch between the legs.
- `garment-uv.js`: the lettering followed the neckline column by column and bent into an arch; below 14 cm every column reads the same row.
- `kit_sheet`: the collar ring was measured half as wide as drawn on a white shirt; logos on the shorts were torn by the speck removal.

Garment check, every 10th frame, before and after: skin through the shirt unchanged (1 figure frame in this scene, none in veo-szene-nah-ki);
shorts through the shirt 10 → 13 figure frames here (deepest 15.5 → 8.8 mm) and 3 → 6 there (deepest 6.1 → 8.9 mm); arms in the trunk
4 → 2 here, 9 → 18 there, most of it one player with his hands on his hips. Only `adult-male` was
installed for the viewer; the youth figures and `adult-female` change with their next build. Figures are to be looked at from all sides, not only from the front.
