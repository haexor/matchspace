"""The terms of the body collision problem of one window (feature 026, research R4): residuals and their sparse Jacobian.

The unknowns are corrections of every joint but the pelvis in the frames of a window that may move (the window's ends stay; tools/
collision_solver.py chooses them). The terms:
- overlap: per frame and pair of segments of two parts that may not touch, how far they lie in each other beyond the target;
- bone length: each bone's length minus its length before the correction;
- closeness: the correction itself, weighted higher at the trunk and head than at hands and feet (the limbs give way first), and
  higher for a standing foot (the swinging leg gives way first);
- smoothness: first and second differences of the correction over time, also against the fixed frames at the window's ends;
- standing feet: within a stand ankle, heel and toe share one correction, horizontal only (a hard condition: one unknown per stand
  and horizontal axis; tools/collision_solver.py solves these few unknowns apart from the banded rest); a stand that reaches past a
  fixed end of the window does not move at all;
- rigid feet: heel and toe keep their place against the ankle (the foot moves as a whole);
- joint limits: how far the pose lies outside the joint limits of the pose chain (its distance to the limited pose, beyond what the pose
  without correction already has), so that the solve stays inside them instead of having them clamp its result afterwards.
The overlap rows are differentiated through the body model's placement by finite differences of the segment ends (any joint may move a
segment: limb frames, trunk and head depend on several joints), then analytically through the closest points; the limit rows likewise
through the limits.
Tests: tests/test_collision_solver.py.
"""
import numpy as np
from scipy import sparse

import body_model
from segment_geometry import segment_distance_candidates
from synth_poses import I, NAMES, PARENT

BONES = [(I[n], I[PARENT[n]]) for n in NAMES if n != "pelvis"]
TRUNK = ("neck", "head", "nose", "lShoulder", "rShoulder", "lHip", "rHip")
MIDDLE = ("lElbow", "rElbow", "lKnee", "rKnee")
FOOT = {side: [I[side + n] for n in ("Ankle", "Heel", "Toe")] for side in "lr"}
STEP = 1e-4             # m: finite difference step for the segment ends and the limits


def closeness_weights(trunk, middle, ends):
    """Weight of each joint's correction (pelvis included, it never moves): trunk and head, elbows and knees, hands and feet."""
    return np.array([trunk if n in TRUNK else middle if n in MIDDLE else ends for n in NAMES])


def movable(model, parts):
    """The joints a window moves for the given parts: the limb joints below the trunk (elbow and wrist, knee, ankle, heel and toe) of the
    limbs among the parts, and every joint that hangs below them, so that bones keep their lengths. Trunk and head stay: the limbs give
    way (and a window with the trunk's joints free has three times the unknowns per frame)."""
    names = set()
    for p in parts:
        part = model["parts"][p]
        if "from" in part:
            names |= {n for n in (part["from"], part["to"]) if n not in TRUNK}
    grew = True
    while grew:
        more = {n for n in NAMES if PARENT.get(n) in names} - names
        names |= more
        grew = bool(more)
    return np.array(sorted(I[n] for n in names), int)


def ends_of(model, joints, k):
    """Both ends of every segment of the placed model (T, S, 2, 3)."""
    placed = body_model.place(model, joints, k)
    return np.stack([placed.start, placed.end], axis=2)


def segment_rows(model, joints, k, pairs, near):
    """(frame, segment, segment) of the segment pairs of the given part pairs that come within `near` of touching in a frame (depth >
    -near). These are the overlap rows of the problem."""
    placed = body_model.place(model, joints, k)
    a, b = [], []
    for p, q in pairs:
        for i in np.flatnonzero(placed.part == p):
            for j in np.flatnonzero(placed.part == q):
                a.append(i)
                b.append(j)
    a, b = np.asarray(a, int), np.asarray(b, int)
    T = len(joints)
    f = np.repeat(np.arange(T), len(a))
    i, j = np.tile(a, T), np.tile(b, T)
    depth = row_depths(placed.start, placed.end, placed.radius, f, i, j)[0]
    keep = depth > -near
    return f[keep], i[keep], j[keep]


