"""Render cached replay surfaces in Blender. All lengths are in pitch metres."""
import argparse
import hashlib
import json
import math
import resource
import subprocess
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Quaternion, Vector


def solid(name, rgb, rough=.75):
    material = bpy.data.materials.new(str(name))
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*rgb, 1)
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Specular IOR Level"].default_value = .25
    return material, shader


def image_node(tree, path):
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(path), check_existing=True)
    tex.extension = "CLIP"
    return tex


def bump(tree, shader, scale, depth, coord=None):
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 2.
    if coord is not None:
        tree.links.new(coord, noise.inputs["Vector"])
    node = tree.nodes.new("ShaderNodeBump")
    node.inputs["Distance"].default_value = depth
    node.inputs["Strength"].default_value = .55
    tree.links.new(noise.outputs["Fac"], node.inputs["Height"])
    tree.links.new(node.outputs["Normal"], shader.inputs["Normal"])


def variation(tree, shader, colour, coord, scale, low, high):
    noise = tree.nodes.new("ShaderNodeTexNoise")
    tree.links.new(coord, noise.inputs["Vector"])
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 1.5
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    for item, x, value in zip(ramp.color_ramp.elements, (.32, .68), (low, high)):
        item.position = x
        item.color = (value, value, value, 1.)
    tree.links.new(noise.outputs["Fac"], ramp.inputs[0])
    tint = tree.nodes.new("ShaderNodeMixRGB")
    tint.blend_type = "MULTIPLY"
    tint.inputs[0].default_value = 1
    if isinstance(colour, bpy.types.NodeSocket):
        tree.links.new(colour, tint.inputs[1])
    else:
        tint.inputs[1].default_value = colour
    tree.links.new(ramp.outputs[0], tint.inputs[2])
    tree.links.new(tint.outputs[0], shader.inputs["Base Color"])


def linear(code, gain=1):
    return np.minimum(.83, (np.array(list(bytes.fromhex(code[1:]))) / 255.) ** 2.2 * gain + .003)


def same_but_motion(a, b):
    """Whether two frame caches differ at most in the subject's motion, so that unchanged frames can be taken over."""
    return {k: v for k, v in a.items() if k != "artifacts"} == {k: v for k, v in b.items() if k != "artifacts"}


def artifact_fingerprint(out, info, motion):
    """Hash the baked data and images that determine the rendered frames; motion None: only what all motions share."""
    files = {}

    def add(name, path):
        files[name] = path

    for figure in info["figures"]:
        index = figure["index"]
        mesh_path = out / f"mesh-{index}.npz"
        add(f"mesh-{index}.npz", mesh_path)
        variant = motion if index == info["subject"] else "original"
        if variant is not None:
            add(f"{variant}-{index}.npy", out / f"{variant}-{index}.npy")
        with np.load(mesh_path) as data:
            for label in data["labels"].tolist():
                if not label.startswith("Garment_"):
                    add(f"{label}.png", out / f"{label}.png")
        if figure["number"]:
            add(f"number-{index}.png", out / f"number-{index}.png")

    assets = out / info["assets"]
    pitch = info["pitch"]
    scene_images = [pitch["texture"]["file"]]
    scene_images.extend(wall["file"] for wall in pitch["backdrop"]["walls"])
    for name in scene_images:
        add(f"scene/{name}", assets / name)

    digest = hashlib.sha256()
    for name, path in sorted(files.items()):
        digest.update(name.encode())
        digest.update(b"\0")
        with path.open("rb") as stream:
            digest.update(hashlib.file_digest(stream, "sha256").digest())
    return digest.hexdigest()


def costume(out, figure, name, detail):
    part = name.removeprefix("Garment_")
    if part == "shirtLong":
        part = "shirt"
    kit = figure["kit"]
    tint = linear(kit.get(part) or "#19191c", 1.65)
    if part in ("shorts", "socks") and tint.min() > .15:
        tint = np.array([.67, .72, .79])
    if part == "boots":
        tint = linear(kit[part], 1.3)
        tint = np.maximum(.016, tint + (tint - tint.mean()) * 1.9)
    material, bsdf = solid(name, tint, .43 if part == "boots" else .76)
    tree = material.node_tree
    if name.startswith("Garment_"):
        if part == "shirt" and figure["number"]:
            number = image_node(tree, out / f'number-{figure["index"]}.png')
            mix = tree.nodes.new("ShaderNodeMixRGB")
            mix.inputs[1].default_value = (*tint, 1)
            mix.inputs[2].default_value = (.86, .86, .84, 1)
            tree.links.new(number.outputs[0], mix.inputs[0])
            tree.links.new(mix.outputs[0], bsdf.inputs["Base Color"])
        if detail:
            rest = tree.nodes.new("ShaderNodeAttribute")
            rest.attribute_name = "rest"
            colour = bsdf.inputs["Base Color"]
            variation(tree, bsdf, colour.links[0].from_socket if colour.links else colour.default_value,
                      rest.outputs["Vector"], 105, .87, 1.14)
            bump(tree, bsdf, 110, .0018, rest.outputs["Vector"])
            bsdf.inputs["Sheen Weight"].default_value = .12
    else:
        tex = image_node(tree, out / (name + ".png"))
        tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if name != "Body":
            tree.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
        if name.startswith("Hair_"):
            bsdf.inputs["Base Color"].default_value = (*linear(kit["hair"], .85), 1)
            tree.links.remove(bsdf.inputs["Base Color"].links[0])
        if name == "Body":
            bsdf.inputs["Roughness"].default_value = .56
    return material


