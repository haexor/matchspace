"""Garments of the template figure as meshes of their own (runs inside Blender, called by tools/template_blender.py).

Each garment is the part of the body surface where its field is ≥ 0, cut exactly along the zero line, moved outwards along the normals and
given a thickness. The body is subdivided once before cutting, so the edge is a smooth curve and not the line of the body's triangles; the
fields are smooth functions of the position in the T-pose (Blender axes: x left of the figure, −y forward, z up). The garments get the skin
weights of the body (nearest face), and the body faces that always lie deep under shirt, shorts, socks or boots are removed so that nothing
pokes through.
"""
import bmesh
import bpy
import numpy as np
from mathutils import Vector

# Distance of each garment from the skin (m); a garment worn over another one lies further out (shirt over shorts, boot over sock, shirt over base layer).
PAD = {"shirt": 0.02, "baseLayer": 0.006, "shorts": 0.011, "socks": 0.004, "boots": 0.009, "gloves": 0.003}
# Fabric spans hollows instead of following them (the cleft of the buttocks, the small of the back): passes of outward-only smoothing.
DRAPE = {"shirt": 80, "shorts": 80}
# Hems that stand off a little at the bottom, as real shirts and shorts do (height of the flare above the hem and distance at the hem, m).
FLARE = {"shirt": (0.07, 0.014), "shorts": (0.05, 0.008)}
THICKNESS = {"shirt": 0.003, "baseLayer": 0.002, "shorts": 0.003, "socks": 0.002, "boots": 0.004, "gloves": 0.0015}
# Body faces deeper than this under a garment that every figure wears are removed (m of field value).
COVER_MARGIN = 0.03
ALWAYS = ("shirt", "shorts", "socks", "boots")


def landmarks(rig):
    """Joint positions (world, T-pose) the fields are built from."""
    m = rig.matrix_world
    head = lambda name: m @ rig.data.bones[name].head_local       # noqa: E731
    shoulder, elbow, wrist = head("upperarm_l"), head("lowerarm_l"), head("hand_l")
    return {"pelvis": head("pelvis").z, "hip": head("thigh_l").z, "knee": head("calf_l").z, "ankle": head("foot_l").z,
            "neck": head("neck_01").z, "shoulderX": abs(shoulder.x), "shoulderZ": shoulder.z, "wristX": abs(wrist.x),
            "upperArm": (elbow - shoulder).length}


def fields(p, L):
    """Field value per garment for points p (n, 3); positive = covered, metres (roughly the distance to the edge)."""
    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    front = np.clip(-y / 0.08, 0.0, 1.0)
    neckline = L["neck"] + 0.015 - 0.035 * front + 0.8 * np.maximum(0.0, x - 0.06) - z
    shirt = np.minimum.reduce([neckline, z - hem_height("shirt", L), L["shoulderX"] + 0.5 * L["upperArm"] - x])
    base = np.minimum.reduce([x - (L["shoulderX"] - 0.02), L["wristX"] - 0.004 - x, z - (L["shoulderZ"] - 0.16)])
    shorts = np.minimum(L["pelvis"] + 0.1 - z, z - hem_height("shorts", L))
    socks = np.minimum(L["knee"] - 0.07 - z, z - L["ankle"])
    boots = L["ankle"] + 0.035 - z
    gloves = x - (L["wristX"] - 0.008)
    return {"shirt": shirt, "baseLayer": base, "shorts": shorts, "socks": socks, "boots": boots, "gloves": gloves}


def hem_height(name, L):
    """Height of the lower hem of a garment (m, T-pose) or None."""
    if name == "shirt":
        return L["hip"] - 0.07
    if name == "shorts":
        return L["knee"] + 0.38 * (L["hip"] - L["knee"])
    return None


def neighbours(count, faces):
    """Index pairs of the mesh edges as two arrays (both directions)."""
    edges = set()
    for face in faces:
        for k in range(len(face)):
            a, b = face[k], face[(k + 1) % len(face)]
            if a != b:
                edges.add((a, b))
                edges.add((b, a))
    pairs = np.array(sorted(edges), dtype=np.int64).reshape(-1, 2)
    return pairs[:, 0], pairs[:, 1]


