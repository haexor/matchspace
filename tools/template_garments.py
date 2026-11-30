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
from mathutils import Matrix, Vector

# Distance of each garment from the skin (m); a garment worn over another one lies further out (shirt over shorts, boot over sock, shirt over base layer).
PAD = {"shirt": 0.02, "baseLayer": 0.006, "shorts": 0.011, "socks": 0.004, "boots": 0.009, "gloves": 0.003}
# Fabric spans hollows instead of following them (the cleft of the buttocks, the small of the back): passes of outward-only smoothing.
DRAPE = {}
# Hems that stand off a little at the bottom, as real shirts and shorts do (height of the flare above the hem and distance at the hem, m).
FLARE = {}
# The lower shirt hangs like a tube: from TUBE_TOP below the shoulder joint down to the hem, built from horizontal slices of the body (m, counts).
TUBE = {"top": 0.12, "blend": 0.1, "step": 0.008, "angles": 128, "flare": 0.004, "flareHeight": 0.06, "smoothAround": 8, "smoothAlong": 60}
THICKNESS = {"shirt": 0.003, "baseLayer": 0.002, "shorts": 0.003, "socks": 0.002, "boots": 0.004, "gloves": 0.0015}
# The collar: over this height below the neckline the shirt comes down to this distance from the neck (m).
COLLAR = (0.05, 0.004)
# The sleeves lie on the arm: over this length before the sleeve end the shirt comes down to this distance from the skin (m); it stays outside
# the base layer (its distance plus thickness).
SLEEVE = (0.08, 0.011)
# Shorts: the pelvis profile holds fully from the first height above the crotch, not at all from the second; the leg profiles hold fully from the
# first height below the crotch (m).
SHORTS_CROTCH = (0.03, 0.08)
# A hanging profile stays at most this far inside its unsmoothed form (m), lifted back in this many rounds (hanging_profile).
PROFILE_SLACK = 0.002
PROFILE_LIFT = 30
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
    return {"neckline": neckline, "shirt": shirt, "baseLayer": base, "shorts": shorts, "socks": socks, "boots": boots, "gloves": gloves}


def hem_height(name, L):
    """Height of the lower hem of a garment (m, T-pose) or None."""
    if name == "shirt":
        return max(L["hip"] - 0.07, L.get("crotch", -1.0) + 0.012)     # not below the crotch: the shirt would take in pieces of the inner thighs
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


def slice_segments(pos, tri, z):
    """Segments (n, 2, 2) where the plane at height z cuts the surface."""
    h = pos[tri][:, :, 2] - z
    sign = h >= 0
    cut = sign.any(axis=1) & ~sign.all(axis=1)
    segs = []
    for t, d in zip(tri[cut], h[cut]):
        pts = []
        for k in range(3):
            a, b = k, (k + 1) % 3
            if (d[a] >= 0) != (d[b] >= 0):
                u = d[a] / (d[a] - d[b])
                pts.append(pos[t[a], :2] + u * (pos[t[b], :2] - pos[t[a], :2]))
        if len(pts) == 2:
            segs.append(pts)
    return np.array(segs).reshape(-1, 2, 2)


def convex_hull(points):
    """Convex hull of 2D points, counter-clockwise (monotone chain)."""
    p = sorted(map(tuple, np.round(points, 6)))
    if len(p) < 3:
        return np.array(p)
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])     # noqa: E731
    lower, upper = [], []
    for q in p:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], q) <= 0:
            lower.pop()
        lower.append(q)
    for q in reversed(p):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], q) <= 0:
            upper.pop()
        upper.append(q)
    return np.array(lower[:-1] + upper[:-1])


