# Evaluation record: mhr-glb-export

## Candidate

- Source: https://github.com/facebookresearch/MHR (Momentum Human Rig), exporter `tools/mhr_export/export_gltf.py`
- Pinned version: repository commit `eaa6b64da221e15cded4d0141bd85870beb5969d` (2026-12-03); PyPI `mhr==1.2.2`;
  `pymomentum-core==0.1.115.post0`; `torch==2.15.0+cpu`; `trimesh==5.2.4`; `pygltflib==1.16.5`
- Checkpoint: the release assets of the repository (`mhr-download-assets`, `assets.zip`, 4.5 GB unpacked, not gated: public GitHub
  release download, no login or terms to accept). Used: `assets/lod1.fbx` (sha256 starts `d66fbca815bcde65`),
  `assets/compact_v6_1.model` (sha256 starts `9b4e48e6216296c0`); `assets.zip` sha256 starts `e4f4f205cd87c0fa`.
- Environment: `data/work/eval/mhr-glb-export/venv` (Python 3.12, `uv venv --python 3.12`; the PyMomentum wheels exist for Python
  3.12 and 3.13 only, so the 3.14 of the project cannot run the exporter), assets in `data/work/eval/mhr-glb-export/assets`, clone in
  `src/`. CPU only (`CUDA_VISIBLE_DEVICES` empty, CPU torch build).
- Scripts used (git-ignored): `data/work/eval/mhr-glb-export/inspect_glb.py`, `load_check.mjs`

## Question

Own component: the own GLB export of the figure. Deciding measure: export one MHR body with the candidate exporter and diff against the
own export: joint names, skinning, size, loading in the viewer. Threshold class S: same outputs within the tolerance of the measure and
fewer own lines or special cases removed; otherwise keep own.

What the own export is: `tools/template_blender.py` (lines 143-146) calls Blender's glTF exporter, `bpy.ops.export_scene.gltf(...)`, once, on
the MPFB figure built by `tools/template_build.py`. The own export code is that one call with 8 options (4 lines); everything else in the
template build is body, garment and rig construction, not export.

## Method

1. Export of the mean shape in the rest pose, level of detail 1, the layout the repository documents:
   `MHR_ASSETS_DEST=data/work/eval/mhr-glb-export venv/bin/python src/tools/mhr_export/export_gltf.py --output mhr_mean_lod1.glb --lod 1`
   (CPU, a few seconds). Result `data/work/eval/mhr-glb-export/mhr_mean_lod1.glb`.
2. Structure of the result read with `pygltflib` and `trimesh` (`inspect_glb.py`): nodes, skin joints, vertex count, skin weights, morph
   targets, materials, extensions, bounding box; the same on the own figure `web/models/player/template-youth-14-male.glb` (main checkout,
   read only).
3. Loading with the viewer's loader: `load_check.mjs` parses the GLB with the three.js `GLTFLoader` of `web/node_modules/three` (read only,
   Node from the repository's development shell) and looks up the 22 bone names that `web/app/lib/scene/pose-driver.ts` (`BONE`) needs.
   The viewer itself (`tools/viewer_shot.py`) was not started: it needs a scene and the GPU is not to be used, and the bone lookup
   decides the question before any rendering.

## Results

