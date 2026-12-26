# Implementation Plan — Photoreal figures from a panorama scene

**Branch** `034-photoreal-pipeline` · **Date** 2026-12-26 · [Specification](spec.md)

## Summary

Move the local prototype into the package `tools/figures/`, one user story per pull request. Each part is rewritten
into readable modules, gets synthetic tests and is compared with the prototype's files on three local scenes. The page
becomes a Nuxt page that uses the existing stage. Footage, pictures and figures stay under the ignored `data/work/`.

## Technical Context

Python 3.12, NumPy, SciPy and OpenCV in the project environment. Three further environments hold licence-bound models and
run as separate processes: SAM 3D Body (body readings), GVHMR (learned movement) and LHM++ (figures). A step reads and
writes files, so no step imports another environment. One GPU with 8 GB, therefore one GPU step at a time. Tests use
unittest and run without a GPU, models or footage. Web: Nuxt 4 and three.js r187.

## Constitution Check

Checked before research and after design against `.specify/memory/constitution.md` and `.spaex/constitution.md`.

- **I, II** All input comes from the video through the project's own tracking. A number nobody read stays empty.
- **III** A player who is out of sight is filled with movement seen in the scene. The ball keeps the path of the scene where
  no better explanation exists. A scene with a player without a figure counts as incomplete. The page shows it with a notice that names the players.
- **IV** The motion solver limits knees, elbows and neck and keeps every body part above the grass. The check reports the rest.
- **V** `tools/player_spacing.py` leaves out forearms, hands and feet, so grips stay possible. It is used unchanged.
- **VI** Panorama scenes of home matches only. The broadcast path is not moved.
- **VII** The owner extended the principle on 2026-12-26 (version 1.1.0, pull request #123, which is merged before this story): kit colours per team and per goalkeeper and the brightness of
  the hair may follow the video. `colours.py` changes nothing else. The prototype also repainted the pictures of goalkeepers who wore
  the shirt of the field players. That is left out: such a player needs new pictures, for which `who.py` already asks with the right kit.
- **VIII** English code, switches and files. The prototype's page with German text is not moved. Story 5 builds a Nuxt page
  with haex-ui and i18n.
- **IX** Pictures come from the existing `tools/photo_ai.py`, started by a person.
- **X** Ground, surroundings, rail and light measured from the video are separate, switchable parts of the page.
- **spaex** Worktree, one pull request per story, separate test files, files below 500 lines, no local paths, no footage.

## UI Building Blocks

Only story 5 has an interface.

- **Reused as it is**: `StageLayout`, `StageBar`, `TransportBar`, `SceneInfo`, `OpenAnyway` for an incomplete scene,
  `ShadcnSwitch` for the switchable parts, the pitch navigation of pull request 117 once it is merged.
- **Extended**: none.
- **New**: none. The page `photoreal` is a composition of the blocks above. The figure layer lives in
  `web/app/lib/scene/splat/`.

## Reuse

Queried in the code graph and in the text on 2026-12-26.

### Reused as it is

- `tools/track_file.py` `read_tracks`, `tools/scene_util.py` `segments` and `runs`, `tools/atomic_write.py`
- `tools/veo_camera.py` `load`, `project`, `rays`, `to_ground`
- `tools/keeper_role.py` for goalkeepers and their kit. The prototype's own version is dropped.
- `tools/player_spacing.py` `count` and `separate`, `tools/photo_ai.py`, `tools/veo_backdrop.py` `goal_patch`

### Extended

- `tools/video_io.py:19` `write_video` also takes a generator, so a long video never lies in memory as a whole. Its one caller, `tools/broadcast_camera.py:210`, stays as it is.

### New

- `tools/figures/`: the modules below. Candidates that do not fit: `tools/photo_candidates.py` cuts from the distorted
  panorama with the pose of the scene, not from the player's own view. `tools/identity_link.py` and
  `tools/jersey_identity.py` link pieces inside one recording by time and place, which two scenes do not share.
  `tools/own_scene.py:189` joins tracks at the same place while the tracking runs, not in a finished scene.
  `tools/ball_physics.py` fits one throw whose moments are known. Here the moments and the finds are what is searched.

## Project Structure

```text
tools/figures/
  build.py          order of the steps, skips finished ones, notes failures
  scene_file.py     reads and checks the scene file, paths and players of a scene
  join_tracks.py  player_views.py  read_bodies.py  observations.py       story 1
  traits.py  recognise.py  best_views.py  who.py                         story 2
  learned_motion.py  motion_rules.py  solve_motion.py  fill_motion.py
  spacing.py  check.py                                                   story 3, movement
  ball_rays.py  ball_flight.py  ball_ground.py  ball_path.py             story 3, ball
  cut_out.py  photo_pose.py  colours.py  avatar.py  fit_figure.py  export_figure.py  story 4
  page_scene.py  surroundings.py  ground_picture.py  ball_look.py                         story 5
web/app/pages/photoreal.vue  web/app/lib/scene/splat/                    story 5
tests/test_figures_*.py
docs/photoreal-models.md      models, versions, licences, setup
```

## Delivery

One pull request per line, each on the one before: specification and story 1, story 2, movement, ball, figure, page. After
each part the three local scenes are built with it and compared with the prototype (FR-006).