def mesh_object(name, points, faces, uv, materials):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points.tolist(), [], faces.tolist())
    for material in materials:
        mesh.materials.append(material)
    tex = mesh.uv_layers.new()
    corners = uv[faces]
    # Do not project shirt numbers over the sides of the arms at a UV discontinuity.
    corners[(corners == -1).any(axis=(1, 2))] = -1
    tex.data.foreach_set("uv", np.ascontiguousarray(corners.ravel(), dtype=np.float32))
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def accents(mesh, data, figure, labels):
    # The source shows a contrasting collar, sleeve edges and a light sole.
    index = data["material"].copy()
    centres = data["position"][data["faces"]].mean(axis=1)
    x, y, z = centres.T
    boots = index == labels.index("Garment_boots")
    white = boots & ((y < .007) | ((y > .049) & (z > .065)))
    red, green, _ = linear(figure["kit"]["shirt"])
    if green > red:
        shirt_labels = ("Garment_shirt", "Garment_shirtLong")
        shirts = [labels.index(name) for name in shirt_labels if name in labels]
        shirt = np.isin(index, shirts)
        white |= shirt & ((np.abs(x) > .248) | ((np.abs(x) < .078) & (y > 1.204)))
    index[white] = len(labels)
    mesh.materials.append(solid("Trim", (.8, .83, .84), .53)[0])
    mesh.polygons.foreach_set("material_index", index)


def player(out, figure, variant, detail):
    index = figure["index"]
    xyz = np.load(out / f"{variant}-{index}.npy", mmap_mode="r")
    with np.load(out / f"mesh-{index}.npz") as data:
        materials = [costume(out, figure, label, detail) for label in data["labels"]]
        mesh = mesh_object(str(index), xyz[0], data["faces"], data["uv"], materials).data
        accents(mesh, data, figure, data["labels"].tolist())
        mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), bool))
        mesh.attributes.new("rest", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", data["position"].ravel())
    return mesh, xyz


def panel(name, corners, material):
    return mesh_object(name, np.array(corners), np.array([[0, 1, 2, 3]]),
                np.array([[0, 0], [1, 0], [1, 1], [0, 1]]), [material])


def railing(near):
    metal, _ = solid("Rail", (.43, .47, .52), .42)
    for x in range(-18, 19, 3):
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=.025, depth=.96, location=(x, near, .48))
        bpy.context.object.data.materials.append(metal)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=.028, depth=36,
                                       location=(0, near, .96), rotation=(0, math.pi/2, 0))
    bpy.context.object.data.materials.append(metal)