| Measure | Own (`template-youth-14-male.glb`) | MHR export (LOD 1, mean shape) |
|---|---|---|
| File size | 8.39 MB (budget 15 MB in `presets.json`) | 28.03 MB |
| Generator | Blender glTF I/O 5.2.41 | pygltflib 1.16.5, extension `FB_momentum` (not required) |
| Nodes / meshes / skins | 71 / 17 / 1 | 206 / 1 / 1 |
| Body mesh vertices, triangles | 10,225 (all meshes with garments, hair, eyes, boots: 120,684 vertices) | 18,439, 36,874 (body only) |
| Materials, textures, UV coordinates | 14 materials, 9 WebP textures, UVs | none, none, no `TEXCOORD_0` (positions, normals, vertex colour only) |
| Skin joints | 53 | 127 |
| Joint naming | game-engine style: `pelvis`, `spine_01..03`, `neck_01`, `Head`, `clavicle_l`, `upperarm_l`, `lowerarm_l`, `hand_l`, `thigh_l`, `calf_l`, `foot_l`, `ball_l` and right side | `root`, `c_spine0..3`, `c_neck`, `c_head`, `l_clavicle`, `l_uparm`, `l_lowarm`, `l_wrist`, `l_upleg`, `l_lowleg`, `l_foot`, `l_ball`, plus twist (`*_proc`), finger, face, tooth joints |
| Viewer bone names found | 22 of 22 | 0 of 22 (three.js loader loads it: 1 skinned mesh, 127 bones, 117 morph targets, 1 animation clip; the 22 `BONE` names are all missing) |
| Skin weights | sum 1.0 on all vertices, at most 4 per vertex (body mesh `base.001` mean 1.67 influences) | sum 1.0 on all vertices, at most 4 per vertex, mean 2.78 |
| Morph targets | 6 on the body mesh (the standard faces) | 117 (45 identity, 72 face expression) |
| Rest pose and size | T-pose, body mesh 1.393 m high (from y 0.05 m to 1.443 m; youth, before the viewer's scale k), arm span 1.43 m | T-pose, height 1.726 m (adult mean shape), arm span 1.306 m, metres, Y up |
| Pose correctives | not applicable (own rig) | not exported (documented: exported mesh equals `apply_correctives=False`, 1-4 mm mean and up to 1-5 cm near bent joints) |

Only the 22 driven bones matter to the viewer; MHR has an equivalent for each of them under another name (root, `c_spine0..3`
(four against our three), `c_neck`, `c_head`, `l_clavicle`, `l_uparm`, `l_lowarm`, `l_wrist`, `l_upleg`, `l_lowleg`, `l_foot`, `l_ball`),
so a name table could in principle be written, but the rest-pose frames of the bones differ (`pose-driver.ts` derives the bone frames
and limb directions from the template's own rest pose) and the figure has no UVs, materials or garments, so the look pipeline
(`avatar-look.js`, kit, face atlas) would still need the whole figure built on top of it.

Noise statement: all numbers are deterministic readings of one export; there is no sampling and no run-to-run variation.

## Migration cost

- The exporter does not replace any own export code: the own export is one Blender call (4 lines) that exports the MPFB figure the template
  build creates. The MHR exporter exports an MHR body, which only matters if MHR became the body model of the project (it is a different
  skeleton, different mesh, different parameter space and needs a PyMomentum build that exists for Python 3.12 and 3.13 only). That would
  be a replacement of `tools/template_build.py`, `tools/template_blender.py`, `tools/template_body.py`, `tools/pose_*`, `web/app/lib/scene/pose-driver.ts`
  and the body model of feature 026, which is outside what this record evaluates.
- Dependencies that adopting only the exporter would add: `mhr`, `pymomentum-core`, `torch` (CPU wheel), their requirements; installed size
  of the candidate environment 959 MB, plus 4.5 GB of assets (corrective-network weights for every LOD; LOD 1 alone 664 MB of
  corrective blendshapes and 7.9 MB of rig) for a file of 28 MB.

## Decision

KEEP OWN: the MHR exporter exports MHR bodies, not our figure, so it replaces none of the own export (a single 4-line Blender call); its
output has none of what the viewer needs from a figure (0 of the 22 bone names, no UVs, materials or garments) and is 28 MB against the
8.4 MB figure. Under class S there are no fewer own lines and no special case removed. Noted for later: MHR runs and exports on CPU in
seconds, weights are public and under Apache-2.0, so MHR stays a candidate as a body model, which is a different question.

## Licence

Code: Apache-2.0 (`LICENSE` of the repository at the pinned commit). Model assets: the release archive contains `assets/LICENSE.txt`, which is
also the Apache License 2.0 (read in the unpacked archive); no separate weights licence or terms acceptance was found for the downloaded
files. Nothing forbids our intended use; no cost or action. (The assets are downloaded from a public GitHub release, not gated.)
