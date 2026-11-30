# Data Model: Player Template Figure and Squad Page

## Body preset (`tools/template_presets.json`, committed; copied with the build result to `web/models/player/presets.json`)

```json
{
  "default": "youth-14-male",
  "presets": {
    "youth-14-male": { "age": 14, "sex": "male", "file": "template-youth-14-male.glb" },
    "adult-male":    { "age": 30, "sex": "male", "file": "template-adult-male.glb" },
    "adult-female":  { "age": 25, "sex": "female", "file": "template-adult-female.glb" }
  },
  "atlas": { "size": [2048, 2048], "regions": { "shirtFront": [x, y, w, h], "...": [] }, "number": [x, y, w, h] },
  "hair": { "short": "short02", "medium": "short03", "long": "long01" },
  "source": { "mpfb": "<sha>", "makehuman": "<sha>", "assets": "<nix hash>" }
}
```

- `age` in years (1 to 90), `sex` `male` or `female`; the build maps them to MakeHuman macros.
- `atlas.regions` is the fixed garment atlas layout written by the build and read by the kit transfer and the viewer.
- Validation: every `file` exists; `default` names a preset; regions do not overlap and lie inside `size`.

## Template GLB (`web/models/player/template-<preset>.glb`, CC0, built locally like `player.glb`: `web/models/` is git-ignored)

| Node / mesh | Content |
|---|---|
| armature | `game_engine` rig, `head` renamed to `Head`, rest pose = T-pose |
| `Body` | skin; vertex attribute `cover` (bit mask: 1 shirt torso, 2 short sleeve, 4 long sleeve, 8 shorts, 16 socks, 32 boots, 64 gloves) |
| `Eyes`, `Eyebrows`, `Eyelashes` | face parts |
| `Hair_short`, `Hair_medium`, `Hair_long` | hair styles, one shown per player |
| `Garment_shirt`, `Garment_sleeveShort`, `Garment_baseLayer`, `Garment_shorts`, `Garment_socks`, `Garment_boots`, `Garment_gloves` | garment shells with hems, UVs in the atlas |
| materials | skin (colour, normal, roughness), hair (colour with alpha, normal), eyes, garment (atlas placeholder) |

Size limit: the GLB of one preset (with its textures) stays below 15 MB (FR-008); `template_build.py` refuses to publish a larger one.

## Team kit sheet (`web/data/<scene>/kit/<team>.png`, local)

- Imported by `tools/kit_sheet.py --scene`; registered in `meta.json` as `looks.kit.teams.<team> = { file, size, boxes, shape }`. The viewer
  maps the sheet onto the garments at run time (no atlas, `tools/kit_atlas.py` was dropped).

## Figure preset per team (`meta.json`, local)

- `teams.<team>.figure = "<preset id>"` (optional). Missing → `presets.json.default`. Set by the operator with
  `tools/kit_sheet.py --scene ... --figure PRESET` (new option) for the team of that sheet; the referee uses
  `adult-male` unless `teams.referee.figure` says otherwise.

## Player adaptation (`meta.json`, local)

Existing (unchanged): `looks.skin.<player>` (RGB), `looks.kit.players.<player>` (`baseLayer`, `gloves`, `boots`),
entity `number`, joint positions from the poses (height and build, `tools/body_build.py`).

New: `looks.hair.<player>`:

```json
{ "style": "short|medium|long", "length": 0.42, "colour": [r, g, b], "source": "ai-back|ai-side|default", "reason": null }
```

- `length` is the measured hair length relative to head height; `reason` is set when `source` is `default`.

New (stage 2): `looks.face.<player>`:

```json
{ "file": "faces/<player>.png", "landmarks": 478, "source": "ai-front", "reason": null }
```

- Written by `tools/face_atlas.py`; without a detectable face: `file` null, `reason` says why.

## State of the squad page (URL)

`/squad?match=<scene>&turn=1&side=front|back&figure=template|legacy&fx=1`