def pitch(folder, field, detail, view):
    texture = field["texture"]
    margin = texture["margin"]
    x, y = field["length"]/2, field["width"]/2
    left, right = -x-margin["left"], x+margin["right"]
    near, far = -y-margin["near"], y+margin["far"]
    turf, shader = solid("Artificial turf", (.04, .13, .02), .94)
    tree = turf.node_tree
    tex = image_node(tree, folder / texture["file"])
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 1
    mix.inputs[2].default_value = (1.95, 1.52, 2.3, 1)
    tree.links.new(tex.outputs[0], mix.inputs[1])
    if detail:
        coord = tree.nodes.new("ShaderNodeTexCoord").outputs["Object"]
        bump(tree, shader, 102, .009, coord)
        variation(tree, shader, mix.outputs[0], coord, 80, .38, 1.64)
    else:
        tree.links.new(mix.outputs[0], shader.inputs["Base Color"])
    panel("Ground", [(left, near, 0), (right, near, 0), (right, far, 0), (left, far, 0)], turf)
    stone, _ = solid("Concrete", (.21, .22, .24))
    panel("Apron", [(left, -45, 0), (right, -45, 0), (right, near, 0), (left, near, 0)], stone)
    if view == "recording":
        railing(near - .4)
    if detail:
        tree = stone.node_tree
        brick = tree.nodes.new("ShaderNodeTexBrick")
        brick.inputs["Color1"].default_value = (.31, .315, .34, 1)
        brick.inputs["Color2"].default_value = (.20, .21, .24, 1)
        brick.inputs["Mortar"].default_value = (.09, .09, .08, 1)
        brick.inputs["Mortar Size"].default_value = .005
        brick.inputs["Scale"].default_value = 1.6
        tree.links.new(tree.nodes.new("ShaderNodeTexCoord").outputs["Object"], brick.inputs["Vector"])
        tree.links.new(brick.outputs[0], tree.nodes.get("Principled BSDF").inputs["Base Color"])
    for wall in field["backdrop"]["walls"]:
        a, b = wall["from"], wall["to"]
        z, h = wall["base"], wall["height"] * (1.36 if view == "follow" else 1.)
        backdrop, bsdf = solid(wall["file"], (0, 0, 0))
        tree = backdrop.node_tree
        picture = image_node(tree, folder / wall["file"])
        tree.links.new(picture.outputs[0], bsdf.inputs["Emission Color"])
        tree.links.new(picture.outputs["Alpha"], bsdf.inputs["Alpha"])
        bsdf.inputs["Emission Strength"].default_value = 1.05
        panel(wall["file"], [(*a, z), (*b, z), (*b, z+h), (*a, z+h)], backdrop).visible_shadow = False


def football():
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1)
    ball = bpy.context.object
    centres = [v.co.copy() for v in ball.data.vertices]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.subdivide(number_cuts=18)
    bpy.ops.object.mode_set(mode="OBJECT")
    for v in ball.data.vertices:
        v.co = v.co.normalized() * .11
    ball.data.update()
    ball.data.materials.append(solid("Leather", (.83, .78, .65), .45)[0])
    ball.data.materials.append(solid("Panels", (.016, .025, .04), .44)[0])
    for f in ball.data.polygons:
        f.material_index = int(max(v.dot(f.center.normalized()) for v in centres) > .947)
        f.use_smooth = True
    ball.rotation_mode = "QUATERNION"
    return ball


def setup(opts, info):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.render.use_persistent_data = True
    scene.render.resolution_percentage = 100
    scene.render.resolution_x = opts.width
    scene.render.resolution_y = opts.width * 9 // 16
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 12
    scene.cycles.samples = opts.samples
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = True
    scene.cycles.denoising_quality = "HIGH" if opts.samples > 4 else "FAST"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    scene.cycles.max_bounces = 2 if opts.samples > 4 else 1
    scene.cycles.transparent_max_bounces = 6
    scene.cycles.sample_clamp_indirect = 2
    scene.world = bpy.data.worlds.new("Sky")
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.58, .69, .88, 1)
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    bpy.ops.object.light_add(type="SUN", location=(4, -2, 8))
    key = bpy.context.object
    key.data.energy = opts.sun
    key.data.angle = .32
    key.data.color = (1, .88, .75)
    key.rotation_euler = Vector((-.69, .34, -.86)).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.object.camera_add()
    scene.camera = bpy.context.object
    pitch(opts.out / info["assets"], info["pitch"], opts.detail, opts.view)
    players = [player(opts.out, fig, opts.motion if fig["index"] == info["subject"] else "original", opts.detail)
               for fig in info["figures"]]
    return scene, players, football()


def framing(info, view):
    path = np.array(info["path"])
    ball = np.array(info["ball"])[:, :2]
    # Smooth the optical centre and zoom, never the tracked play.
    delta = np.linalg.norm(path-ball, axis=1)
    weight = np.hanning(25)
    weight /= weight.sum()

    def smooth(values):
        return np.convolve(np.pad(values, 12, mode="edge"), weight, "valid")

    # The long incoming ball approaches the near edge in the following shot.
    share = .36 + .14 * np.clip((delta-2.) / 3., 0, 1)
    focus = path + (ball-path) * (share*np.clip(delta/2., .45, 1))[:, None]
    for x, y, d in zip(smooth(focus[:, 0]), smooth(focus[:, 1]), smooth(delta)):
        if view == "recording":
            yield Vector(info["camera"]), Vector(info["target"]), info["angle"]
        else:
            aim = Vector((x, y, .83))
            direction = Vector((.76, -.65, 0) if view == "side" else (-.43, -.90, 0))
            distance = 8.5 if view == "side" else 6.7 + 1.65 * max(0., d-2.)
            eye = aim + direction * distance
            eye.z = 2.3 if view == "side" else 1.04
            window = max(4.85, 2.45 + 1.2*d)
            angle = math.degrees(2*math.atan(window / (2*(eye-aim).length)))
            yield eye, aim, angle


