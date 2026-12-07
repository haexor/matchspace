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
import template_cloth
import template_hem
from mathutils import Vector
from template_profile import TUBE, flipped, hanging_profile, neighbours, onto_profile, relax_on_profile

# Distance of each garment from the skin (m); a garment worn over another one lies further out (shirt over shorts, boot over sock, shirt over base layer).
PAD = {"shirt": 0.02, "baseLayer": 0.006, "shorts": 0.011, "socks": 0.004, "boots": 0.009, "gloves": 0.003}
THICKNESS = {"shirt": 0.003, "baseLayer": 0.002, "shorts": 0.003, "socks": 0.002, "boots": 0.004, "gloves": 0.0015}
# The collar: over this height below the neckline the shirt comes down to this distance from the neck (m).
COLLAR = (0.05, 0.004)
# The sleeves lie on the arm: over this length before the sleeve end the shirt comes down to this distance from the skin (m); it stays outside
# the base layer (its distance plus thickness).
SLEEVE = (0.08, 0.011)
# The long-sleeved shirt (Garment_shirtLong, for kits with long sleeves) is the same shirt with the sleeve going on at SLEEVE[1] to a cuff at
# the wrist: over the first length the distance comes down to the second, and the cuff itself (the third length, m) lies on the wrist at
# it; it stays outside the gloves (their distance plus thickness) and ends where the base layer ends.
CUFF = (0.06, 0.008, 0.03)
# Shorts: the pelvis profile holds fully from the first height above the crotch, not at all from the second; the leg profiles hold fully from the
# first height below the crotch (m).
SHORTS_CROTCH = (0.03, 0.08)
# The base layer stands further off the arm around the elbow: extra distance there (m) and the length along the arm over which it eases out (m).
ELBOW = (0.011, 0.07)
# Body faces deeper than this under a garment that every figure wears are removed (m of field value).
COVER_MARGIN = 0.03
# m: under the free edges of the moving cloth (feature 025: shorts legs, sleeve ends) the body stays this far in: the fabric swings away
# from the body there, and a body cut 3 cm in showed as a hole in the thigh
CLOTH_REACH = 0.08
ALWAYS = ("shirt", "shorts", "socks", "boots")


def sleeve_end(L, sleeves="short"):
    """Distance of the sleeve end from the middle of the body (m, T-pose: the arms lie along x): half the upper arm, or the wrist."""
    return L["wristX"] - 0.004 if sleeves == "long" else L["shoulderX"] + 0.5 * L["upperArm"]


def landmarks(rig):
    """Joint positions (world, T-pose) the fields are built from."""
    m = rig.matrix_world
    head = lambda name: m @ rig.data.bones[name].head_local       # noqa: E731
    shoulder, elbow, wrist = head("upperarm_l"), head("lowerarm_l"), head("hand_l")
    return {"pelvis": head("pelvis").z, "hip": head("thigh_l").z, "knee": head("calf_l").z, "ankle": head("foot_l").z,
            "neck": head("neck_01").z, "shoulderX": abs(shoulder.x), "shoulderZ": shoulder.z, "wristX": abs(wrist.x),
            "upperArm": (elbow - shoulder).length, "elbowX": abs(elbow.x)}


def fields(p, L):
    """Field value per garment for points p (n, 3); positive = covered, metres (roughly the distance to the edge)."""
    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    front = np.clip(-y / 0.08, 0.0, 1.0)
    neckline = L["neck"] + 0.015 - 0.035 * front + 0.8 * np.maximum(0.0, x - 0.06) - z
    shirt = np.minimum.reduce([neckline, z - hem_height("shirt", L), sleeve_end(L) - x])
    shirt_long = np.minimum.reduce([neckline, z - hem_height("shirt", L), sleeve_end(L, "long") - x])
    base = np.minimum.reduce([x - (L["shoulderX"] - 0.02), L["wristX"] - 0.004 - x, z - (L["shoulderZ"] - 0.16)])
    shorts = np.minimum(L["pelvis"] + 0.1 - z, z - hem_height("shorts", L))
    socks = np.minimum(L["knee"] - 0.07 - z, z - L["ankle"])
    boots = L["ankle"] + 0.035 - z
    gloves = x - (L["wristX"] - 0.008)
    return {"neckline": neckline, "shirt": shirt, "shirtLong": shirt_long, "baseLayer": base, "shorts": shorts, "socks": socks, "boots": boots, "gloves": gloves}


