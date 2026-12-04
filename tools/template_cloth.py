"""Cloth meshes of the shirt and the shorts (feature 025; runs inside Blender, called by tools/template_garments.py).

The viewer moves the kit with game-style cloth (Jolt soft bodies, web/app/lib/scene/cloth/): each point of a coarse cloth mesh follows its
skinned place and may leave it by at most its maximum distance; the render garment is bound to the cloth mesh. The cloth mesh is cut from the
unsubdivided body with the same fields and hanging profiles as the render garment (one layer, no thickness); the body's quads of 2-3 cm make it
regular without remeshing. Points close to a garment's edge are moved onto it before the cut, so the cut leaves no slivers.

Per point the mesh carries the render garment's skin weights, `_MAXDIST` (m: 0 on the held parts, rising along the surface to the hem, the
sleeve ends and the shorts legs) and, on the shorts, `_COVERED` (1 where the shirt covers them at rest, 0 from TUCK_FADE below the shirt's hem).
"""
import heapq

import numpy as np

# Maximum distance at the free edge (m) and the length along the surface over which it ramps up from 0 (m). The owner asked for a slight
# swing; twice these let the fabric flap and crumple on the coarse cloth mesh (2026-12-04).
MAX_DISTANCE = {"hem": (0.02, 0.15), "sleeve": (0.015, 0.08), "cuff": (0.0075, 0.06), "shortsLeg": (0.015, 0.12)}
# m of field value: body points this close to a garment's edge are moved onto it before the cut (no slivers along the edge). Two cut points on
# the edges of a 45° corner lie 0.77 times their distance from the corner apart, so this keeps the cut's edges above MIN_EDGE.
SNAP = 0.008
# The shorts are covered by the shirt above its hem, fading out over this height below it (m; garment-tuck.ts FADE).
TUCK_FADE = 0.03
# Mesh quality of a cloth mesh (data-model): shortest edge (m), smallest angle (degrees), most moving points.
MIN_EDGE = 0.005
MIN_ANGLE = 10.0
MAX_MOVING = 1000
# Cloth meshes: (node name, garment the shape follows, field, sleeves).
CLOTH = (("Cloth_shirt", "shirt", "shirt", "short"), ("Cloth_shirtLong", "shirt", "shirtLong", "long"), ("Cloth_shorts", "shorts", "shorts", None))


def snap(f, width=SNAP):
    """Field values within `width` of the edge set to 0: those points lie on the cut, which then passes no point closer than `width`."""
    f = np.asarray(f, float).copy()
    f[np.abs(f) < width] = 0.0
    return f


def weld(pos, nor, faces, tolerance=1e-7):
    """Points at the same place merged, faces that lost a corner dropped, unused points removed: (positions, normals, faces)."""
    pos = np.asarray(pos, float)
    key = np.round(pos / max(tolerance, 1e-12)).astype(np.int64)
    _, first, inverse = np.unique(key, axis=0, return_index=True, return_inverse=True)
    order = np.argsort(first)                          # keep the points in the order they came
    rank = np.empty_like(order)
    rank[order] = np.arange(len(order))
    first, inverse = first[order], rank[inverse.ravel()]
    tri = inverse[np.asarray(faces, np.int64).reshape(-1, 3)]
    tri = tri[(tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 0] != tri[:, 2])]
    used = np.unique(tri)
    remap = np.full(len(first), -1, np.int64)
    remap[used] = np.arange(len(used))
    return pos[first][used], np.asarray(nor, float)[first][used], remap[tri]