def row_depths(start, end, radius, f, i, j):
    """Depth of the rows (frame f, segments i and j): radii at the deepest closest points minus their distance, with the shares s, t
    along both axes and the unit vector from the point on j to the point on i (zero where they coincide)."""
    p0, p1, q0, q1 = start[f, i], end[f, i], start[f, j], end[f, j]
    candidates, d = segment_distance_candidates(p0, p1, q0, q1)
    best = np.full(len(f), -np.inf)
    s_best, t_best, n_best = np.zeros(len(f)), np.zeros(len(f)), np.zeros((len(f), 3))
    for cp, cq in candidates:
        gap = cp - cq
        dist = np.linalg.norm(gap, axis=-1)
        s, t = body_model._share(cp, p0, p1), body_model._share(cq, q0, q1)
        r = radius[i, 0] + s * (radius[i, 1] - radius[i, 0]) + radius[j, 0] + t * (radius[j, 1] - radius[j, 0])
        depth = np.where(dist <= d + 1e-9, r - dist, -np.inf)
        take = depth > best
        best = np.where(take, depth, best)
        s_best, t_best = np.where(take, s, s_best), np.where(take, t, t_best)
        n_best = np.where(take[:, None], gap / np.maximum(dist, 1e-9)[:, None], n_best)
    flat = np.linalg.norm(n_best, axis=-1) < 0.5          # axes cross: push the segments' middles apart
    if flat.any():
        mid = (p0 + p1 - q0 - q1)[flat] / 2
        n_best[flat] = mid / np.maximum(np.linalg.norm(mid, axis=-1, keepdims=True), 1e-9)
    return best, s_best, t_best, n_best


def _runs(mask):
    """Runs [start, end) in which mask is true."""
    edges = np.flatnonzero(np.diff(np.r_[0, mask.astype(int), 0]))
    return list(zip(edges[::2], edges[1::2]))


def difference_operator(n, order):
    """First (order 1) or second (order 2) differences over n frames, as a sparse (n - order, n) matrix."""
    if order == 1:
        return sparse.diags([-np.ones(n - 1), np.ones(n - 1)], [0, 1], shape=(n - 1, n))
    return sparse.diags([np.ones(n - 2), -2 * np.ones(n - 2), np.ones(n - 2)], [0, 1, 2], shape=(n - 2, n))