def hem_height(name, L):
    """Height of the lower hem of a garment (m, T-pose) or None."""
    if name == "shirt":
        return max(L["hip"] - 0.07, L.get("crotch", -1.0) + 0.012)     # not below the crotch: the shirt would take in pieces of the inner thighs
    if name == "shorts":
        return L["knee"] + 0.38 * (L["hip"] - L["knee"])
    return None


def hem_hold(name, pos, profile, L):
    """How much each point keeps its height on the body (0..1): where the hanging profile of the shirt or the shorts places it."""
    z = pos[:, 2]
    if name == "shirt":
        zs, _, _, blend = profile
        return np.interp(z, zs[::-1], blend[::-1]) * (z < zs[0])
    return np.ones(len(pos))                                               # the shorts lie on their profiles everywhere but in the crotch


def shorts_profiles(pos, tri, L):
    """Hanging profiles of the shorts: (pelvis, [left leg, right leg]). Built from all triangles, not from the trunk's: the shorts are below the arms,
    and the hips of an adult reach past 0.95 of the shoulder joint's distance from the middle (the trunk filter of the shirt), which cut the profile of the
    legs short there: skin came through the side of the trouser leg."""
    waist, hem, centre_x = L["pelvis"] + 0.1, hem_height("shorts", L), pos[tri].mean(axis=1)[:, 0]
    everything = np.ones(len(tri), bool)
    pelvis = hanging_profile(pos, tri, everything, waist, L["crotch"] + 0.02, PAD["shorts"])
    legs = [hanging_profile(pos, tri, centre_x * sign > 0, L["crotch"] + 0.01, hem, PAD["shorts"], hang=False) for sign in (1.0, -1.0)]
    return pelvis, legs


def elbow_pad(x, L):
    """Extra distance of the base layer from the arm (m) at distance x from the middle of the body: ELBOW[0] over the elbow joint, easing out to 0 over
    ELBOW[1] along the arm. With the elbow strongly bent the point of the elbow came through the base layer skinned with the weights of the body
    (penetration check, SC-004); the extra distance leaves it the margin."""
    t = np.clip(1.0 - np.abs(np.abs(x) - L["elbowX"]) / ELBOW[1], 0.0, 1.0)
    return ELBOW[0] * t * t * (3 - 2 * t)


