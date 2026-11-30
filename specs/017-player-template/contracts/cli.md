# Contract: command-line tools

All tools run from the repository root; paths are repository-relative.

## `tools/template_build.py` (plain Python; starts Blender)

```
python tools/template_build.py PRESET [--out web/models/player] [--work data/work/template] [--check]
```

- Fetches MPFB (commit pinned in `presets.json.source.mpfb`), the MakeHuman eyes (pinned commit) and the asset pack
  (Nix hash) into `--work`, prepares an isolated Blender profile there and runs
  `nix shell --inputs-from . nixpkgs#blender --command blender -b --python tools/template_blender.py -- ...`.
- Builds in `--work`, checks the file (readable, within the budget) and only then replaces `web/models/player/template-<PRESET>.glb`; a failed
  build leaves the published figure as it was. Writes `web/models/player/presets.json` (the presets file plus the built files; only once the
  default preset is built) and `web/models/player/LICENSE-template.txt` (sources, CC0; `LICENSE.txt` stays the notice of `player.glb`).
- Fingerprint: before Blender starts, the build hashes its inputs (`template_preset.fingerprint`: the preset's entry, `hair`, `face`,
  `boots`, `source`, and the contents of `tools/template_blender.py`, `tools/template_garments.py`, `tools/template_preset.py`) and
  stamps the result into the GLB (`asset.extras.fingerprint`), so a copied figure keeps it.
- The listing in `presets.json` holds only the figures in `--out` whose fingerprint equals that of the current inputs; figures built from
  other inputs, without a fingerprint (built before fingerprints existed) or of a preset no longer defined are left out with a warning
  naming them and `python3 tools/template_build.py <preset>` for each. When the default preset is not current, no `presets.json` is written
  and a previous one is removed (it would list stale figures; the viewer shows the previous figure until the default is rebuilt).
- `--check`: prints size, meshes, bone names, `fingerprint` and `current` (whether it matches the current inputs) of the built figure;
  fails over the budget and when the figure is stale (naming the rebuild command); writes nothing.
- Exit 1 with a clear message if a pinned source cannot be fetched or its hash differs.

## `tools/kit_atlas.py` (dropped)

The kit sheet is mapped onto the garments at run time (`garmentUv`, see plan.md); there is no atlas step.

## `tools/kit_sheet.py --scene ... --figure PRESET` (new option)

- Sets `teams.<team>.figure` in the scene's `meta.json`; unknown preset → exit 1 listing the presets.

## `tools/kit_sheet.py` and the sleeve length

- `sleeves: "long"` in the team's entry of TEAMS.json: the prompt asks for the long-sleeved shirt with the sleeves stretched out to the
  sides (cuff included); without it the prompt is unchanged (short-sleeved shirt). Any other value than `short` or `long` stops with an error.
- `--scene` records it as `looks.kit.teams.<team>.sleeves` (`short` when TEAMS.json does not say); the viewer dresses the team in
  `Garment_shirtLong` for `long`.

## `tools/hair_style.py`

```
python tools/hair_style.py web/data/SCENE AI_DIR
```

- Writes `looks.hair.<player>` for every player with image-AI views; players without views get `source: default` and a
  reason. No paid calls.

## `tools/face_atlas.py` (stage 2)

```
python tools/face_atlas.py web/data/SCENE AI_DIR [--player ID]
```

- Writes `faces/<player>.png` and `looks.face.<player>`; never changes the AI image's colours.
