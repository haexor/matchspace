# Contract: `tools/body_collision.py`

```text
python tools/body_collision.py SCENE_DIR [--measure] [--players ID,ID,…] [--json FILE] [--dry-run]
```

| Option | Meaning |
|---|---|
| `SCENE_DIR` | a built scene in the viewer format (`meta.json`, pose chunks) |
| `--measure` | only measure (contract self-collision); nothing is written to the scene |
| `--players` | only these players (the girth step passes the players whose figure it changed) |
| `--json FILE` | also write the measure or the correction report to FILE |
| `--dry-run` | correct and report, but write nothing |

**Behaviour**:

- Finds each player's preset as the viewer does: `entities[].figure`, otherwise the team's preset. Then it loads the preset's body model
  from `web/models/player/presets.json`.
- Corrects each player's poses (research R4–R6): only the frames in windows with an overlap; the pelvis and the path stay.
- Writes the pose chunks back atomically and `meta.bodyCollision` (correction report).
- Prints before and after per pair, the joint and frame changes, foot slip, what is left and the time.
- Running it twice changes nothing more the second time: the poses have no overlap left to correct.

**Exit status**:

| Status | When |
|---|---|
| 0 | the scene was corrected or measured; overlaps that could not be removed are reported, not an error |
| 1 | the scene is not readable, or no preset of its players has a body model (the templates must be rebuilt; the message names `tools/template_build.py`) |
| 2 | wrong arguments |

**Callers**:

- `tools/veo_scene.py` and `tools/motion_update.py`, at the end of the build (in place of `pose_selfcontact` in the pose chain);
- `tools/body_girth.py`, with `--players`, for the players whose figure it changed.
