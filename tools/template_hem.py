"""The shirt's hem follows the legs (runs inside Blender, called by tools/template_garments.py).

Owner, 2026-12-03: when walking, the shorts legs came through the shirt. The shirt hung from the trunk alone (hang_from_trunk moves all
its leg weights to the pelvis), so a rising thigh carried the shorts leg forward and up while the hem above it stayed put; measured on a
walking player, 37-56 % of the shorts just under the hem came out in front of it. Games rig long tops the same way as here: near the hem the
shirt keeps part of the body's leg weights, so the thigh lifts the hem. Over HEM_RISE above its local hem (per direction around the trunk, the
hem hangs lower at the sides) the share of the leg weights kept grows to HEM_LEGS at the hem; the weights there are then smoothed over the
surface (Blender's Smooth Vertex Weights) so the hem does not split between the legs. The shorts under the shirt take the shirt's weights in
the viewer (web/app/lib/scene/garment-tuck.ts), so both layers move together.
"""
import numpy as np

# m above the local hem over which the legs' share fades in.
HEM_RISE = 0.10
# Share of the body's leg weights the shirt keeps at the hem itself (0: hem on the pelvis alone, as before).
HEM_LEGS = 0.7
# Directions around the trunk for the local hem height.
SECTORS = 72
# Height above the lowest shirt point whose points give the trunk's centre (m).
CENTRE_BAND = 0.10
# Smooth Vertex Weights over the hem zone and SMOOTH_MARGIN above it: factor and repeats. With 10 repeats the hem halves still followed one leg
# each (a notch between the legs, through which the inside showed).
SMOOTH = (0.5, 80)
SMOOTH_MARGIN = 0.05


def above_hem(points):
    """Height of each point (z up) above the shirt's hem in its direction around the trunk (m)."""
    points = np.asarray(points, float)
    low = points[:, 2] < points[:, 2].min() + CENTRE_BAND
    centre = points[low, :2].mean(axis=0)
    angle = np.arctan2(points[:, 1] - centre[1], points[:, 0] - centre[0])
    sector = ((angle + np.pi) / (2 * np.pi) * SECTORS).astype(int) % SECTORS
    hem = np.full(SECTORS, np.inf)
    np.minimum.at(hem, sector, points[:, 2])
    return points[:, 2] - hem[sector]


def trunk_share(points):
    """Share of each point's leg weights that goes to the pelvis: 1 from HEM_RISE above the hem, 1 - HEM_LEGS at the hem."""
    rise = np.clip(1 - above_hem(points) / HEM_RISE, 0.0, 1.0)
    return 1 - HEM_LEGS * rise ** 2


def hem_zone(points):
    """Points whose weights are smoothed: the hem zone and SMOOTH_MARGIN above it."""
    return above_hem(points) <= HEM_RISE + SMOOTH_MARGIN


def smooth_hem(obj, zone):
    """Blender's Smooth Vertex Weights (all groups) over the vertices in `zone`, then normalised there; obj must be the active object."""
    import bpy
    mesh = obj.data
    mesh.polygons.foreach_set("select", [False] * len(mesh.polygons))
    mesh.edges.foreach_set("select", [False] * len(mesh.edges))
    mesh.vertices.foreach_set("select", [bool(z) for z in zone])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="VERT")
    bpy.ops.object.vertex_group_smooth(group_select_mode="ALL", factor=SMOOTH[0], repeat=SMOOTH[1])
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    bpy.ops.object.mode_set(mode="OBJECT")