def ray_radius(centre, angles, segs):
    """Farthest hit of rays from centre at the given angles with the segments (radius per angle; 0 where nothing is hit)."""
    d = np.stack([np.cos(angles), np.sin(angles)], axis=1)                 # (A, 2)
    a, b = segs[:, 0] - centre, segs[:, 1] - centre                         # (S, 2)
    e = b - a
    den = d[:, None, 0] * e[None, :, 1] - d[:, None, 1] * e[None, :, 0]    # (A, S)
    with np.errstate(divide="ignore", invalid="ignore"):
        t = (a[None, :, 0] * e[None, :, 1] - a[None, :, 1] * e[None, :, 0]) / den
        u = (a[None, :, 0] * d[:, None, 1] - a[None, :, 1] * d[:, None, 0]) / den
    hit = (np.abs(den) > 1e-12) & (t > 0) & (u >= 0) & (u <= 1)
    return np.where(hit, t, 0.0).max(axis=1)


def hanging_tube(pos, tri, keep, top, bottom, pad, follow_top=0.0, flare=0.0):
    """A garment part as a hanging tube from height `top` down to `bottom`, built from horizontal slices of the surface triangles `keep`.
    Each ring is the convex hull of the slice (no hollows; around both legs when the slice holds both), every angle keeps at least the
    radius it had higher up (fabric falls straight down from the chest, the shoulder blades, the buttocks), and the rings are smoothed.
    follow_top > 0: over this height from the top the ring blends from the body itself to the hull (the shirt joins its upper part there).
    Returns (positions, quads)."""
    step = TUBE["step"]
    zs = np.append(np.arange(top, bottom - 1e-6, -step), bottom)
    angles = np.linspace(0.0, 2 * np.pi, TUBE["angles"], endpoint=False)
    tri_k = tri[keep]
    centres, body, hull = [], [], []
    for z in zs:
        segs = slice_segments(pos, tri_k, z)
        hp = convex_hull(segs.reshape(-1, 2))
        c = hp.mean(axis=0)
        centres.append(c)
        body.append(ray_radius(c, angles, segs))
        hull.append(ray_radius(c, angles, np.stack([hp, np.roll(hp, -1, axis=0)], axis=1)))
    centres = np.array(centres)
    for _ in range(TUBE["smoothAlong"]):                                   # the axis of the tube runs smoothly
        centres[1:-1] = 0.25 * centres[:-2] + 0.5 * centres[1:-1] + 0.25 * centres[2:]
    body, hull = np.array(body), np.array(hull)
    body = np.where(body > 0, body, hull)
    blend = np.clip((top - zs) / follow_top, 0.0, 1.0)[:, None] if follow_top > 0 else np.ones((len(zs), 1))
    blend = blend * blend * (3 - 2 * blend)
    radius = (1 - blend) * body + blend * np.maximum.accumulate(hull, axis=0) + pad * (1 + 0.3 * (1 - blend))   # at the top a little wider: the upper part ends inside
    for _ in range(TUBE["smoothAround"]):
        radius = 0.25 * np.roll(radius, 1, axis=1) + 0.5 * radius + 0.25 * np.roll(radius, -1, axis=1)
    for _ in range(TUBE["smoothAlong"]):                                   # along the height: no rings from slice to slice (the top ring stays)
        radius[1:-1] = (1 - blend[1:-1]) * radius[1:-1] + blend[1:-1] * (0.25 * radius[:-2] + 0.5 * radius[1:-1] + 0.25 * radius[2:])
        radius[-1] = radius[-2]
    if flare:
        t = np.clip((bottom + TUBE["flareHeight"] - zs) / TUBE["flareHeight"], 0.0, 1.0)
        radius += (flare * t * t * (3 - 2 * t))[:, None]
    ring = len(angles)
    rows = [np.stack([centres[i, 0] + radius[i] * np.cos(angles), centres[i, 1] + radius[i] * np.sin(angles), np.full(ring, z)], axis=1)
            for i, z in enumerate(zs)]
    quads = [[i * ring + j, i * ring + (j + 1) % ring, (i + 1) * ring + (j + 1) % ring, (i + 1) * ring + j]
             for i in range(len(zs) - 1) for j in range(ring)]
    return np.concatenate(rows), quads


