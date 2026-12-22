"""The viewer's body mesh per frame: surface at the texels of the video texture (used by tools/looks_observe.py and tools/looks_from_photo.py, data from tools/avatar_bake.py).

The viewer draws each player with a fixed mesh whose points have fixed texture coordinates (web/app/lib/scene/avatar-look.js: body part, polar angle around
the axis, position t along the axis). Here the same mapping is computed backwards: for each texel of the tile the triangle of the mesh that lies
there (once, in the rest pose), and from it per frame the world position and normal of this texel with the viewer's bone matrices (skin weights).
"""
import pickle

import numpy as np


def matrix(elements):
    """THREE.Matrix4.elements (column-major) -> 4 × 4."""
    return np.asarray(elements, float).reshape(4, 4).T


class AvatarMesh:
    def __init__(self, path, segments, tile):
        with open(path, "rb") as f:
            data = pickle.load(f)
        st = data["static"]
        self.frames = data["frames"]
        self.rest = st["position"].reshape(-1, 3).astype(float)
        self.rest_n = st["normal"].reshape(-1, 3).astype(float)
        self.skin_i = st["skinIndex"].reshape(-1, 4).astype(int)
        self.skin_w = st["skinWeight"].reshape(-1, 4).astype(float)
        self.look = st["look"].reshape(-1, 4).astype(float)
        self.wear = np.asarray(st["wear"], float).reshape(-1, 4) if st.get("wear") is not None else None      # clothing fields per point (metres, positive = covered): shirt, shorts, socks, boot
        self.faces = st["index"].reshape(-1, 3).astype(int)
        self.nbones = len(st["bones"])
        self.bone_names = list(st["bones"])
        self.bind = matrix(st["bind"]) if "bind" in st else None
        self.bone_inverses = np.asarray(st["boneInverses"], float).reshape(-1, 4, 4).transpose(0, 2, 1) if "boneInverses" in st else None
        self.tile = tile
        self.to_world = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])   # viewer (y up) -> world of the scene data (z up, measured)
        self._map(segments)

    def _map(self, segments):
        """Per texel of the tile: triangle (3 mesh points) and barycentric coordinates; -1 = no mesh there. `segments` are looks_surface.Segment (tile region `rect`, range `t`)."""
        T = self.tile
        self.tri = np.full((T * T, 3), -1, int)
        self.bary = np.zeros((T * T, 3))
        look = self.look
        angle = np.arctan2(look[:, 1], look[:, 0])
        part = look[:, 3].astype(int)
        for s, seg in enumerate(segments):
            x, y, w, h = seg.rect
            t0, t1 = seg.t
            faces = self.faces[(part[self.faces] == s).all(axis=1)]
            for face in faces:
                a, t = angle[face].copy(), look[face, 2]
                shifts = (0.0,)
                if a.max() - a.min() > np.pi:   # triangle across the seam at ±180°: raise negative angles by 360°
                    a = np.where(a < 0, a + 2 * np.pi, a)
                    shifts = (0.0, 2 * np.pi)
                # Texel centres in the rectangle of the triangle
                u0, u1 = (a.min() + np.pi) / (2 * np.pi) * w, (a.max() + np.pi) / (2 * np.pi) * w
                v0, v1 = (t.min() - t0) / (t1 - t0) * h, (t.max() - t0) / (t1 - t0) * h
                cols = np.arange(int(np.floor(u0 - 0.5)), int(np.ceil(u1 - 0.5)) + 1)
                rows = np.arange(int(np.floor(v0 - 0.5)), int(np.ceil(v1 - 0.5)) + 1)
                if not len(cols) or not len(rows):
                    continue
                cc, rr = np.meshgrid(cols, rows)
                cc, rr = cc.ravel(), rr.ravel()
                ta = (cc + 0.5) / w * 2 * np.pi - np.pi
                tt = t0 + (rr + 0.5) / h * (t1 - t0)
                # A texel in a column outside 0..w-1 belongs to the other side of the seam
                col_in = cc % w
                inside_rows = (rr >= 0) & (rr < h)
                for shift in shifts:
                    pa = ta + shift
                    # Barycentric coordinates in (angle, t)
                    d = (a[1] - a[0]) * (t[2] - t[0]) - (a[2] - a[0]) * (t[1] - t[0])
                    if abs(d) < 1e-12:
                        continue
                    l1 = ((pa - a[0]) * (t[2] - t[0]) - (a[2] - a[0]) * (tt - t[0])) / d
                    l2 = ((a[1] - a[0]) * (tt - t[0]) - (pa - a[0]) * (t[1] - t[0])) / d
                    l0 = 1 - l1 - l2
                    ok = (l0 >= -1e-9) & (l1 >= -1e-9) & (l2 >= -1e-9) & inside_rows
                    for k in np.flatnonzero(ok):
                        at = (y + rr[k]) * T + x + col_in[k]
                        if self.tri[at, 0] < 0:
                            self.tri[at] = face
                            self.bary[at] = (l0[k], l1[k], l2[k])
        self.covered = self.tri[:, 0] >= 0

    def posed(self, f, entity):
        """Mesh points (V, 3) and normals in frame f for the figure `entity`, in the world of the scene data; None if the figure is not drawn there."""
        fr = self.frames.get(f)
        if fr is None or entity not in fr:
            return None
        d = fr[entity].copy()
        d["bones"] = d["bones"][:self.nbones * 16]
        return skin_surface(self.rest, self.rest_n, self.skin_i, self.skin_w, d, self.to_world)

    def points(self, f, entity, index):
        """World points and normals (len(index), 3) at the texels `index` (tile numbers); NaN where the mesh has no texel or the figure is missing."""
        out = self.posed(f, entity)
        if out is None:
            return None
        pos, nor = out
        tri, bary = self.tri[index], self.bary[index]
        ok = tri[:, 0] >= 0
        safe = np.where(ok[:, None], tri, 0)
        p = (pos[safe] * bary[..., None]).sum(axis=1)
        n = (nor[safe] * bary[..., None]).sum(axis=1)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        p[~ok] = np.nan
        n[~ok] = np.nan
        return p, n

    def texel_wear(self, index):
        """Clothing fields (shirt, shorts, socks, boot; metres, positive = covered) at the texels `index`; NaN where the mesh has no texel; None without data in the mesh."""
        if self.wear is None:
            return None
        tri, bary = self.tri[index], self.bary[index]
        ok = tri[:, 0] >= 0
        out = (self.wear[np.where(ok[:, None], tri, 0)] * bary[..., None]).sum(axis=1)
        out[~ok] = np.nan
        return out

    def joints(self):
        """Joints of the rest pose (metres, bind world: y up, +z forward, left = +x) by bone name."""
        return {n: np.linalg.inv(self.bone_inverses[i])[:3, 3] for i, n in enumerate(self.bone_names)}

    def rest_points(self, index):
        """Points and normals (len(index), 3) at the texels `index` in the rest pose; NaN where the mesh has no texel."""
        world = (np.concatenate([self.rest, np.ones((len(self.rest), 1))], axis=1) @ self.bind.T)[:, :3]
        normal = self.rest_n @ self.bind[:3, :3].T
        tri, bary = self.tri[index], self.bary[index]
        ok = tri[:, 0] >= 0
        safe = np.where(ok[:, None], tri, 0)
        p = (world[safe] * bary[..., None]).sum(axis=1)
        n = (normal[safe] * bary[..., None]).sum(axis=1)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        p[~ok] = np.nan
        n[~ok] = np.nan
        return p, n


def skin_surface(rest: np.ndarray, rest_n: np.ndarray, skin_i: np.ndarray, skin_w: np.ndarray,
                 d: dict, to_world: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Transform a weighted surface and its normals from the bind pose into the pitch frame."""
    mw, bind, bind_inv = matrix(d["mw"]), matrix(d["bind"]), matrix(d["bindInv"])
    bones = d["bones"].reshape(-1, 4, 4).transpose(0, 2, 1)
    v = np.concatenate([rest, np.ones((len(rest), 1))], axis=1) @ bind.T   # (V, 4)
    skinned = np.zeros_like(v)
    n = rest_n @ bind[:3, :3].T
    skinned_n = np.zeros_like(n)
    for k in range(4):
        m = bones[skin_i[:, k]]               # (V, 4, 4)
        w = skin_w[:, k][:, None]
        skinned += w * np.einsum("vij,vj->vi", m, v)
        skinned_n += w * np.einsum("vij,vj->vi", m[:, :3, :3], n)
    world = (skinned @ bind_inv.T @ mw.T)[:, :3]
    normal = skinned_n @ (mw @ bind_inv)[:3, :3].T
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)
    return world @ to_world.T, normal @ to_world.T
