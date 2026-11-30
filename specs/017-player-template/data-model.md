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
| `Garment_shirt`, `Garment_shirtLong`, `Garment_baseLayer`, `Garment_shorts`, `Garment_socks`, `Garment_boots`, `Garment_gloves` | garment shells with hems; the viewer maps the kit sheet onto them at run time |

- `Garment_shirt` has short sleeves (ending halfway along the upper arm), `Garment_shirtLong` is the same shirt (same collar, hem and
  hanging profile, same kit-sheet mapping) with the sleeve down to 4 mm before the wrist joint, where a 3 cm cuff lies on the wrist.
  A figure wears one of the two (see the kit sheet's `sleeves` below). `Garment_baseLayer` stays an optional undershirt of its own,
  coloured per player; under long sleeves it is not shown (it would lie entirely under them).
| materials | skin (colour, normal, roughness), hair (colour with alpha, normal), eyes, garment (atlas placeholder) |

Size limit: the GLB of one preset (with its textures) stays below 15 MB (FR-008); `template_build.py` refuses to publish a larger one.

Fingerprint: `asset.extras.fingerprint` of the GLB is the sha256 (hex) of the build inputs (`tools/template_preset.py` `fingerprint`):
the preset's entry, `hair`, `face`, `boots`, `source` and the contents of `template_blender.py`, `template_garments.py` and
`template_preset.py`. A figure without it was built before fingerprints existed and counts as stale.

## Listing of the built figures (`web/models/player/presets.json`, local)

The presets file plus `built`:

```json
"built": { "youth-14-male": { "file": "template-youth-14-male.glb", "bytes": 7152360, "fingerprint": "<sha256 hex>" } }
```

- Only figures whose fingerprint equals that of the current inputs are listed; the file exists only while the default preset is current.
  The viewer reads `default` and `built.<preset>.file` (`web/app/lib/scene/presets.ts`).

## Team kit sheet (`web/data/<scene>/kit/<team>.png`, local)

- Imported by `tools/kit_sheet.py --scene`; registered in `meta.json` as `looks.kit.teams.<team> = { file, size, boxes, shape, sleeves }`. The viewer
  maps the sheet onto the garments at run time (no atlas, `tools/kit_atlas.py` was dropped).
- `sleeves`: `"short"` or `"long"`, the sleeve length of the team's shirt. It comes from the team's facts (`sleeves` in the TEAMS.json of
  `tools/kit_sheet.py`, default short), which also make the image AI draw the long-sleeved shirt with its sleeves stretched out sideways.
  The sheet's shape is not used to guess it (hanging long sleeves make the torso unreadable there). Missing (sheets imported before the
  flag) or any other value means short. With `long` the viewer shows `Garment_shirtLong` with the sheet's sleeve stretched from the
  shoulder to the cuff (`web/app/lib/scene/sleeves.ts`, `template.js`); a figure built before `Garment_shirtLong` existed keeps the short
  shirt. Plain outfits without a sheet (goalkeeper, referee, team without a sheet) wear short sleeves.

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
{ "file": "faces/<player>.png", "version": "3f9a0c1d2e4b", "rect": [u0, v0, u1, v1], "skin": [r, g, b], "landmarks": 478,
  "source": "ai-front", "reason": null }
```

- Written by `tools/face_atlas.py`; without a detectable face: `file` null, `reason` says why.
- `rect` is the image's place in the template's skin texture (texture coordinates), `skin` the face's skin colour (RGB 0..255).
- `version` is the first 12 hex digits of the SHA-256 of the PNG. The image is rewritten at the same path and its `rect` may change, so
  the viewer loads `file?v=<version>`: an unchanged image keeps its cache entry, a changed one gets a new one. Without `version` (scenes
  written before it existed) the viewer loads `file` as it is.

## State of the squad page (URL)

`/squad?match=<scene>&turn=1&side=front|back&figure=template|legacy&fx=1`