def onto_profile(pts, profile, weights=None):
    """Move points radially onto a hanging profile (zs from the top down, centres (n, 2), radius (n, angles), blend (n,)): each point keeps its
    angle around the axis at its height, its distance from the axis goes over to the profile's by the blend of its height."""
    zs, centres, radius, blend = profile
    out = pts.copy()
    z = pts[:, 2]
    below = (z < zs[0]) if weights is None else (weights > 0)
    if not below.any():
        return out
    order = zs[::-1]                                                       # ascending for interpolation
    cx = np.interp(z, order, centres[::-1, 0])
    cy = np.interp(z, order, centres[::-1, 1])
    w = np.interp(z, order, blend[::-1]) if weights is None else weights
    angles = radius.shape[1]
    dx, dy = pts[:, 0] - cx, pts[:, 1] - cy
    r = np.hypot(dx, dy)
    a = (np.arctan2(dy, dx) % (2 * np.pi)) / (2 * np.pi) * angles
    j0 = np.floor(a).astype(int) % angles
    j1 = (j0 + 1) % angles
    fa = a - np.floor(a)
    row = np.clip(np.interp(z, order, np.arange(len(zs))[::-1]), 0, len(zs) - 1)
    i0 = np.floor(row).astype(int)
    i1 = np.minimum(i0 + 1, len(zs) - 1)
    fr = row - i0
    at = lambda i: radius[i, j0] * (1 - fa) + radius[i, j1] * fa         # noqa: E731
    target = at(i0) * (1 - fr) + at(i1) * fr
    # where the profile holds fully the point lies exactly on it (a hem then is a smooth ring); where it blends in, the point never moves inwards
    new_r = (1 - w) * r + w * np.where(w > 0.999, target, np.maximum(target, r))
    scale = np.where(r > 1e-9, new_r / np.maximum(r, 1e-9), 1.0)
    out[below, 0] = (cx + dx * scale)[below]
    out[below, 1] = (cy + dy * scale)[below]
    return out


def hem_hold(name, pos, profile, L):
    """How much each point keeps its height on the body (0..1): where the hanging profile of the shirt or the shorts places it."""
    z = pos[:, 2]
    if name == "shirt":
        zs, _, _, blend = profile
        return np.interp(z, zs[::-1], blend[::-1]) * (z < zs[0])
    return np.ones(len(pos))                                               # the shorts lie on their profiles everywhere but in the crotch


def face_normals(pts, faces):
    """Normal of each face from its first three corners (not normalised)."""
    tri = np.array([f[:3] for f in faces])
    return np.cross(pts[tri[:, 1]] - pts[tri[:, 0]], pts[tri[:, 2]] - pts[tri[:, 0]])


def flipped(before, after, faces):
    """Faces whose orientation turned over between two point sets (folds: holes in the garment, its inside shows through)."""
    return (face_normals(before, faces) * face_normals(after, faces)).sum(axis=1) < 0


def boundary_vertices(count, faces):
    """Vertices on an open edge of the mesh (hem, collar, sleeve ends)."""
    edges = {}
    for f in faces:
        for k in range(len(f)):
            key = tuple(sorted((f[k], f[(k + 1) % len(f)])))
            edges[key] = edges.get(key, 0) + 1
    out = np.zeros(count, bool)
    for (a, b), uses in edges.items():
        if uses == 1:
            out[a] = out[b] = True
    return out


def relax_on_profile(pts, faces, profile, passes=160):
    """Even out the points that onto_profile squeezed together (the walls of hollows land on a short arc of the profile, their triangles
    give creases in the light): move them in their horizontal plane towards the mean of their neighbours, keep the height, put them back onto
    the profile. Points the profile does not hold (above its blend) stay."""
    zs, _, _, blend = profile
    a, b = neighbours(len(pts), faces)
    degree = np.maximum(np.bincount(a, minlength=len(pts)), 1).astype(float)
    w = np.interp(pts[:, 2], zs[::-1], blend[::-1]) * (pts[:, 2] < zs[0])
    # heights too, except on the open edges (the hem stays level): points that kept the height they had on the body fold over where the body
    # turns inwards and up again (the fold under the buttocks), which leaves holes
    wz = w * ~boundary_vertices(len(pts), faces)
    p = pts.copy()
    for _ in range(passes):
        mean = np.zeros_like(p)
        np.add.at(mean, a, p[b])
        mean /= degree[:, None]
        p[:, :2] += (0.5 * w)[:, None] * (mean[:, :2] - p[:, :2])
        p[:, 2] += 0.5 * wz * (mean[:, 2] - p[:, 2])
        p = onto_profile(p, profile)
    return p


