# Research: Player Template Figure and Squad Page

All findings were checked on 2026-11-29 on the owner's machine (Blender from nixpkgs, headless).

## R1: Source of the template body

- **Decision**: MPFB 2.0.18 (MakeHuman plugin for Blender) at commit `d0a32e57a7f915cb2f2b95410e2117648c7bbb7e`
  (tag `v2.0.18`, github.com/makehumancommunity/mpfb2), run headless in Blender 5.2.3 from the project's pinned
  nixpkgs (`nix shell --inputs-from . nixpkgs#blender`).
- **Rationale**: A spike built a 14-year-old boy (macro `age` 0.254, `gender` 1.0), with the `game_engine` rig, the
  `young_caucasian_male` skin, eyebrows, eyelashes and the `short02` hair, and exported it as GLB in under a minute.
  The body has 13 380 vertices in quads; ears, jaw and hairline are smooth in close-ups (rendered with Cycles). MPFB
  installs into an isolated Blender profile (`BLENDER_USER_RESOURCES`), so the owner's Blender settings stay untouched.
- **Alternatives considered**: MakeHuman 1.3.0 itself (marked broken in nixpkgs, Qt GUI); Blender Studio Human Base
  Meshes (no rig, no skin, no hair); keeping Quaternius (the owner chose MakeHuman/MPFB).

## R2: Licence and supply of the assets

- **Decision**: Code of MPFB is GPL and is only run at build time; it does not enter the repository or the viewer. The
  data (base mesh, targets, rigs, skins, hair, eyebrows, eyelashes, eyes) is CC0 (`LICENSE.ASSETS.md` of MPFB and
  MakeHuman, `LICENSE.txt` of the asset pack). The exported GLB is CC0; like `player.glb` today it is built locally into the git-ignored `web/models/` with one documented command.
- **Supply**:
  - Base mesh, targets, rigs: inside MPFB (`src/mpfb/data`, 74 MB).
  - Eyes (`low-poly`, `high-poly`, brown material): MakeHuman source at commit
    `1f508f6083b2f823dab15de924b3bde72e08d77c` (tag `v1.3.0`), `makehuman/data/eyes`.
  - Skins, hair, eyebrows, eyelashes: the MakeHuman asset pack `v1.3.0`. Its GitHub repository and the asset-pack site
    are offline (HTTP 404 on 2026-11-29); the archive is still served by the Nix binary cache as the fixed-output
    `makehuman-assets-source` with hash `sha256-Jd2A0PAHVdFMnDLq4Mu5wsK/E6A4QpKjUyv66ix1Gbo=` (279 MB). The build
    fetches it by that hash.
- **Risk**: if the cache ever drops the archive, a fresh checkout cannot rebuild the template; the build keeps a copy of
  the used asset subset under `data/work/template/` so that existing machines can rebuild.
  The build tool reports the missing hash clearly instead of failing obscurely.

## R3: Skeleton compatibility

- **Decision**: Keep the pose chain unchanged. The `game_engine` rig has the bones the viewer drives (`pelvis`,
  `spine_01..03`, `neck_01`, `clavicle_*`, `upperarm_*`, `lowerarm_*`, `hand_*`, fingers `*_01..03_*`, `thigh_*`,
  `calf_*`, `foot_*`, `ball_*`); only the head is called `head` instead of `Head`. The build renames it to `Head`.
- MakeHuman's rest pose is an A-pose; the build poses the arms horizontally and applies that as the rest pose, so the
  template rests in the T-pose like the current model (the viewer and the garment layout assume it).

## R4: Skin surface maps

- **Finding**: The asset pack only has diffuse textures (2048 px, e.g. `young_lightskinned_male_diffuse.png`), no
  normal or roughness map.
- **Decision**: The build generates them: a normal map from the high-pass of the diffuse luminance plus a tiled,
  procedurally generated pore pattern (own work, CC0), and a roughness map from UV regions (lips, eye area slightly
  glossier, rest matte). The spike showed a light patch on the forehead of the diffuse texture; the build checks the
  three young male diffuse variants and takes the cleanest one (judged on the squad page).