def collapse_short(pts, faces, min_edge=MIN_EDGE, rounds=20):
    """Edges shorter than `min_edge` collapsed (the body mesh has fine detail at the chest and the crotch, too fine for the cloth): the two
    points become one, at a boundary point when one of them is on the boundary, else at their middle. Returns (points, faces, kept), kept the
    index of the old point each new point came from."""
    pts, faces = np.asarray(pts, float).copy(), np.asarray(faces, np.int64).reshape(-1, 3).copy()
    for _ in range(rounds):
        edges, uses = edges_of(faces)
        length = np.linalg.norm(pts[edges[:, 0]] - pts[edges[:, 1]], axis=1)
        order = np.argsort(length)
        order = order[length[order] < min_edge]
        if not len(order):
            break
        neighbours = [set() for _ in range(len(pts))]
        edge_links = {}
        for tri in faces:
            for k in range(3):
                a, b, opposite = int(tri[k]), int(tri[(k + 1) % 3]), int(tri[(k + 2) % 3])
                neighbours[a].add(b)
                neighbours[b].add(a)
                edge_links.setdefault((min(a, b), max(a, b)), []).append(opposite)
        boundary = np.zeros(len(pts), bool)
        boundary[edges[uses == 1].ravel()] = True
        target, taken = np.arange(len(pts)), np.zeros(len(pts), bool)
        for e in order:
            a, b = edges[e]
            if taken[a] or taken[b]:
                continue
            edge = (int(a), int(b))
            opposite = edge_links.get(edge, [])
            # The link condition preserves the local manifold: common neighbours of
            # the endpoints must be exactly the opposite corners of incident faces.
            if len(opposite) != uses[e] or len(set(opposite)) != len(opposite) or neighbours[a] & neighbours[b] != set(opposite):
                continue
            taken[a] = taken[b] = True
            if boundary[b] and not boundary[a]:
                a, b = b, a
            elif boundary[a] == boundary[b]:
                pts[a] = 0.5 * (pts[a] + pts[b])
            target[b] = a
        faces = target[faces]
        faces = faces[(faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])]
    used = np.unique(faces)
    remap = np.full(len(pts), -1, np.int64)
    remap[used] = np.arange(len(used))
    return pts[used], remap[faces], used


def _angles(pts, tri):
    """Corner angles (degrees, (n, 3)) of the triangles."""
    out = np.empty((len(tri), 3))
    for k in range(3):
        u, v = pts[tri[:, (k + 1) % 3]] - pts[tri[:, k]], pts[tri[:, (k + 2) % 3]] - pts[tri[:, k]]
        cos = (u * v).sum(axis=1) / np.maximum(np.linalg.norm(u, axis=1) * np.linalg.norm(v, axis=1), 1e-12)
        out[:, k] = np.degrees(np.arccos(np.clip(cos, -1.0, 1.0)))
    return out


def flip_thin(pts, faces, min_angle=MIN_ANGLE, rounds=10):
    """Thin triangles (a corner under `min_angle`) whose longest edge is shared: that edge flipped to the other diagonal of the two
    triangles' quad when it raises their smallest angle and folds nothing."""
    pts, faces = np.asarray(pts, float), np.asarray(faces, np.int64).reshape(-1, 3).copy()
    normal = lambda t: np.cross(pts[t[1]] - pts[t[0]], pts[t[2]] - pts[t[0]])      # noqa: E731
    for _ in range(rounds):
        owner = {}
        for f, t in enumerate(faces):
            for k in range(3):
                owner[(t[k], t[(k + 1) % 3])] = f
        angles = _angles(pts, faces)
        flipped, changed = np.zeros(len(faces), bool), False
        for f in np.argsort(angles.min(axis=1)):
            if angles[f].min() >= min_angle or flipped[f]:
                continue
            k = int(np.argmax(angles[f]))                    # the corner opposite the longest edge
            c, a, b = faces[f][k], faces[f][(k + 1) % 3], faces[f][(k + 2) % 3]
            g = owner.get((b, a))
            if g is None or flipped[g]:
                continue
            d = next(v for v in faces[g] if v not in (a, b))
            new = np.array([[a, d, c], [d, b, c]])
            old_n = normal(faces[f]) + normal(faces[g])
            if any(normal(t) @ old_n <= 0 for t in new):
                continue
            if _angles(pts, new).min() <= min(angles[f].min(), _angles(pts, faces[[g]]).min()):
                continue
            faces[f], faces[g] = new
            flipped[f] = flipped[g] = changed = True
        if not changed:
            break
    return faces


def edges_of(faces):
    """Unique edges (n, 2) of a triangle mesh, smaller index first, and how many faces use each."""
    tri = np.asarray(faces, np.int64).reshape(-1, 3)
    e = np.sort(np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]), axis=1)
    edges, uses = np.unique(e, axis=0, return_counts=True)
    return edges, uses


