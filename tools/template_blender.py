"""Builds one template figure in Blender with MPFB (run by tools/template_build.py, not directly).

    blender -b --python tools/template_blender.py -- SPEC.json

SPEC: name, macros (MakeHuman macro values), skin (.mhmat), hair {style: .mhclo}, face {eyes, eyebrows, eyelashes: .mhclo}, output (.glb),
tools (folder of this script), standardFaces {name: {target: weight}} (morph targets face_<name> of the body, tools/template_faces.py;
their head shapes go to OUTPUT.faces.json). Steps: MakeHuman body from the macros, skin, game-engine rig, eyes, eyebrows, eyelashes, the hair styles;
arms horizontal and that pose made the rest pose (T-pose, as the viewer expects); export copy with the helper geometry removed; head bone
renamed to `Head`; garments (tools/template_garments.py, the boots tools/template_boots.py); GLB export.
"""
import importlib
import json
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

HAIR_TEXTURE = 1024
SPEC = json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text())
sys.path.insert(0, SPEC["tools"])
import template_body  # noqa: E402
import template_boots  # noqa: E402
import template_faces  # noqa: E402
import template_garments  # noqa: E402
import template_skin  # noqa: E402


def service(module, name):
    """A class of the MPFB extension (its package path depends on where Blender installed it)."""
    for loaded in list(sys.modules):
        if loaded.endswith(module):
            return getattr(importlib.import_module(loaded), name)
    raise RuntimeError(f"MPFB module {module} not loaded")


HumanService = service("mpfb.services.humanservice", "HumanService")
AssetService = service("mpfb.services.assetservice", "AssetService")
ExportService = service("mpfb.services.exportservice", "ExportService")
ObjectService = service("mpfb.services.objectservice", "ObjectService")
TargetService = service("mpfb.services.targetservice", "TargetService")
RigService = service("mpfb.services.rigservice", "RigService")


def asset(file, folder):
    path = AssetService.find_asset_absolute_path(file, asset_subdir=folder)
    if path is None:
        raise RuntimeError(f"asset {folder}/{file} not found")
    return path