def hanging_profile(pos, tri, keep, top, bottom, pad, hang=True, flare=True):
    """Radius table of a hanging garment from `top` down to `bottom`: convex hull of each slice, falling straight down from bulges, smoothed;
    blend 0 at the top (the garment follows the body there) and 1 from TUBE['blend'] below it."""
    zs = np.append(np.arange(top, bottom - 1e-6, -TUBE["step"]), bottom - 0.01)
    angles = np.linspace(0.0, 2 * np.pi, TUBE["angles"], endpoint=False)
    tri_k = tri[keep]
    centres, hull = [], []
    for z in zs:
        hp = convex_hull(slice_segments(pos, tri_k, z).reshape(-1, 2))
        if len(hp) < 3:                                                    # nothing cut at this height (the tip of the toes): take the neighbour's ring
            centres.append(None)
            hull.append(None)
            continue
        c = hp.mean(axis=0)
        centres.append(c)
        hull.append(ray_radius(c, angles, np.stack([hp, np.roll(hp, -1, axis=0)], axis=1)))
    known = [i for i, c in enumerate(centres) if c is not None]
    if not known:
        raise ValueError("hanging_profile: no slice cuts the surface")
    for i in range(len(zs)):
        if centres[i] is None:
            j = min(known, key=lambda k: abs(k - i))
            centres[i], hull[i] = centres[j], hull[j]
    centres = np.array(centres)
    for _ in range(TUBE["smoothAlong"]):
        centres[1:-1] = 0.25 * centres[:-2] + 0.5 * centres[1:-1] + 0.25 * centres[2:]
    radius = (np.maximum.accumulate(np.array(hull), axis=0) if hang else np.array(hull)) + pad   # hang: falls straight down from bulges
    floor = radius - PROFILE_SLACK
    for _ in range(TUBE["smoothAround"]):
        radius = 0.25 * np.roll(radius, 1, axis=1) + 0.5 * radius + 0.25 * np.roll(radius, -1, axis=1)
    for _ in range(TUBE["smoothAlong"]):
        radius[1:-1] = 0.25 * radius[:-2] + 0.5 * radius[1:-1] + 0.25 * radius[2:]
        radius[-1] = radius[-2]
    # smoothing pulls the profile in where the body widens fast (the hips): the shorts came through the shirt and the thigh through the
    # shorts there. It never goes more than PROFILE_SLACK inside the unsmoothed profile; a few rounds of lifting and smoothing keep it smooth
    for _ in range(PROFILE_LIFT):
        radius = np.maximum(radius, floor)
        radius = 0.25 * np.roll(radius, 1, axis=1) + 0.5 * radius + 0.25 * np.roll(radius, -1, axis=1)
        radius[1:-1] = 0.25 * radius[:-2] + 0.5 * radius[1:-1] + 0.25 * radius[2:]
    radius = np.maximum(radius, floor)
    if flare:
        t = np.clip((bottom + TUBE["flareHeight"] - zs) / TUBE["flareHeight"], 0.0, 1.0)
        radius += (TUBE["flare"] * t * t * (3 - 2 * t))[:, None]
    blend = np.clip((top - zs) / TUBE["blend"], 0.0, 1.0)
    return zs, centres, radius, blend * blend * (3 - 2 * blend)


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


