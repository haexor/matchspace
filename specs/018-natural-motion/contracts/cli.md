# CLI contracts: Natural motion

## `tools/motion_report.py`

```text
.venv/bin/python tools/motion_report.py SCENE [--previous] [--json] [--candidates N]
```

- SCENE: `web/data/<scene>`; needs `motion/raw.npz` (written by the pose step); without it: exit 1 "no raw readings; rebuild the
  motion with tools/motion_update.py".
- Prints per player and body part `kept`, `correlation`, `jitter`; the scene means; the N largest feint candidates (default 10) with
  video time. Writes `motion/report.json` ([data-model.md](../data-model.md)).
- `--previous`: also measures `motion.previous/` and prints both side by side (before → after).
- Deterministic: the same input gives byte-identical `report.json`.

## `tools/motion_update.py`

```text
.venv/bin/python tools/motion_update.py SCENE -- <arguments of tools/veo_scene.py for the run the scene came from>
.venv/bin/python tools/motion_update.py SCENE --drop-previous
```

- Runs the scene pipeline into a temporary folder, checks that entity ids, order and frame count match SCENE (otherwise exit 1 naming the
  difference), moves SCENE's `poses/` and `tracks.bin` into `motion.previous/` if it does not exist yet (the first previous motion is
  kept across repeated updates), copies the new ones in, writes `motion/raw.npz`, updates `meta.poses` and `meta.motion`. Nothing else in
  the scene changes (looks, faces, kit, events).
- Prints the time of the pose step (SC-007).
- `--drop-previous`: removes `motion.previous/` and `meta.motion.previous` (after acceptance).

## `tools/check_motion.py` (additions)

- New rules: `Pelvis tilt` (pelvis line against the trunk beyond ±20°), `Spine bend` (between pelvis and chest frame beyond the human
  range), `Clavicle` (lift outside 0-30°). Existing output format; the totals include the new rules.

## `tools/viewer_shot.py` (addition)

```text
python tools/viewer_shot.py SCENE OUT.mp4 --page compare --query "player=own-6&from=3.2&to=4.4&speed=0.25" --clip
```

- `--clip`: steps the comparison page frame by frame through the range (page hook, [viewer.md](viewer.md)) and encodes an MP4 with ffmpeg
  at 25 fps of playback time × speed; prints the path. Output belongs under `data/work/` (footage of minors).