def t_pose(rig):
    """Upper arm, forearm and hand point straight sideways (from the A-pose of MakeHuman)."""
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="POSE")
    for side in ("l", "r"):
        sign = 1.0 if rig.pose.bones[f"upperarm_{side}"].head.x > 0 else -1.0
        for bone in ("upperarm", "lowerarm", "hand"):
            bpy.context.view_layer.update()
            pb = rig.pose.bones[f"{bone}_{side}"]
            turn = (pb.tail - pb.head).normalized().rotation_difference(Vector((sign, 0.0, 0.0)))
            pb.matrix = Matrix.Translation(pb.head) @ turn.to_matrix().to_4x4() @ Matrix.Translation(-pb.head) @ pb.matrix
    bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode="OBJECT")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    macro = TargetService.get_default_macro_info_dict()
    macro.update(SPEC["macros"])
    macro["race"] = {"african": 0.0, "asian": 0.0, "caucasian": 1.0}     # skin colour comes per player in the viewer; this only shapes the face
    human = HumanService.create_human(macro_detail_dict=macro)
    HumanService.set_character_skin(asset(SPEC["skin"], "skins"), human, skin_type="GAMEENGINE")
    HumanService.add_builtin_rig(human, "game_engine")
    for kind, folder, asset_type in (("eyes", "eyes", "Eyes"), ("eyebrows", "eyebrows", "Eyebrows"), ("eyelashes", "eyelashes", "Eyelashes")):
        HumanService.add_mhclo_asset(asset(SPEC["face"][kind], folder), human, asset_type=asset_type, material_type="GAMEENGINE")
    faces = SPEC.get("standardFaces") or {}
    base, deltas = template_faces.capture(TargetService, human, faces)
    eyes = ObjectService.find_object_of_type_amongst_nearest_relatives(human, "Eyes")
    face_shapes = template_faces.measure(human, eyes, base, deltas)
    print("standard faces:", face_shapes)
    hair_names = {}
    for style, file in SPEC["hair"].items():
        before = set(bpy.data.objects)
        HumanService.add_mhclo_asset(asset(file, "hair"), human, asset_type="Hair", material_type="GAMEENGINE")
        hair_names[next(o for o in bpy.data.objects if o not in before and o.type == "MESH").name] = style
    before = set(bpy.data.objects)       # the shape of a sports shoe (MakeHuman clothes, CC0); its texture is not used: material and studs come from us
    HumanService.add_mhclo_asset(asset(SPEC["boots"], "clothes"), human, asset_type="Clothes", material_type="GAMEENGINE")
    boots_source = next(o for o in bpy.data.objects if o not in before and o.type == "MESH").name
    rig = ObjectService.find_object_of_type_amongst_nearest_relatives(human, "Skeleton")
    t_pose(rig)
    RigService.apply_pose_as_rest_pose(rig)

    root = ExportService.create_character_copy(human, name_suffix="_export")
    body = ObjectService.find_object_of_type_amongst_nearest_relatives(root, "Basemesh")
    for modifier in list(body.modifiers):          # the shoe asset hides the body up the shin (its sock part); the garments are cut from the body first
        if modifier.type == "MASK" and boots_source.split(".")[-1].lower() in (modifier.name + modifier.vertex_group).lower():
            print("removed mask of the shoe asset:", modifier.name, modifier.vertex_group)
            body.modifiers.remove(modifier)
    print("body modifiers:", [(m.type, m.name, getattr(m, "vertex_group", "")) for m in body.modifiers])
    ExportService.bake_modifiers_remove_helpers(body, bake_masks=True, bake_subdiv=False, remove_helpers=True, also_proxy=True)
    root.data.bones["head"].name = "Head"
    children = ObjectService.get_list_of_children(root)
    for obj in children:
        if obj.type != "MESH":
            continue
        if "head" in obj.vertex_groups and "Head" not in obj.vertex_groups:
            obj.vertex_groups["head"].name = "Head"
        kind = ObjectService.get_object_type(obj)
        source = obj.name.removesuffix("_export")
        if obj == body:
            obj.name = "Body"
        elif boots_source in source or source in boots_source:
            obj.name = "Garment_boots"
        elif kind == "Hair":
            style = next((s for n, s in hair_names.items() if n in source or source in n), None)
            obj.name = f"Hair_{style}" if style else obj.name
        elif kind in ("Eyes", "Eyebrows", "Eyelashes"):
            obj.name = kind
    body_model = template_body.build(body, root)        # the body model (feature 026), from the whole body before the garments cut it
    print("body model fit:", {name: (f["within1cm"], f["outward95"], f.get("shrunkAtRest", 0)) for name, f in body_model["fit"].items()})
    Path(SPEC["output"] + ".body.json").write_text(json.dumps(body_model))
    garments = template_garments.build(body, root)
    boots = bpy.data.objects.get("Garment_boots")
    if boots is None:
        raise RuntimeError("the shoe asset did not come through the export copy")
    template_boots.football_boots(boots, root)
    if deltas:
        matched, moved = template_faces.apply(body, base, deltas, human.matrix_world.inverted() @ body.matrix_world)
        print(f"standard faces: {matched} body vertices matched of {moved} moved base vertices")
        if matched < 100:          # the moved base vertices include helper geometry the export removes; the face itself must be found
            raise RuntimeError(f"standard faces: only {matched} of {moved} moved base vertices found on the export body")
    Path(SPEC["output"] + ".faces.json").write_text(json.dumps(face_shapes))
    print("skin maps:", template_skin.add_maps(body.active_material))
    for image in bpy.data.images:                  # hair textures are 2048 px with alpha; 1024 px is plenty for hair cards in the viewer
        if image.size[0] > HAIR_TEXTURE and any(style in image.name for style in ("short", "long", "bob", "braid", "ponytail", "afro")):
            image.scale(HAIR_TEXTURE, HAIR_TEXTURE)

    bpy.ops.object.select_all(action="DESELECT")
    for obj in [root, *ObjectService.get_list_of_children(root), *garments]:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = root
    bpy.ops.export_scene.gltf(filepath=SPEC["output"], use_selection=True, export_format="GLB", export_animations=False,
                              export_image_format="WEBP", export_image_quality=85, export_yup=True,
                              export_vertex_color="ACTIVE", export_morph=True, export_morph_normal=True,
                              export_attributes=True)       # _MAXDIST and _COVERED of the cloth meshes (template_cloth.py)
    print("built", SPEC["output"], sorted(o.name for o in bpy.context.selected_objects))


try:
    main()
except Exception:                                  # Blender ends with status 0 after a failing --python script; the build tool must see the failure
    import traceback
    traceback.print_exc()
    sys.exit(1)