def tube_parts(name, pos, tri, L):
    """Hanging tubes of a garment (list of (positions, quads)): the lower shirt, or the waistband and both legs of the shorts."""
    centre = pos[tri].mean(axis=1)
    trunk_and_legs = ~(np.abs(pos[:, 0]) > L["shoulderX"] * 0.95)[tri].any(axis=1)
    return []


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


def make_garment(name, pos, nor, faces, body, rig, L, extra=None, profile=None):
    """Mesh object of a garment: offset, draped over hollows, flared hem, thickness, skin weights of the body, armature modifier, parented to the rig.
    extra: (positions, faces) of a part that is already in place (the shirt tube), added as it is."""
    pad = np.full(len(pos), PAD[name])
    if name == "shirt" and len(pos):            # collar and sleeve ends lie on neck and arm: the distance runs down over the last COLLAR[0] and SLEEVE[0] m
        ease = lambda t: t * t * (3 - 2 * t)  # noqa: E731
        t = np.clip(fields(pos, L)["neckline"] / COLLAR[0], 0.0, 1.0)
        sleeve_end = L["shoulderX"] + 0.5 * L["upperArm"] - np.abs(pos[:, 0])
        u = np.clip(sleeve_end / SLEEVE[0], 0.0, 1.0)
        pad = np.minimum(COLLAR[1] + (PAD[name] - COLLAR[1]) * ease(t), SLEEVE[1] + (PAD[name] - SLEEVE[1]) * ease(u))
    pts = drape(pos + nor * pad[:, None], nor, faces, DRAPE.get(name, 0))

    pts = flare(name, pts, nor, L)
    if name in ("shirt", "shorts") and profile is not None:
        # the offset along the normals also moves points up and down (under the buttocks the normals point downwards), which makes the hem wavy;
        # where a hanging profile places the point, it keeps the height it had on the body (the profile brings the distance)
        hold = hem_hold(name, pos, profile, L)
        pts[:, 2] = hold * pos[:, 2] + (1 - hold) * pts[:, 2]
    if name == "shirt" and profile is not None:
        pts = relax_on_profile(onto_profile(pts, profile), faces, profile)
    if name == "shorts" and profile is not None:
        pts = shape_shorts(pts, faces, profile[0], profile[1], L)
    if len(faces):
        print(f"{name}: {flipped(pos, pts, faces).sum()} of {len(faces)} faces turned over")
    if extra is not None:
        faces = list(faces) + [[len(pts) + i for i in f] for f in extra[1]]
        pts = np.concatenate([pts, extra[0]])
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
        hang_from_trunk(obj)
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


# Football boot from the sports shoe: the sole is pressed to this thickness (m), studs below it (positions as shares of the sole's length from
# the toe and of its width; radius at the top and bottom, height in m).
BOOT_SOLE = 0.011
BOOT_COLLAR = 0.03       # m above the ankle joint: the top of the boot
STUDS = {"rows": ((0.13, (0.3, 0.7)), (0.27, (0.22, 0.78)), (0.41, (0.25, 0.75)), (0.80, (0.3, 0.7)), (0.92, (0.33, 0.67))),
         "top": 0.0055, "bottom": 0.004, "height": 0.009}