def render(opts, info):
    start = time.monotonic()
    scene, players, ball = setup(opts, info)
    camera = scene.camera
    prefix = f"{opts.view}-{opts.motion}"
    folder = opts.out / prefix
    folder.mkdir(exist_ok=True)
    config = dict(width=opts.width, samples=opts.samples, sun=opts.sun, detail=opts.detail,
                  clip=hashlib.sha256((opts.out/"clip.json").read_bytes()).hexdigest(),
                  artifacts=artifact_fingerprint(opts.out, info, opts.motion),
                  shared=artifact_fingerprint(opts.out, info, None),
                  renderer=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    if opts.still is None:
        manifest = folder / "settings.json"
        if not manifest.exists() and any(folder.glob("*.png")):
            raise ValueError("Unidentified frame cache")
        if manifest.exists() and json.loads(manifest.read_text()) != config:
            raise ValueError("Incompatible cache. Move the previous frame directory before re-rendering.")
        manifest.write_text(json.dumps(config))
    rotation = Quaternion()
    for i, (eye, target, angle) in enumerate(framing(info, opts.view)):
        frame = info["first"] + i
        centre = Vector(info["ball"][i])
        if i:
            axis = Vector((0, 0, 1)).cross(centre - Vector(info["ball"][i-1]))
            if axis.length > .0001:
                rotation = Quaternion(axis.normalized(), axis.length/.11) @ rotation
        if opts.pilot and frame not in opts.pilot:
            continue
        if opts.still is not None:
            if frame != opts.still:
                continue
            path = opts.out / f"{prefix}-{frame}.png"
        else:
            path = folder / f"{i:04d}.png"
            if path.exists() and path.stat().st_size > 0:
                continue
            other = opts.out / "side-corrected"
            if (prefix == "side-original" and i not in info["changed"] and (other/path.name).exists()
                    and same_but_motion(json.loads((other/"settings.json").read_text()), config)):
                path.hardlink_to(other/path.name)
                continue
        camera.location = eye
        camera.rotation_euler = (target - eye).to_track_quat("-Z", "Y").to_euler()
        camera.data.angle = math.radians(angle)
        camera.data.dof.use_dof = opts.view != "recording"
        camera.data.dof.focus_distance = (target-eye).length
        camera.data.dof.aperture_fstop = 1.85
        ball.location = centre
        ball.rotation_quaternion = rotation
        for mesh, positions in players:
            mesh.vertices.foreach_set("co", positions[i].ravel())
            mesh.update()
        tmp = path.with_suffix(".part.png")
        scene.render.filepath = str(tmp)
        bpy.ops.render.render(write_still=True)
        tmp.replace(path)
        print(f"Rendered {frame} after {time.monotonic()-start:.2f}s", flush=True)
    if opts.pilot:
        return
    if opts.still is None:
        if not all((folder / f"{i:04d}.png").exists() for i in range(info["count"])):
            raise ValueError("Incomplete frame sequence")
        tmp = opts.out / f"{prefix}.part.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-xerror", "-framerate", str(info["fps"]),
                        "-i", str(folder/"%04d.png"), "-frames:v", str(info["count"]), "-c:v", "libx264",
                        "-crf", "15", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(tmp)], check=True)
        tmp.replace(opts.out / (prefix + ".mp4"))
    else:
        prefix += f"-{opts.still}"
    config.update(elapsed=time.monotonic()-start, peakKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    (opts.out / (prefix + ".json")).write_text(json.dumps(config, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--view", choices=["recording", "side", "follow"], required=True)
    parser.add_argument("--motion", choices=["original", "corrected"], default="corrected")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--still", type=int)
    group.add_argument("--pilot", type=int, nargs="+")
    parser.add_argument("--width", type=int)
    parser.add_argument("--samples", type=int)
    parser.add_argument("--sun", type=float, default=2.0)
    parser.add_argument("--detail", action=argparse.BooleanOptionalAction, default=True)
    opts = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    opts.out = opts.out.resolve()
    info = json.loads((opts.out / "clip.json").read_text())
    if opts.still is not None and not 0 <= opts.still - info["first"] < info["count"]:
        parser.error("Still outside clip")
    if opts.width is None:
        opts.width = 1920 if opts.still is not None else 1280
    if opts.samples is None:
        opts.samples = 12 if opts.still is not None else 2
    if opts.width <= 0 or opts.width % 32 or opts.samples < 1:
        parser.error("Use a positive width divisible by 32 and at least one sample")
    if opts.pilot and not all(info["first"] <= k < info["first"] + info["count"] for k in opts.pilot):
        parser.error("Pilot outside clip")
    render(opts, info)


if __name__ == "__main__":
    main()