def ramp(z, full, none):
    """1 at height `full`, 0 at `none`, smooth in between (either order)."""
    t = np.clip((z - none) / (full - none), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def shape_shorts(pts, faces, pelvis, legs, L, passes=120):
    """Shorts as one piece with two legs and a real crotch: above the crotch the points go onto the hanging profile of the pelvis (no cleft of the
    buttocks), below it onto the profile of their leg (loose legs that stay apart); around the crotch itself they follow the body."""
    crotch = L["crotch"]
    a, b = neighbours(len(pts), faces)
    degree = np.maximum(np.bincount(a, minlength=len(pts)), 1).astype(float)
    side = pts[:, 0] >= 0

    def project(p):
        z = p[:, 2]
        p = onto_profile(p, pelvis, ramp(z, crotch + SHORTS_CROTCH[1], crotch + SHORTS_CROTCH[0]))
        w_leg = ramp(z, crotch - SHORTS_CROTCH[0], crotch) * ramp(np.abs(p[:, 0]), 0.04, 0.01)   # not in the middle of the crotch: there the two legs meet
        for k, profile in enumerate(legs):
            mask = side if k == 0 else ~side
            p = onto_profile(p, profile, np.where(mask, w_leg, 0.0))
        return p

    p = project(pts)
    for _ in range(passes):                                                # even out squeezed points (keep the height, back onto the profiles)
        mean = np.zeros_like(p)
        np.add.at(mean, a, p[b])
        mean /= degree[:, None]
        p[:, :2] += 0.5 * (mean[:, :2] - p[:, :2])
        p = project(p)
    return p


def crotch_height(pos, L):
    """Height of the crotch: the lowest point of the trunk on the mid-plane between the hips and the knees."""
    mid = (np.abs(pos[:, 0]) < 0.012) & (pos[:, 2] > L["knee"]) & (pos[:, 2] < L["hip"])
    return float(pos[mid, 2].min()) if mid.any() else L["hip"] - 0.06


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


def garment_points(name, pos, nor, faces, L, profile=None, sleeves="short"):
    """Outer surface of a garment cut from the body (pos, nor, faces): offset along the normals, shirt and shorts onto their hanging profiles.
    Also shapes the cloth meshes (template_cloth.py)."""
    pad = np.full(len(pos), PAD[name])
    if name == "shirt" and len(pos):            # collar and sleeve ends lie on neck and arm: the distance runs down over the last COLLAR[0] and SLEEVE[0] m
        ease = lambda t: t * t * (3 - 2 * t)  # noqa: E731
        t = np.clip(fields(pos, L)["neckline"] / COLLAR[0], 0.0, 1.0)
        u = np.clip((sleeve_end(L) - np.abs(pos[:, 0])) / SLEEVE[0], 0.0, 1.0)
        pad = np.minimum(COLLAR[1] + (PAD[name] - COLLAR[1]) * ease(t), SLEEVE[1] + (PAD[name] - SLEEVE[1]) * ease(u))
        if sleeves == "long":                   # on along the forearm at SLEEVE[1], down to the cuff
            v = np.clip((sleeve_end(L, "long") - np.abs(pos[:, 0]) - CUFF[2]) / CUFF[0], 0.0, 1.0)
            pad = np.minimum(pad, CUFF[1] + (PAD[name] - CUFF[1]) * ease(v))
    if name == "baseLayer" and len(pos):
        pad = pad + elbow_pad(pos[:, 0], L)
    pts = pos + nor * pad[:, None]
    if name in ("shirt", "shorts") and profile is not None:
        # the offset along the normals also moves points up and down (under the buttocks the normals point downwards), which makes the hem wavy;
        # where a hanging profile places the point, it keeps the height it had on the body (the profile brings the distance)
        hold = hem_hold(name, pos, profile, L)
        pts[:, 2] = hold * pos[:, 2] + (1 - hold) * pts[:, 2]
    if name == "shirt" and profile is not None:
        pts = relax_on_profile(onto_profile(pts, profile), faces, profile)
    if name == "shorts" and profile is not None:
        pts = shape_shorts(pts, faces, profile[0], profile[1], L)
    return pts


def make_garment(name, pos, nor, faces, body, rig, L, profile=None, sleeves="short"):
    """Mesh object of a garment: offset (shirt and shorts onto their hanging profiles), thickness, skin weights of the body, armature modifier,
    parented to the rig. sleeves "long": the shirt with long sleeves, named Garment_shirtLong (its points are those of the field shirtLong)."""
    pts = garment_points(name, pos, nor, faces, L, profile, sleeves)
    if len(faces):
        print(f"{name}: {flipped(pos, pts, faces).sum()} of {len(faces)} faces turned over")
    label = f"Garment_{name}Long" if sleeves == "long" else f"Garment_{name}"
    mesh = bpy.data.meshes.new(label)
    mesh.from_pydata([Vector(p) for p in pts], [], faces)
    mesh.validate()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    # clip keeps the outer corners of the triangles it cuts as points without a face; the export drops them, but in here they would count as
    # part of the garment (at the origin, they made the shirt's hem lie at 0 m in their direction: template_hem)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(label, mesh)
    bpy.context.scene.collection.objects.link(obj)
    material = bpy.data.materials.new(label)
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
    solid.material_offset_rim = 1      # marks the rim faces (the cut edge of the fabric) for sharp_rim
    mesh.materials.append(material)     # second slot, same material: only there to mark the rim
    bpy.ops.object.modifier_apply(modifier=solid.name)
    sharp_rim(mesh)
    transfer = obj.modifiers.new("weights", "DATA_TRANSFER")
    transfer.object = body
    transfer.use_vert_data = True
    transfer.data_types_verts = {"VGROUP_WEIGHTS"}
    transfer.vert_mapping = "POLYINTERP_NEAREST"
    transfer.layers_vgroup_select_src = "ALL"
    transfer.layers_vgroup_select_dst = "NAME"
    bpy.ops.object.modifier_apply(modifier=transfer.name)
    if name == "shirt":
        points = np.array([tuple(obj.matrix_world @ v.co) for v in obj.data.vertices])
        hang_from_trunk(obj, template_hem.trunk_share(points))       # near the hem the thighs keep part of it (template_hem.py)
        template_hem.smooth_hem(obj, template_hem.hem_zone(points))
    elif name == "shorts":
        top = hem_height("shirt", L)
        hang_from_trunk(obj, lambda z: smooth((z - (top - WAIST_BLEND[0])) / (WAIST_BLEND[0] + WAIST_BLEND[1])))   # waistband on the pelvis, legs on the thighs
        hem_shadow(obj, top)
    obj.parent = rig
    arm = obj.modifiers.new("armature", "ARMATURE")
    arm.object = rig
    return obj


def sharp_rim(mesh):
    """The cut edge of the fabric (the rim faces of the solidify modifier, material slot 1) is flat and meets the outside at sharp edges.
    Smooth shading had averaged the downward normal of the rim into the last centimetre of the outside: the hem looked rolled in."""
    indices = np.zeros(len(mesh.polygons), np.int32)
    mesh.polygons.foreach_get("material_index", indices)
    rim = indices == 1
    edge_faces = {}
    for poly in mesh.polygons:
        for key in poly.edge_keys:
            edge_faces.setdefault(key, []).append(poly.index)
    sharp = mesh.attributes.get("sharp_edge") or mesh.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
    flags = np.zeros(len(mesh.edges), bool)
    for edge in mesh.edges:
        faces = edge_faces.get(edge.key, [])
        flags[edge.index] = len({bool(rim[f]) for f in faces}) > 1
    sharp.data.foreach_set("value", flags)
    for poly in mesh.polygons:
        if rim[poly.index]:
            poly.use_smooth = False
        poly.material_index = 0
    mesh.materials.pop(index=1)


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
    """Move the share share(z) (0..1, z in the rest pose) of each vertex's leg weights to the pelvis bone; `share` may also be an array
    with one share per vertex."""
    pelvis = obj.vertex_groups.get("pelvis") or obj.vertex_groups.new(name="pelvis")
    legs = [g for g in obj.vertex_groups if g.name.startswith(LEG_BONES)]
    by_index = {g.index: g for g in legs}
    for v in obj.data.vertices:
        k = share((obj.matrix_world @ v.co).z) if callable(share) else float(share[v.index])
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
    """Delete the body faces whose corners all lie deeper than COVER_MARGIN under a garment every figure wears, and further than CLOTH_REACH
    from the free edges of the moving cloth."""
    m = body.matrix_world
    co = np.array([tuple(m @ v.co) for v in body.data.vertices])
    f = fields(co, L)
    free = {"shirt": sleeve_end(L) - np.abs(co[:, 0]), "shorts": co[:, 2] - hem_height("shorts", L)}
    depth = [np.where(free[name] > CLOTH_REACH, f[name], np.minimum(f[name], 0.0)) if name in free else f[name] for name in ALWAYS]
    deep = np.max(depth, axis=0) > COVER_MARGIN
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
    L["crotch"] = crotch_height(pos, L)
    f = fields(pos, L)
    made, profiles = [], {}
    for name in PAD:
        if name == "boots":            # the boots are a modelled shoe (football_boots), not cut from the foot
            continue
        p, n, faces = clip(pos, nor, tri, f[name])
        profile = None
        trunk = ~(np.abs(pos[:, 0]) > L["shoulderX"] * 0.95)[tri].any(axis=1)
        if name == "shirt":
            profile = hanging_profile(pos, tri, trunk, L["shoulderZ"] - TUBE["top"], hem_height("shirt", L), PAD["shirt"])
        elif name == "shorts":
            profile = shorts_profiles(pos, tri, L)
        profiles[name] = profile
        if faces:
            made.append(make_garment(name, p, n, faces, body, rig, L, profile))
        if name == "shirt":            # the variant with long sleeves for long-sleeved kits; the viewer shows one of the two
            p, n, faces = clip(pos, nor, tri, f["shirtLong"])
            made.append(make_garment(name, p, n, faces, body, rig, L, profile=profile, sleeves="long"))
    # the cloth meshes of shirt and shorts (feature 025), cut from the body before its covered faces go
    shape = lambda garment, p, n, faces, sleeves: garment_points(garment, p, n, faces, L, profiles[garment], sleeves or "short")  # noqa: E731
    made += template_cloth.build(body, rig, L, surface(body, subdivide=0), fields, clip, shape, {o.name: o for o in made})
    removed = remove_covered(body, L)
    print(f"garments: {', '.join(o.name for o in made)}; body faces removed under the garments: {removed}")
    return made