def football_boots(boots, rig):
    """Make a football boot out of the sports shoe: no sock part, a thin sole and studs below it (weights of the nearest sole point)."""
    from mathutils import kdtree
    m = boots.matrix_world
    inv = m.inverted()
    mesh = boots.data
    collar = landmarks(rig)["ankle"] + BOOT_COLLAR                          # the shoe asset has a short sock up the shin: cut it off level
    bm = bmesh.new()
    bm.from_mesh(mesh)
    local_point, local_normal = inv @ Vector((0, 0, collar)), (inv.to_3x3() @ Vector((0, 0, 1))).normalized()
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=local_point, plane_no=local_normal, clear_outer=True)
    bm.to_mesh(mesh)
    bm.free()
    co = np.array([tuple(m @ v.co) for v in mesh.vertices])
    floor = co[:, 2].min()
    sole = co[:, 2] < floor + 0.03
    h = co[:, 2] - floor                                                   # the sole of a sneaker is thick: the lowest 2 cm become BOOT_SOLE, the next cm
    co[:, 2] = floor + np.where(h < 0.02, h * BOOT_SOLE / 0.02, np.where(h < 0.03, BOOT_SOLE + (h - 0.02) * (0.03 - BOOT_SOLE) / 0.01, h))   # stretches to stay joined
    for v, p in zip(mesh.vertices, co):
        v.co = inv @ Vector(p)
    tree = kdtree.KDTree(len(co))
    for i, p in enumerate(co):
        tree.insert(p, i)
    tree.balance()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    deform = bm.verts.layers.deform.verify()
    bm.verts.ensure_lookup_table()
    weights_of = [dict(v[deform]) for v in bm.verts]                       # before the studs change the vertex table
    added = 0
    for sign in (1.0, -1.0):
        foot = sole & (co[:, 0] * sign > 0) & (co[:, 2] < floor + 0.004)
        if foot.sum() < 10:
            continue
        ys, xs = co[foot, 1], co[foot, 0]
        toe, heel = ys.min(), ys.max()                                     # forward is −y
        for share, across in STUDS["rows"]:
            y = toe + share * (heel - toe)
            band = foot & (np.abs(co[:, 1] - y) < 0.01)
            if band.sum() < 2:
                continue
            x0, x1 = co[band, 0].min(), co[band, 0].max()
            for a in across:
                centre = Vector((x0 + a * (x1 - x0), y, floor))
                ret = bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=STUDS["bottom"], radius2=STUDS["top"], depth=STUDS["height"],
                                            matrix=inv @ Matrix.Translation(centre - Vector((0, 0, STUDS["height"] / 2 - 0.001))))
                _, nearest, _ = tree.find(centre)
                weights = weights_of[nearest]
                for v in ret["verts"]:
                    v[deform].clear()
                    for group, w in weights.items():
                        v[deform][group] = w
                added += 1
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.clear()
    material = bpy.data.materials.new("Garment_boots")
    material.use_nodes = True
    mesh.materials.append(material)
    for poly in mesh.polygons:
        poly.material_index = 0
    print(f"football boots: {added} studs, sole pressed to {BOOT_SOLE} m")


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
    L["crotch"] = crotch_height(pos, L)
    f = fields(pos, L)
    made = []
    for name in PAD:
        if name == "boots":            # the boots are a modelled shoe (football_boots), not cut from the foot
            continue
        tubes = tube_parts(name, pos, tri, L)
        p, n, faces = clip(pos, nor, tri, f[name])
        extra = None
        if tubes:
            extra = (np.concatenate([t[0] for t in tubes]), [])
            offset = 0
            for tp, tq in tubes:
                extra[1].extend([[offset + i for i in q] for q in tq])
                offset += len(tp)
        profile = None
        trunk = ~(np.abs(pos[:, 0]) > L["shoulderX"] * 0.95)[tri].any(axis=1)
        if name == "shirt":
            profile = hanging_profile(pos, tri, trunk, L["shoulderZ"] - TUBE["top"], hem_height("shirt", L), PAD["shirt"])
        elif name == "shorts":
            waist, hem, centre_x = L["pelvis"] + 0.1, hem_height("shorts", L), pos[tri].mean(axis=1)[:, 0]
            pelvis = hanging_profile(pos, tri, trunk, waist, L["crotch"] + 0.02, PAD["shorts"])
            legs = [hanging_profile(pos, tri, trunk & (centre_x * sign > 0), L["crotch"] + 0.01, hem, PAD["shorts"], hang=False) for sign in (1.0, -1.0)]
            profile = (pelvis, legs)
        if faces or extra:
            made.append(make_garment(name, p, n, faces, body, rig, L, extra, profile))
    removed = remove_covered(body, L)
    print(f"garments: {', '.join(o.name for o in made)}; body faces removed under the garments: {removed}")
    return made