def quality(pts, faces, label=None):
    """Shortest edge (m) and smallest corner angle (degrees); when labelled, enforce moving-mesh limits."""
    pts = np.asarray(pts, float)
    tri = np.asarray(faces, np.int64).reshape(-1, 3)
    edges, _ = edges_of(tri)
    shortest = float(np.linalg.norm(pts[edges[:, 0]] - pts[edges[:, 1]], axis=1).min())
    smallest = float(_angles(pts, tri).min())
    if label is not None and (shortest < MIN_EDGE or smallest < MIN_ANGLE):
        raise RuntimeError(f"{label}: moving mesh quality is {shortest * 1000:.1f} mm / {smallest:.1f} deg; "
                           f"minimum is {MIN_EDGE * 1000:.1f} mm / {MIN_ANGLE:.1f} deg")
    return shortest, smallest


def boundary_loops(count, faces):
    """The open edges of the mesh grouped into connected loops: a list of point index arrays."""
    edges, uses = edges_of(faces)
    open_edges = edges[uses == 1]
    parent = np.arange(count)

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for a, b in open_edges:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    points = np.unique(open_edges)
    groups = {}
    for p in points:
        groups.setdefault(find(p), []).append(p)
    return [np.array(sorted(g)) for g in groups.values()]


def geodesic(pts, faces, sources):
    """Distance along the mesh edges (m) from the nearest source point, per point (inf where unreachable)."""
    pts = np.asarray(pts, float)
    edges, _ = edges_of(faces)
    length = np.linalg.norm(pts[edges[:, 0]] - pts[edges[:, 1]], axis=1)
    adjacency = [[] for _ in range(len(pts))]
    for (a, b), w in zip(edges, length):
        adjacency[a].append((b, w))
        adjacency[b].append((a, w))
    dist = np.full(len(pts), np.inf)
    heap = [(0.0, int(s)) for s in sources]
    for _, s in heap:
        dist[s] = 0.0
    heapq.heapify(heap)
    while heap:
        d, v = heapq.heappop(heap)
        if d > dist[v]:
            continue
        for u, w in adjacency[v]:
            if d + w < dist[u]:
                dist[u] = d + w
                heapq.heappush(heap, (d + w, u))
    return dist


def free_edges(pts, loops, garment):
    """Which boundary loops are free edges, as {loop index: region}: the shirt's hem (lowest loop) and sleeve ends (the loops furthest out to
    the sides), the shorts' leg ends (the two lowest loops); the collar and the waistband stay held. Axes: x to the side, z up."""
    pts = np.asarray(pts, float)
    centres = [pts[loop].mean(axis=0) for loop in loops]
    order = sorted(range(len(loops)), key=lambda i: centres[i][2])
    if garment == "shorts":
        return {i: "shortsLeg" for i in order[:2]}
    out = {order[0]: "hem"}
    sides = sorted((i for i in range(len(loops)) if i != order[0]), key=lambda i: -abs(centres[i][0]))[:2]
    for i in sides:
        if abs(centres[i][0]) > 0.5 * np.abs(pts[:, 0]).max():
            out[i] = "sleeve"
    return out


def ramp(distance, value, length):
    """Maximum distance at `distance` (m along the surface) from a free edge: `value` at the edge, 0 from `length` on, smooth in between."""
    t = np.clip(1.0 - np.asarray(distance, float) / length, 0.0, 1.0)
    return value * t * t * (3 - 2 * t)


def max_distance(pts, faces, garment, sleeves=None, covered=None):
    """_MAXDIST per point (m): the largest ramp of the free edges; 0 where the shorts are covered by the shirt (they follow its cloth)."""
    loops = boundary_loops(len(pts), faces)
    out = np.zeros(len(pts))
    for i, region in free_edges(pts, loops, garment).items():
        key = "cuff" if region == "sleeve" and sleeves == "long" else region
        out = np.maximum(out, ramp(geodesic(pts, faces, loops[i]), *MAX_DISTANCE[key]))
    if covered is not None:
        out *= 1.0 - np.asarray(covered, float)
    return out


def hem_heights(shirt_points, sectors=72, band=0.10):
    """The shirt's hem per direction around the trunk: (centre (2,), lowest height per sector). Axes: x, y horizontal, z up."""
    shirt_points = np.asarray(shirt_points, float)
    low = shirt_points[:, 2] < shirt_points[:, 2].min() + band
    centre = shirt_points[low, :2].mean(axis=0)
    sector = _sector(shirt_points, centre, sectors)
    hem = np.full(sectors, np.inf)
    np.minimum.at(hem, sector, shirt_points[:, 2])
    hem[~np.isfinite(hem)] = shirt_points[:, 2].min()
    return centre, hem


