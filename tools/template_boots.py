"""Football boots of the template figure, made from the sports shoe asset (runs inside Blender, called by tools/template_blender.py)."""

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from template_garments import landmarks

# Football boot from the sports shoe: the sole is pressed to this thickness (m), studs below it (positions as shares of the sole's length from
# the toe and of its width; radius at the top and bottom, height in m).
BOOT_SOLE = 0.011
BOOT_COLLAR = 0.03       # m above the ankle joint: the top of the boot
# The shoe asset is fitted to the body to within a few mm: on the adult presets the foot comes through the boot wall by up to 3 mm at the ankle and the
# instep. The boot (above its sole, over 2 to 4 cm above the floor) stands this far further out along its normals (m).
BOOT_INFLATE = 0.005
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
    nor = np.array([tuple(m.to_3x3() @ v.normal) for v in mesh.vertices])
    nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-9)
    co += nor * (BOOT_INFLATE * np.clip((h - 0.02) / 0.02, 0.0, 1.0))[:, None]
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