def drape(pts, nor, faces, passes):
    """Fabric over hollows: each pass moves a point towards the mean of its neighbours, but only by the outward part along its normal."""
    if not passes:
        return pts
    a, b = neighbours(len(pts), faces)
    degree = np.bincount(a, minlength=len(pts)).astype(float)
    p = pts.copy()
    for _ in range(passes):
        mean = np.zeros_like(p)
        np.add.at(mean, a, p[b])
        mean /= np.maximum(degree, 1)[:, None]
        out = np.maximum(0.0, ((mean - p) * nor).sum(axis=1))
        p += nor * out[:, None]
    return p


def flare(name, pts, nor, L):
    """The bottom of shirt and shorts stands off: points just above the hem move outwards horizontally, most at the hem."""
    hem, setting = hem_height(name, L), FLARE.get(name)
    if hem is None or setting is None:
        return pts
    height, out = setting
    t = np.clip((hem + height - pts[:, 2]) / height, 0.0, 1.0)
    side = nor * np.array([1.0, 1.0, 0.0])
    side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-9)
    arms = np.abs(pts[:, 0]) > L["shoulderX"] * 0.95            # the sleeves of the shirt reach above the hem only in the T-pose, they do not flare
    return pts + side * (out * t * t * (3 - 2 * t) * ~arms)[:, None]


def surface(body, subdivide=1):
    """World positions, normals and triangles of the body (subdivided `subdivide` times)."""
    deps = bpy.context.evaluated_depsgraph_get()
    mod = body.modifiers.new("garment_subdivision", "SUBSURF") if subdivide else None
    if mod:
        mod.levels = mod.render_levels = subdivide
    deps.update()
    evaluated = body.evaluated_get(deps)
    mesh = evaluated.to_mesh()
    mesh.calc_loop_triangles()
    m = body.matrix_world
    n = len(mesh.vertices)
    co = np.empty(n * 3)
    no = np.empty(n * 3)
    mesh.vertices.foreach_get("co", co)
    mesh.vertices.foreach_get("normal", no)
    tri = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int64)
    mesh.loop_triangles.foreach_get("vertices", tri)
    evaluated.to_mesh_clear()
    if mod:
        body.modifiers.remove(mod)
    rot = np.array(m.to_3x3())
    pos = co.reshape(-1, 3) @ rot.T + np.array(m.translation)
    nor = no.reshape(-1, 3) @ rot.T
    nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-9)
    return pos, nor, tri.reshape(-1, 3)


def clip(pos, nor, tri, f):
    """The part of the surface with f ≥ 0, cut exactly at f = 0: (positions, normals, triangles)."""
    inside = f >= 0
    count = inside[tri].sum(axis=1)
    keep_all = tri[count == 3]
    mixed = tri[(count > 0) & (count < 3)]
    used = np.unique(np.concatenate([keep_all.ravel(), mixed.ravel()]))
    index = {int(v): i for i, v in enumerate(used)}
    P, N = list(pos[used]), list(nor[used])
    cuts = {}

    def cut(a, b):
        key = (min(a, b), max(a, b))
        if key not in cuts:
            t = f[a] / (f[a] - f[b])
            cuts[key] = len(P)
            P.append(pos[a] + t * (pos[b] - pos[a]))
            n = nor[a] + t * (nor[b] - nor[a])
            N.append(n / max(np.linalg.norm(n), 1e-9))
        return cuts[key]

    faces = [[index[int(v)] for v in t] for t in keep_all]
    for t in mixed:
        poly = []
        for k in range(3):
            a, b = int(t[k]), int(t[(k + 1) % 3])
            if inside[a]:
                poly.append(index[a])
            if inside[a] != inside[b]:
                poly.append(cut(a, b))
        faces.extend([poly[0], poly[k], poly[k + 1]] for k in range(1, len(poly) - 1))
    return np.array(P), np.array(N), faces


