"""Hanging profiles of the template's garments: radius tables built from horizontal slices of the body, and moving points onto them
(numpy only; used by tools/template_garments.py inside Blender and by its tests outside).

A hanging profile describes a garment that falls from the body like a tube (the lower shirt, the shorts): for each height below its top a
centre and a radius per angle around it, and how much the garment follows the profile instead of the body (blend).
"""

import numpy as np

# The lower shirt hangs like a tube: from TUBE_TOP below the shoulder joint down to the hem, built from horizontal slices of the body (m, counts).
TUBE = {"top": 0.12, "blend": 0.1, "step": 0.008, "angles": 128, "flare": 0.004, "flareHeight": 0.06, "smoothAround": 8, "smoothAlong": 60}
# A hanging profile stays at most this far inside its unsmoothed form (m), lifted back in this many rounds (hanging_profile).
PROFILE_SLACK = 0.002
# A hanging garment comes back in below a bulge by at most this much per metre of height (the shirt under the shoulder blades and the chest).
HANG_TAPER = 0.12
PROFILE_LIFT = 30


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
    the profile. Points the profile does not hold (above its blend) stay; where it blends in, a point goes only its share of the way (each
    pass pulls it further, so the blend would end in a ledge as wide as the whole distance)."""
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
    return pts + w[:, None] * (p - pts)


def hanging_profile(pos, tri, keep, top, bottom, pad, hang=True, flare=True):
    """Radius table of a hanging garment from `top` down to `bottom`: convex hull of each slice, smoothed; with
    `hang` it falls from bulges and comes back in by HANG_TAPER at most, around one upright axis (radii around an axis that follows the
    slices added its way to the hips to the bulge of the shoulders: the shirt stood off the back by 10 cm at the hem);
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
    if hang:
        centres[:] = centres.mean(axis=0)
        for i, z in enumerate(zs):
            hp = convex_hull(slice_segments(pos, tri_k, z).reshape(-1, 2))
            hull[i] = ray_radius(centres[i], angles, np.stack([hp, np.roll(hp, -1, axis=0)], axis=1)) if len(hp) >= 3 else hull[i - 1]
        for i in range(1, len(zs)):
            hull[i] = np.maximum(hull[i], hull[i - 1] - HANG_TAPER * (zs[i - 1] - zs[i]))
    for _ in range(TUBE["smoothAlong"]):
        centres[1:-1] = 0.25 * centres[:-2] + 0.5 * centres[1:-1] + 0.25 * centres[2:]
    radius = np.array(hull) + pad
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