def _sector(points, centre, sectors):
    angle = np.arctan2(points[:, 1] - centre[1], points[:, 0] - centre[0])
    return ((angle + np.pi) / (2 * np.pi) * sectors).astype(int) % sectors


def covered(points, shirt_points, fade=TUCK_FADE):
    """_COVERED per point: 1 at and above the shirt's hem in the point's direction, 0 from `fade` below it, smooth in between."""
    points = np.asarray(points, float)
    centre, hem = hem_heights(shirt_points)
    below = hem[_sector(points, centre, len(hem))] - points[:, 2]
    t = np.clip(1.0 - below / fade, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def build(body, rig, L, low, fields, clip, shape, garments):
    """The cloth mesh objects (Cloth_shirt, Cloth_shirtLong, Cloth_shorts), skinned like their render garments and parented to the rig.
    low: (positions, normals, triangles) of the unsubdivided body; fields, clip: template_garments'; shape(garment, pos, nor, faces, sleeves)
    gives the shaped points; garments: {node name: render garment object}."""
    import bpy
    pos, nor, tri = low
    field = fields(pos, L)
    made = {}
    shirt = garments.get("Garment_shirt")
    shirt_points = np.array([tuple(shirt.matrix_world @ v.co) for v in shirt.data.vertices]) if shirt else None
    for label, garment, name, sleeves in CLOTH:
        source = garments.get(f"Garment_{name}")
        if source is None:
            continue
        p, n, faces = clip(pos, nor, tri, snap(field[name]))
        p, n, faces = weld(p, n, np.array(faces).reshape(-1, 3))
        pts = shape(garment, p, n, faces.tolist(), sleeves)
        for _ in range(2):                                  # the profiles squeeze points together in the body's hollows; a flip may
            pts, faces, _ = collapse_short(pts, faces)      # leave a short diagonal
            faces = flip_thin(pts, faces)
        shortest, smallest = quality(pts, faces)
        cover = covered(pts, shirt_points) if garment == "shorts" and shirt_points is not None else None
        reach = max_distance(pts, faces, garment, sleeves, cover)
        moving = int((reach > 0).sum())
        free = faces[(reach[faces] > 0).any(axis=1)]
        free_edge, free_angle = quality(pts, free) if len(free) else (np.inf, 180.0)
        print(f"{label}: {len(pts)} points ({moving} moving), {len(faces)} triangles, shortest edge {shortest * 1000:.1f} mm, "
              f"smallest angle {smallest:.1f} deg; where it moves: {free_edge * 1000:.1f} mm, {free_angle:.1f} deg")
        if moving > MAX_MOVING:
            raise RuntimeError(f"{label}: {moving} moving points, more than {MAX_MOVING}")
        if len(free):
            quality(pts, free, label=label)
        made[label] = _cloth_object(bpy, label, pts, faces, source, rig, reach, cover)
    return list(made.values())


def _cloth_object(bpy, label, pts, faces, source, rig, reach, cover):
    """Mesh object of a cloth mesh: weights of its render garment (nearest face), attributes, armature modifier, parented to the rig."""
    mesh = bpy.data.meshes.new(label)
    mesh.from_pydata([tuple(p) for p in pts], [], faces.tolist())
    mesh.validate()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(label, mesh)
    bpy.context.scene.collection.objects.link(obj)
    for group in source.vertex_groups:
        obj.vertex_groups.new(name=group.name)
    for o in bpy.context.selected_objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    transfer = obj.modifiers.new("weights", "DATA_TRANSFER")
    transfer.object = source
    transfer.use_vert_data = True
    transfer.data_types_verts = {"VGROUP_WEIGHTS"}
    transfer.vert_mapping = "POLYINTERP_NEAREST"
    transfer.layers_vgroup_select_src = "ALL"
    transfer.layers_vgroup_select_dst = "NAME"
    bpy.ops.object.modifier_apply(modifier=transfer.name)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    for key, values in (("_MAXDIST", reach), ("_COVERED", cover)):
        if values is None:
            continue
        attribute = mesh.attributes.new(key, "FLOAT", "POINT")
        attribute.data.foreach_set("value", np.asarray(values, np.float32))
    obj.parent = rig
    arm = obj.modifiers.new("armature", "ARMATURE")
    arm.object = rig
    return obj
