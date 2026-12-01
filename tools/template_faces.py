"""Standard faces as morph targets of the template body (019 T066a, owner decision 3; run inside Blender by tools/template_blender.py).

Each standard face (tools/template_presets.json `standardFaces`: MakeHuman face targets with moderate weights, none tied to origin) is
loaded onto the MakeHuman base mesh, its displacement against the base shape is kept, and its head shape is measured as the video
measures it (tools/face_video.py): width of the head at the eyes / twice the distance from the eyes to the crown. After the export copy
(helper geometry removed, garments cut out) every body vertex finds its base vertex again by position, and the body gets one morph target
`face_<name>` per face; the viewer sets one weight to 1 (tools/face_standard.py picks it). The eyebrows, eyes and lashes stay as fitted to
the base shape: the weights are kept moderate so they still sit on the face.
"""
import numpy as np
from mathutils import Matrix, kdtree

MATCH = 1e-4        # m: a body vertex of the export copy is the base vertex at this distance
EYE_BAND = 0.01     # m: half height of the band at the eyes in which the head width is measured


def _mix(obj):
    """Vertex positions (n, 3) of the current shape-key mix, object space."""
    key = obj.shape_key_add(name="_face_mix", from_mix=True)
    co = np.empty(len(obj.data.vertices) * 3)
    key.data.foreach_get("co", co)
    obj.shape_key_remove(key)
    return co.reshape(-1, 3)


def capture(target_service, basemesh, faces):
    """(base positions, {face: displacement (n, 3)}) of the base mesh: each face's targets loaded with their weights, then removed."""
    base, out = _mix(basemesh), {}
    for name, targets in faces.items():
        keys = []
        for target, weight in targets.items():
            path = target_service.target_full_path(target)
            if path is None:
                raise RuntimeError(f"standard face {name}: target {target} not found")
            keys.append(target_service.load_target(basemesh, path, weight=float(weight), name=f"_face_{name}_{target}"))
        out[name] = _mix(basemesh) - base
        for key in keys:
            basemesh.shape_key_remove(key)
    return base, out


def head_shape(positions, head, eye_z):
    """Width of the head at the eyes / head height, with the head height twice the eyes-to-crown distance (as tools/face_video.py)."""
    p = positions[head]
    band = p[np.abs(p[:, 2] - eye_z) < EYE_BAND]
    crown = float(p[:, 2].max())
    return float(np.ptp(band[:, 0])) / (2.0 * (crown - eye_z))


def measure(basemesh, eyes, base, deltas):
    """{"base": shape, face: shape}: head vertices by the base mesh's head group, eye height from the eye proxy (object space of the
    base mesh)."""
    group = basemesh.vertex_groups.get("head")
    if group is None:
        raise RuntimeError("the base mesh has no head vertex group")
    head = np.array([v.index for v in basemesh.data.vertices if any(g.group == group.index and g.weight > 0.5 for g in v.groups)])
    to_base = basemesh.matrix_world.inverted() @ eyes.matrix_world
    eye_z = float(np.mean([(to_base @ v.co).z for v in eyes.data.vertices]))
    out = {"base": round(head_shape(base, head, eye_z), 4)}
    for name, d in deltas.items():
        out[name] = round(head_shape(base + d, head, eye_z), 4)
    return out


def apply(body, base, deltas, to_base=Matrix.Identity(4)):
    """Adds the morph targets face_<name> to the export body; returns (matched vertices, moved base vertices)."""
    n = len(body.data.vertices)
    co = np.empty(n * 3)
    body.data.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    probe = np.array([to_base @ v.co for v in body.data.vertices])
    moved = np.flatnonzero(np.any(np.abs(np.stack(list(deltas.values()))) > 1e-7, axis=(0, 2)))
    tree = kdtree.KDTree(len(moved))
    for i in moved:
        tree.insert(base[i], int(i))
    tree.balance()
    match = np.full(n, -1)
    for v in range(n):
        found = tree.find(probe[v])
        if found[1] is not None and found[2] < MATCH:
            match[v] = found[1]
    if body.data.shape_keys is None:
        body.shape_key_add(name="Basis")
    ok = match >= 0
    linear = np.array(to_base.inverted().to_3x3())
    for name, d in deltas.items():
        key = body.shape_key_add(name=f"face_{name}", from_mix=False)
        shifted = co.copy()
        shifted[ok] += d[match[ok]] @ linear.T
        key.data.foreach_set("co", shifted.ravel())
        key.value = 0.0
    return int(ok.sum()), len(moved)
