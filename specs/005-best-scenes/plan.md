# Plan: Best Scenes in Front of the Camera

Spec: [spec.md](spec.md). Goal according to the user: bring a few short scenes (three to five) to top quality, as a
preview of what would be possible with several video streams. Not the whole match.

## Technical framework

- Language and environment as before: Python in `.venv` (numpy, scipy, opencv, torch, ultralytics, transformers), viewer in
  three.js without a build step, local review tools. Tests with pytest in separate files under `tests/`.
- Data: raw video and everything derived from it stays local (`data/raw/`, `data/work/`, `web/data/`), none of it in the
  repository (movement and image data of minors). Player crops and the views generated from them are the exception: the
  image AI of feature 011 sends them to an external service by design (FR-021).
- Constitution: own worktree (`../matchspace.worktrees/005-beste-szenen`), files under 500 lines, tests separate,
  conventional commits without references to tools, check the knowledge graph before new functions.

## Measurements that determined the design (2026-11-24)

| Zone (player 1.70 m, panorama 2048×2048) | Player height | Ball |
|---|---|---|
| Centre, 10 to 20 m from the camera | 105 to 125 px | about 8.5 px |
| 50 m away | 45 px | 4 to 5 px |
| Far to the side (x ≈ ±30 m) | 70 to 80 px | 2 to 4 px |

- The camera stands at x ≈ 0, 9.5 m behind the near touchline. The **close zone** is the strip about 10 to 25 m
  away (pitch coordinate y from −27 to −12) and 5 to 24 m to the side of the centre. At |x| < 5 m lies the seam between
  the two lens images; a figure is split there, which gives poor scores.
- Our own ball detection found the ball in only 60 % and 29 % of the frames in scenes 705 and 722. In the close zone it has to be much
  better; the scene finder measures that (SC-001).
- Veo's base match (ball and 94 track ids, 25 Hz from 2.5 Hz) exists for the whole match. It is good **only for the
  preselection** of the time windows; Veo's ball is smoothed (no impacts) and no measure of contacts. Measurement is done on the video.

## Approach in stages

The stages correspond to the stories of the spec; each can be delivered on its own.

### Stage 1 - Scene finder (US1)

1. **Preselection** from the base match in 15-second windows (step 5 s): share of time with the ball in the close zone,
   players within 3 m of the ball (duel, dribbling), changes of pace. Windows that overlap are merged.
2. **Fetch video sections**: only the best candidates, about 45 seconds each, with `ffmpeg -ss … -c copy` directly from the
   provider's panorama (the address comes from the read-only access via vereinsfunk; cookie and token are never
   stored or output, see the project notes). The sections are stored under `data/raw/veo/DATUM/scenes/`.
3. **Own scoring** per section: person detection in every frame and own ball search (`veo_detect.py`,
   `veo_ball.py`). Individual values: ball share, ball carrier's player height in pixels, ball size, participants, contacts,
   duels. The total score is a simple weighted sum; the individual values are shown next to it.
4. **Output**: `data/work/DATUM/scenes/ranking.json` with ranking and still frames, plus a small text list.

New: `tools/scene_finder.py` (preselection, scoring, ranking), tests in `tests/test_scene_finder.py`.

### Stage 2 - Reference for ball contacts (US2)

- Extension of the review tool (`tools/review_server.py`, `web/review/`) by a **ball mode**: frame by frame forwards and
  backwards, ball path and boxes shown, set a contact by clicking a box and body part, pass, shot, loss,
  gain; "Ball nicht erkennbar" (ball not recognisable).
- Storage in `tools/ball_reference.py` (file format like the reference from feature 003: without images, without names; player as a
  track anchor, so that the markings survive a new evaluation).
- Suggestions from the ball path: kinks of the path and changes of pace (see stage 3, same code).

### Stage 3 - Ball and ball carrying (US3)

- `tools/ball_physics.py`: flight as a parabola (position, velocity, height, gravity), fitted to the rays through the
  ball pixels; rolling with friction; bouncing with loss. The throw parabola yields the height that is missing today
  (ball assumed on the ground). A flight needs about ten frames for the height to be determined; otherwise it stays unknown.
- `tools/ball_events.py`: contacts, passes, shots from kinks of the ball path, changes of pace and direction and the proximity of the
  feet (ankles from the joint points). Output with time, player, body part and confidence.
- `tools/ball_motion.py`: assembles the ball path between the events from physics; at a contact the foot hits the
  ball; sections without a detected ball carry the flag "inferred". The scene output (`scene_output.py`) takes
  this path and flag into `meta.json`, the viewer colours inferred sections.
- `tools/ball_eval.py`: measures against the reference: time error, found and invented contacts, correct player and
  body part, height error for lofted balls.
- The existing pulling of the ball to the nearest foot (`own_scene.attach_ball`) is dropped as soon as contacts are detected.

### Stage 4 - Textures from the closest frames (US4)

- For the players of the chosen scenes: fetch frames from the sections and, where necessary, further sections in which the
  player is close to the camera (preselection from the base match, assignment via shirt number and learned appearance from
  feature 002/003). Texture from these frames with the existing method (`veo_looks.py`), but with selection by
  player height in pixels and averaged across scenes. The shirt number is only inserted where the reader reads it
  confidently.
- New: `tools/match_looks.py` (selection and averaging across sections), change in `veo_looks.py` for the frame selection.

### Stage 5 - Movement at the contact (US5)

- Read the leg movement at the contact from the close-ups: joint points in full resolution (crops with the player
  box instead of the whole lens image), fit of the pose frame by frame at the contact (`pose_fit.py`), swing windows
  around contacts and shots without foot planting (`foot_planting.py`).
- Duels and fouls as events (`tools/duel_events.py`): two players under 1 m apart, ball within 2 m, change of pace,
  player on the ground. Bodies must not penetrate each other; pose check as before in `pose_limits.py`.
- Third-party motion templates: check the licence first and record it in `specs/005-best-scenes/research.md`; without a checked licence
  nothing is used.

## Verification

- Ranking: visual check of the best ten scenes, numbers according to SC-001.
- Reference and measurement: time error, shares according to SC-003 for at least three marked scenes; values are reported even
  if they miss the targets.
- Flight height: SC-004 on marked lofted balls.
- Refactoring safety: scenes 705 and 722 and the nine viewer views from feature 004 stay bit-identical or
  pixel-identical under changes unrelated to the ball.
- Tests for every new function in separate files; JS changes to the viewer are compared with views.

## Constitution check

- Own worktree and branch: met.
- Size: new modules stay under 500 lines; `review_server.py` and `review_spots.py` are only extended by small parts,
  the ball mode gets its own files.
- Tests separate from production code: yes.
- Reuse: check the knowledge graph before every new function (`graphify-out/`), especially for ball path
  (`own_scene.py`, `veo_ball.py`), reference format (`reference.py`) and review (`review_spots.py`).
- No credentials, no absolute paths and no images or movement data in the repository.

## Known limits

- One camera, ball about 8 px: contact times are only as precise as the ball path in the image supports. The targets from SC-003
  are not guaranteed; the report states the value reached.
- Veo's data is only preselection; it can overlook good scenes.
- Third-party motion data often has licences that restrict redistribution or commercial use; without a check there is
  none.