def make_garment(name, pos, nor, faces, body, rig, L):
    """Mesh object of a garment: offset, draped over hollows, flared hem, thickness, skin weights of the body, armature modifier, parented to the rig."""
    pts = drape(pos + nor * PAD[name], nor, faces, DRAPE.get(name, 0))
    pts = flare(name, pts, nor, L)
    mesh = bpy.data.meshes.new(f"Garment_{name}")
    mesh.from_pydata([Vector(p) for p in pts], [], faces)
    mesh.validate()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(f"Garment_{name}", mesh)
    bpy.context.scene.collection.objects.link(obj)
    material = bpy.data.materials.new(f"Garment_{name}")
    material.use_nodes = True
    material.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
    mesh.materials.append(material)
    for group in body.vertex_groups:
        obj.vertex_groups.new(name=group.name)
    activate(obj)
    solid = obj.modifiers.new("thickness", "SOLIDIFY")
    solid.thickness = THICKNESS[name]
    solid.offset = -1.0
    solid.use_rim = True
    solid.use_even_offset = False      # "even thickness" shoots spikes out of the narrow triangles between the toes
    solid.thickness_clamp = 1.0
    bpy.ops.object.modifier_apply(modifier=solid.name)
    transfer = obj.modifiers.new("weights", "DATA_TRANSFER")
    transfer.object = body
    transfer.use_vert_data = True
    transfer.data_types_verts = {"VGROUP_WEIGHTS"}
    transfer.vert_mapping = "POLYINTERP_NEAREST"
    transfer.layers_vgroup_select_src = "ALL"
    transfer.layers_vgroup_select_dst = "NAME"
    bpy.ops.object.modifier_apply(modifier=transfer.name)
    if name == "shirt":
        hang_from_trunk(obj)
    elif name == "shorts":
        top = hem_height("shirt", L)
        hang_from_trunk(obj, lambda z: smooth((z - (top - WAIST_BLEND[0])) / (WAIST_BLEND[0] + WAIST_BLEND[1])))   # waistband on the pelvis, legs on the thighs
        hem_shadow(obj, top)
    obj.parent = rig
    arm = obj.modifiers.new("armature", "ARMATURE")
    arm.object = rig
    return obj


# The shirt hangs from the trunk: what the body gives to the legs goes to the pelvis, otherwise the hem rises with the thigh like a one-piece suit.
LEG_BONES = ("thigh", "calf", "foot", "ball")


# Shorts: below the shirt hem by the first value the legs carry them fully, above it by the second the pelvis (m).
WAIST_BLEND = (0.03, 0.04)
# Shadow of the shirt on the shorts: height under the shirt hem and how much darker at the hem.
HEM_SHADOW = (0.06, 0.45)


def smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def hang_from_trunk(obj, share=lambda z: 1.0):
    """Move the share share(z) (0..1, z in the rest pose) of each vertex's leg weights to the pelvis bone."""
    pelvis = obj.vertex_groups.get("pelvis") or obj.vertex_groups.new(name="pelvis")
    legs = [g for g in obj.vertex_groups if g.name.startswith(LEG_BONES)]
    by_index = {g.index: g for g in legs}
    for v in obj.data.vertices:
        k = share((obj.matrix_world @ v.co).z)
        if k <= 0:
            continue
        moved = 0.0
        for g in list(v.groups):
            if g.group in by_index and g.weight > 0:
                moved += k * g.weight
                by_index[g.group].add([v.index], g.weight * (1 - k), "REPLACE")
        if moved > 0:
            pelvis.add([v.index], moved, "ADD")


def hem_shadow(obj, hem):
    """Vertex colour of the shorts: darker just under the shirt hem (the shirt hangs over them and shades them)."""
    height, strength = HEM_SHADOW
    colours = obj.data.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    obj.data.color_attributes.active_color = colours
    for v in obj.data.vertices:
        f = 1 - strength * smooth(1 - (hem - (obj.matrix_world @ v.co).z) / height)
        colours.data[v.index].color = (f, f, f, 1.0)


def activate(obj):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def remove_covered(body, L):
    """Delete the body faces whose corners all lie deeper than COVER_MARGIN under a garment every figure wears."""
    m = body.matrix_world
    co = np.array([tuple(m @ v.co) for v in body.data.vertices])
    f = fields(co, L)
    deep = np.max([f[name] for name in ALWAYS], axis=0) > COVER_MARGIN
    bm = bmesh.new()
    bm.from_mesh(body.data)
    gone = [face for face in bm.faces if all(deep[v.index] for v in face.verts)]
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    bm.to_mesh(body.data)
    bm.free()
    return len(gone)


def build(body, rig):
    """All garments of the template (objects named Garment_<name>); afterwards the covered body faces are removed."""
    L = landmarks(rig)
    pos, nor, tri = surface(body)
    f = fields(pos, L)
    made = []
    for name in PAD:
        p, n, faces = clip(pos, nor, tri, f[name])
        if faces:
            made.append(make_garment(name, p, n, faces, body, rig, L))
    removed = remove_covered(body, L)
    print(f"garments: {', '.join(o.name for o in made)}; body faces removed under the garments: {removed}")
    return made