## R5: Garments with clean hems

- **Decision**: Garments are generated in the same Blender build from the fitted body of the preset, so every preset
  gets fitting garments without hand modelling: the covered faces of the body are duplicated and offset, each hem is cut
  with a plane perpendicular to the limb bone (bisect), which gives an exact, round edge independent of the body's
  triangles; a solidify with rim gives fabric thickness and a subdivision level smooths the shell. UVs are laid out by
  the build into one fixed atlas (see data-model). The body faces under the garments are marked per vertex
  (`cover` bit mask) so the viewer can hide them.
- **Alternatives considered**: MakeHuman clothes (`male_casualsuit*`, not football kit, would need re-texturing and
  still be hand-shaped); hand-modelled garment `.mhclo` proxies (fits any preset too, but each hem would be modelled by
  hand); cutting in the viewer as today (the cause of the jagged hems).

## R6: Kit sheet into the atlas

- **Decision**: The team kit sheet (rectangles `boxes` and `shape` from `tools/kit_sheet.py`) is warped once per team
  into the garment atlas by a Python tool (piecewise affine per region: shirt front, back, both sleeves, shorts front and
  back, socks). The viewer only prints the number at a fixed atlas position. This replaces the run-time UV mapping in
  `garments.js` for the template figure.

## R7: Hair style per player

- **Decision**: Measure from the player's image-AI views (`tools/looks_ai.py` output): the views have a plain
  background, and skin and hair colours are known per player, so the hair area is segmented by colour distance to the
  player's hair colour inside the head box; hair length = lowest hair row below the ear line relative to head height
  (back view first, side views second). Thresholds map to `short` (`short02`), `medium` (`short03`; `short04` was tried first: slicked back, unlike the views) and `long`
  (`long01`); final style choice per class is made by rendering on the squad page.
- **Alternatives considered**: a face-parsing model (new dependency for a three-class decision); manual choice (rejected
  by the owner).

## R8: Face stage 2 (image-AI face on the template)

- **Decision**: Facial landmarks with MediaPipe Face Landmarker (Apache-2.0, model file pinned by hash) on the image-AI
  front view and on a front rendering of the template whose pixels are mapped to skin-atlas UVs; a piecewise affine warp
  (triangulation of the landmarks) moves the AI face into the face region of the atlas; a feathered mask limits it to
  the face. The AI image itself is not changed in colour or averaged; the template skin is tinted to the player's tone so
  the border matches. The result is a per-player face texture that stays local (git-ignored scene data).
- New dependency `mediapipe` only for this story; added to the Python environment when US5 starts.

## R9: Rendering improvements

- **Decision**: three.js r170 addons: `EffectComposer` with `RenderPass`, `GTAOPass` (ambient occlusion), `SMAAPass`
  (anti-aliasing) and `OutputPass`; skin as `MeshPhysicalMaterial` with the generated normal and roughness maps and
  `sheen` for the soft rim of skin; fabric with a tiled knit normal map and `sheen`. URL switch `fx=0` renders as today.
- **Performance**: 20 figures with GTAO at half resolution are expected to stay above 30 fps on the RTX A2000; measured
  with the frame time of the viewer in the demo scene (SC-006). If not, GTAO resolution drops first.

## R10: Squad page rendering

- **Decision**: One renderer and one scene for all figures (not one canvas per figure): figures in rows per team, an
  orbit camera, picking by ray cast. Reuses `useSceneAssets` and the figure factory, so it shows whichever figure the
  `figure` switch selects.

## R11: Tooling

- Blender comes from the flake's pinned nixpkgs via `nix shell --inputs-from . nixpkgs#blender` (the devShell package
  list is generated from shared atoms; adding Blender there would change a shared file).
- The isolated Blender profile and fetched sources live under `data/work/template/` (git-ignored).