class Window:
    """The problem of one window: base joints (n, 20, 3), the moving frames [lo, hi), the joints that move, the stands per foot (n,),
    the weights, the overlap rows (frame, segment, segment) with their target depths, and the limits (joints (N, 20, 3) and their frames
    in the window (N,) -> the joints within the joint limits)."""

    def __init__(self, model, base, k, lo, hi, moving, stands, weights, rows, target, limit):
        self.model, self.base, self.k = model, base, k
        self.lo, self.hi, self.n = lo, hi, len(base)
        self.moving, self.m = moving, len(moving)
        self.column = np.full(len(NAMES), -1)
        self.column[moving] = np.arange(self.m)
        self.w = weights
        self.f, self.i, self.j = rows
        self.target = target
        self.radius = body_model.place(model, base[:1], k).radius
        self.bones = [(b, c, p) for b, (c, p) in enumerate(BONES) if self.column[c] >= 0 or self.column[p] >= 0]
        self.lengths = np.stack([np.linalg.norm(base[:, c] - base[:, p], axis=-1) for c, p in BONES], axis=1)   # (n, bones)
        self.limit = limit
        self.limit_base = base - limit(base, np.arange(len(base)))
        self.x_size = (hi - lo) * self.m * 3
        self.P, self.free = self._unknowns(stands)
        self.linear = self._linear()

    @property
    def size(self):
        """Number of unknowns: the free ones first (frame by frame, banded), then one per stand and horizontal axis."""
        return self.P.shape[1]

    def _unknowns(self, stands):
        """The map P from the unknowns to the corrections x of the moving joints (x = P z), and how many of the unknowns are free."""
        index = np.arange(self.x_size).reshape(self.hi - self.lo, self.m, 3)
        owner = np.full(self.x_size, -1)          # -1: a free unknown of its own, -2: fixed at zero, >= 0: that stand unknown
        self.standing = np.zeros(self.x_size, bool)
        shared = 0
        for side, stand in stands.items():
            joints = [self.column[j] for j in FOOT[side] if self.column[j] >= 0]
            for s, e in _runs(stand):
                fixed = s < self.lo or e > self.hi                     # reaches a fixed end: the foot stays where it stands
                cells = index[max(s, self.lo) - self.lo:min(e, self.hi) - self.lo][:, joints]
                if not cells.size:
                    continue
                self.standing[cells.ravel()] = True
                owner[cells[..., 2].ravel()] = -2                      # never up or down
                for axis in (0, 1):                                    # the whole foot by one shift for the whole stand
                    owner[cells[..., axis].ravel()] = -2 if fixed else shared
                    shared += 0 if fixed else 1
        free = np.flatnonzero(owner == -1)
        rows = np.r_[free, np.flatnonzero(owner >= 0)]
        cols = np.r_[np.arange(len(free)), len(free) + owner[owner >= 0]]
        return sparse.csr_matrix((np.ones(len(rows)), (rows, cols)), shape=(self.x_size, len(free) + shared)), len(free)

    def unknowns_of(self, x):
        """The unknowns closest to the corrections x (stand unknowns: the mean over their stand)."""
        count = np.asarray(self.P.sum(axis=0)).ravel()
        return (self.P.T @ x) / np.maximum(count, 1)

    def joints(self, z):
        """The base joints with the correction of the unknowns z."""
        out = self.base.copy()
        out[self.lo:self.hi, self.moving] += (self.P @ z).reshape(self.hi - self.lo, self.m, 3)
        return out

    def correction(self, joints):
        """The correction of the moving joints in the moving frames (x layout)."""
        return (joints - self.base)[self.lo:self.hi, self.moving].ravel()

    def _linear(self):
        """The terms linear in the correction (closeness, smoothness, rigid feet) as one sparse matrix."""
        n, w, frames, width = self.n, self.w, self.hi - self.lo, self.m * 3
        moving = sparse.identity(n, format="csr")[:, self.lo:self.hi]
        per_joint = sparse.identity(width, format="csr")
        close = np.tile(np.repeat(w["close"][self.moving], 3), frames)
        blocks = [sparse.diags(np.where(self.standing, np.maximum(close, w["stand"]), close))]
        for order, weight in ((1, w["speed"]), (2, w["jerk"])):
            if n > order:
                blocks.append(weight * sparse.kron(difference_operator(n, order) @ moving, per_joint))
        for side in "lr":
            ankle, *rest = FOOT[side]
            for joint in rest:
                if self.column[joint] < 0 or self.column[ankle] < 0:
                    continue
                pair = sparse.csr_matrix((np.r_[np.ones(3), -np.ones(3)], (np.r_[0:3, 0:3], np.r_[self.column[joint] * 3 + np.arange(3),
                                         self.column[ankle] * 3 + np.arange(3)])), shape=(3, width))
                blocks.append(w["foot"] * sparse.kron(sparse.identity(frames, format="csr"), pair))
        return sparse.vstack(blocks).tocsr()

    def _bones(self, joints, with_jacobian):
        f = np.arange(self.lo, self.hi)
        rows, cols, vals, res = [], [], [], []
        for k, (b, c, p) in enumerate(self.bones):
            v = joints[f, c] - joints[f, p]
            length = np.linalg.norm(v, axis=-1)
            res.append(length - self.lengths[f, b])
            if not with_jacobian:
                continue
            u = v / np.maximum(length, 1e-9)[:, None]
            for joint, sign in ((c, 1.0), (p, -1.0)):
                if self.column[joint] < 0:
                    continue
                for axis in range(3):
                    rows.append(k * len(f) + np.arange(len(f)))
                    cols.append(((f - self.lo) * self.m + self.column[joint]) * 3 + axis)
                    vals.append(sign * u[:, axis])
        residual = self.w["bone"] * np.concatenate(res) if res else np.zeros(0)
        if not with_jacobian:
            return residual, None
        shape = (len(self.bones) * len(f), self.x_size)
        if not rows:
            return residual, sparse.csr_matrix(shape)
        return residual, self.w["bone"] * sparse.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=shape)

    def _overlap(self, joints, with_jacobian):
        ends = ends_of(self.model, joints, self.k)
        depth, s, t, normal = row_depths(ends[:, :, 0], ends[:, :, 1], self.radius, self.f, self.i, self.j)
        excess = np.maximum(depth - self.target, 0.0)
        if not with_jacobian:
            return self.w["overlap"] * excess, None
        active = np.flatnonzero((excess > 0) & (self.f >= self.lo) & (self.f < self.hi))
        if not len(active):
            return self.w["overlap"] * excess, sparse.csr_matrix((len(self.f), self.x_size))
        frames = np.unique(self.f[active])
        sub = joints[frames]
        width = self.m * 3
        moved = np.repeat(sub[None], width + 1, axis=0)            # all small moves of every joint coordinate in one placement
        for c in range(width):
            moved[c + 1, :, self.moving[c // 3], c % 3] += STEP
        ends_moved = ends_of(self.model, moved.reshape((-1,) + sub.shape[1:]), self.k).reshape((width + 1, len(frames)) + ends.shape[1:])
        grad = np.moveaxis((ends_moved[1:] - ends_moved[:1]) / STEP, 0, -1)    # (frames, S, 2, 3, width)
        at = np.searchsorted(frames, self.f[active])
        sa, ta, na = s[active, None], t[active, None], normal[active]
        g = (-np.einsum("rk,rkc->rc", na, grad[at, self.i[active], 0]) * (1 - sa)
             - np.einsum("rk,rkc->rc", na, grad[at, self.i[active], 1]) * sa
             + np.einsum("rk,rkc->rc", na, grad[at, self.j[active], 0]) * (1 - ta)
             + np.einsum("rk,rkc->rc", na, grad[at, self.j[active], 1]) * ta)
        r, c = np.nonzero(np.abs(g) > 1e-9)
        cols = (self.f[active][r] - self.lo) * width + c
        jac = sparse.csr_matrix((self.w["overlap"] * g[r, c], (active[r], cols)), shape=(len(self.f), self.x_size))
        return self.w["overlap"] * excess, jac

    def _limits(self, joints, with_jacobian):
        """Distance of the moving joints to their place within the joint limits, beyond what the pose without correction has. Where it is
        not zero, its Jacobian (identity minus the derivative of the limited pose) comes from small moves of every coordinate, as for
        the overlap: at a limit the limited pose moves along with the joint."""
        f = slice(self.lo, self.hi)
        frames, width = self.hi - self.lo, self.m * 3
        outside = (joints - self.limit(joints, np.arange(self.n)) - self.limit_base)[f][:, self.moving].reshape(frames, width)
        residual = self.w["limit"] * outside.ravel()
        if not with_jacobian:
            return residual, None
        active = np.flatnonzero(np.abs(outside).max(axis=1) > 1e-6)
        if not len(active):
            return residual, sparse.csr_matrix((frames * width, self.x_size))
        sub = joints[self.lo + active]
        moved = np.repeat(sub[None], width + 1, axis=0)
        for c in range(width):
            moved[c + 1, :, self.moving[c // 3], c % 3] += STEP
        limited = self.limit(moved.reshape((-1,) + sub.shape[1:]), np.tile(self.lo + active, width + 1)).reshape(moved.shape)[:, :, self.moving].reshape(width + 1, len(active), width)
        jac = np.eye(width)[None] - np.moveaxis((limited[1:] - limited[:1]) / STEP, 0, -1)     # (active, residual, coordinate)
        r, a, c = np.nonzero(np.abs(jac) > 1e-9 + np.zeros((len(active), width, width)))
        rows = active[r] * width + a
        cols = active[r] * width + c
        return residual, sparse.csr_matrix((self.w["limit"] * jac[r, a, c], (rows, cols)), shape=(frames * width, self.x_size))

    def residuals(self, z):
        joints = self.joints(z)
        return np.concatenate([self._overlap(joints, False)[0], self._bones(joints, False)[0], self._limits(joints, False)[0],
                               self.linear @ (self.P @ z)])

    def jacobian(self, z):
        joints = self.joints(z)
        return (sparse.vstack([self._overlap(joints, True)[1], self._bones(joints, True)[1], self._limits(joints, True)[1],
                               self.linear]) @ self.P).tocsr()

    def depths(self, z):
        """Depth of every overlap row with the correction of the unknowns z."""
        ends = ends_of(self.model, self.joints(z), self.k)
        return row_depths(ends[:, :, 0], ends[:, :, 1], self.radius, self.f, self.i, self.j)[0]
