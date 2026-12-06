"""The body model of a player: volumes for every body part, fitted to the template figure of their preset (feature 026, research R2, R3).

The model comes from the template build (tools/template_body.py) and is listed per built preset in web/models/player/presets.json
(`built.<preset>.bodyModel`, contract specs/026-body-collision/contracts/body-model.md). Here it is placed on a player's joints the way
the viewer fits the figure (web/app/lib/scene/pose-driver.ts): one scale k from the leg, limb parts between the player's own joints, the
trunk between pelvis and neck turning from the hip line to the shoulder line, the head in the head's frame. The depth of two placed parts is
the sum of their radii at the closest points of their axes minus the distance of those points (> 0: they overlap).

The same formulas run in the viewer (web/app/lib/scene/body-model.ts); tests/fixtures/body-model.json keeps both equal.
Axes as in tools/pose_limits.py: m, z up, joints in the order synth_poses.NAMES. Tests: tests/test_body_model.py.
"""
from dataclasses import dataclass
from itertools import combinations

import numpy as np

from segment_geometry import segment_distance_candidates
from synth_poses import I

# Parts that meet at a joint and may touch (research R10); every other pair is checked.
TOUCH = [("trunk.pelvis", "trunk.waist"), ("trunk.waist", "trunk.chest"), ("trunk.pelvis", "trunk.chest"), ("trunk.chest", "head")]
for _side in "lr":
    TOUCH += [("trunk.chest", f"upperArm.{_side}"), (f"upperArm.{_side}", f"foreArm.{_side}"), (f"foreArm.{_side}", f"hand.{_side}"),
              ("trunk.pelvis", f"thigh.{_side}"), (f"thigh.{_side}", f"shin.{_side}"), (f"shin.{_side}", f"foot.{_side}")]

REFEREE_PRESET = "adult-male"   # web/app/lib/scene/presets.ts


@dataclass
class Placed:
    """Parts placed on a player as chains of tapered segments: per frame and segment both ends of its axis (T, S, 3), per segment the
    radii at them (S, 2) and the part it belongs to (S,)."""
    names: list
    part: np.ndarray
    start: np.ndarray
    end: np.ndarray
    radius: np.ndarray
    station: np.ndarray     # (S, 2): the part's stations (index into its radius list) at both ends of each segment
    extra: np.ndarray = None    # (S, S): added to the depth of a segment pair, the garment between two parts (`dressed`); zero for the bare body

    def segments_of(self, name):
        return np.flatnonzero(self.part == self.names.index(name))


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def scale(model, joints):
    """The player's scale k: their thigh plus shin over the template's (the viewer's fit); joints (T, 20, 3), median over the frames."""
    j = np.asarray(joints, float)
    leg = np.linalg.norm(j[:, I["lKnee"]] - j[:, I["lHip"]], axis=-1) + np.linalg.norm(j[:, I["lAnkle"]] - j[:, I["lKnee"]], axis=-1)
    return float(np.nanmedian(leg)) / model["legLength"]


def _trunk(j, frame, k):
    pelvis, neck = j[:, I["pelvis"]], j[:, I["neck"]]
    up = _unit(neck - pelvis)
    hips, shoulders = j[:, I["lHip"]] - j[:, I["rHip"]], j[:, I["lShoulder"]] - j[:, I["rShoulder"]]
    h = frame["height"]
    left = (1 - h) * _unit(hips) + h * _unit(shoulders)
    left = _unit(left - up * np.sum(left * up, axis=-1, keepdims=True))
    forward = np.cross(left, up)
    centre = pelvis + h * (neck - pelvis) + frame.get("forward", 0.0) * k * forward
    half = ((1 - h) * np.linalg.norm(hips, axis=-1) + h * np.linalg.norm(shoulders, axis=-1))[:, None] / 2
    return centre + left * half * frame["left"], centre - left * half * frame["right"]


def _head(j, points, k):
    # anchored at the neck: the viewer hangs the head bone on the spine above the neck, not on the head joint of the data
    neck, up = j[:, I["neck"]], _unit(j[:, I["head"]] - j[:, I["neck"]])
    look = j[:, I["nose"]] - j[:, I["head"]]
    forward = _unit(look - up * np.sum(look * up, axis=-1, keepdims=True))
    left = np.cross(up, forward)
    return [neck + k * (c[0] * left + c[1] * up + c[2] * forward) for c in points]


LEG, ARM = ("Hip", "Knee", "Ankle"), ("Shoulder", "Elbow", "Wrist")
BEND = (0.02, 0.06)     # m: below the first a limb counts as straight, over the second as bent (pose-driver.ts twist)


def limb_frame(j, part):
    """Forward and side (each (T, 3)) of a limb part, square to its axis, as the viewer turns the limb (pose-driver.ts twist): forward is
    where the knee sticks out of the line hip-ankle (for arms: away from where the elbow sticks out), blending into the front of the
    pelvis (arms: of the chest) while the limb is nearly straight. None for parts outside leg and arm (the feet)."""
    side = part["from"][0]
    chain = next((c for c in (LEG, ARM) if part["from"][1:] in c and part["to"][1:] in c), None)
    if chain is None:
        return None
    a, mid, c = (j[:, I[side + n]] for n in chain)
    line = _unit(c - a)
    out = mid - (a + c) / 2
    out = out - line * np.sum(out * line, axis=-1, keepdims=True)
    bend = np.linalg.norm(out, axis=-1, keepdims=True)
    w = np.clip((bend - BEND[0]) / BEND[1], 0, 1)
    w = w * w * (3 - 2 * w)
    up = _unit(j[:, I["neck"]] - j[:, I["pelvis"]])
    if chain is LEG:
        sign, front = 1.0, np.cross(_unit(j[:, I["lHip"]] - j[:, I["rHip"]]), up)
    else:
        sign, front = -1.0, np.cross(_unit(j[:, I["lShoulder"]] - j[:, I["rShoulder"]]), up)
    bent = sign * _unit(out)
    bent = np.where((bent * front).sum(axis=-1, keepdims=True) < 0, -bent, bent)
    forward = w * bent + (1 - w) * front
    axis = _unit(j[:, I[part["to"]]] - j[:, I[part["from"]]])
    forward = _unit(forward - axis * np.sum(forward * axis, axis=-1, keepdims=True))
    return forward, np.cross(axis, forward)


def _stations(j, part, k):
    """The points along a part's axis (each (T, 3)), one per radius."""
    if "frame" in part:
        return list(_trunk(j, part["frame"], k))
    if "points" in part:
        return _head(j, part["points"], k)
    p, q = j[:, I[part["from"]]], j[:, I[part["to"]]]
    at = [p + s * (q - p) for s in part["share"]]
    frame = limb_frame(j, part) if part.get("offset") else None
    if frame is not None:
        at = [x + k * (o[0] * frame[0] + o[1] * frame[1]) for x, o in zip(at, part["offset"])]
    return at


def place(model, joints, k):
    """The model's parts on the joints (T, 20, 3) of a player with scale k (contract body-model, steps 2-4): each part a chain of tapered
    segments between its stations (a sphere is one point)."""
    j = np.asarray(joints, float)
    owner, starts, ends, radii, links = [], [], [], [], []
    for index, part in enumerate(model["parts"]):
        at, r = _stations(j, part, k), [x * k for x in part["radius"]]
        for a, b in [(0, 0)] if len(at) == 1 else [(n, n + 1) for n in range(len(at) - 1)]:
            owner.append(index)
            starts.append(at[a])
            ends.append(at[b])
            radii.append([r[a], r[b]])
            links.append((a, b))
    names = [p["name"] for p in model["parts"]]
    cover = np.zeros((len(names), len(names)))
    for a, b, c in model.get("cover", ()):
        if a in names and b in names:
            cover[names.index(a), names.index(b)] = cover[names.index(b), names.index(a)] = c * k
    owner = np.asarray(owner)
    return Placed(names, owner, np.stack(starts, axis=1), np.stack(ends, axis=1), np.asarray(radii, float), np.asarray(links, int),
                  cover[owner[:, None], owner[None, :]])


def forbidden(model):
    """Index pairs (i < j) of the parts that may not touch: every pair the model's contact table does not list."""
    names = [p["name"] for p in model["parts"]]
    touch = {frozenset(p) for p in model["touch"]}
    return [(i, j) for i, j in combinations(range(len(names)), 2) if frozenset((names[i], names[j])) not in touch]


def _share(point, a, b):
    length = np.linalg.norm(b - a, axis=-1)
    return np.where(length > 1e-12, np.linalg.norm(point - a, axis=-1) / np.maximum(length, 1e-12), 0.0)


def pair_depths(start, end, radius, f, i, j, extra=None):
    """Depth of segment pairs (frame f, segments i and j; arrays of one length) of placed parts (start, end (T, S, 3), radius (S, 2)): the
    radii at the deepest of the closest points minus their distance (as `depths`), with the shares s, t along both axes and the unit
    vector from the point on j to the point on i (where the axes cross: from the middle of j to the middle of i); `extra` (S, S) is added
    (Placed.extra, the garment of a dressed model). Used by the solver
    (tools/collision_terms.py) and the template build (tools/template_body.py clear_at_rest)."""
    p0, p1, q0, q1 = start[f, i], end[f, i], start[f, j], end[f, j]
    candidates, d = segment_distance_candidates(p0, p1, q0, q1)
    best = np.full(len(f), -np.inf)
    s_best, t_best, n_best = np.zeros(len(f)), np.zeros(len(f)), np.zeros((len(f), 3))
    for cp, cq in candidates:
        gap = cp - cq
        dist = np.linalg.norm(gap, axis=-1)
        s, t = _share(cp, p0, p1), _share(cq, q0, q1)
        r = radius[i, 0] + s * (radius[i, 1] - radius[i, 0]) + radius[j, 0] + t * (radius[j, 1] - radius[j, 0])
        if extra is not None:
            r = r + extra[i, j]
        depth = np.where(dist <= d + 1e-9, r - dist, -np.inf)
        take = depth > best
        best = np.where(take, depth, best)
        s_best, t_best = np.where(take, s, s_best), np.where(take, t, t_best)
        n_best = np.where(take[:, None], gap / np.maximum(dist, 1e-9)[:, None], n_best)
    flat = np.linalg.norm(n_best, axis=-1) < 0.5          # axes cross: push the segments' middles apart
    if flat.any():
        mid = (p0 + p1 - q0 - q1)[flat] / 2
        length = np.linalg.norm(mid, axis=-1, keepdims=True)
        fallback = np.cross(p1[flat] - p0[flat], [0.0, 0.0, 1.0])
        parallel = np.linalg.norm(fallback, axis=-1) < 1e-9
        fallback[parallel] = np.cross(p1[flat][parallel] - p0[flat][parallel], [0.0, 1.0, 0.0])
        degenerate = np.linalg.norm(fallback, axis=-1) < 1e-9
        fallback[degenerate] = [1.0, 0.0, 0.0]
        fallback /= np.maximum(np.linalg.norm(fallback, axis=-1, keepdims=True), 1e-9)
        n_best[flat] = np.where(length > 1e-9, mid / np.maximum(length, 1e-9), fallback)
    return best, s_best, t_best, n_best


def depths(placed, pairs):
    """Depth per frame and pair of parts (T, len(pairs)): over their segments, the largest of radii at the closest points of the two axes
    minus their distance (contract step 5)."""
    seg_pairs, which = [], []
    for k, (a, b) in enumerate(pairs):
        for i in np.flatnonzero(placed.part == a):
            for j in np.flatnonzero(placed.part == b):
                seg_pairs.append((i, j))
                which.append(k)
    i, j = np.asarray([p[0] for p in seg_pairs], int), np.asarray([p[1] for p in seg_pairs], int)
    p0, p1, q0, q1 = placed.start[:, i], placed.end[:, i], placed.start[:, j], placed.end[:, j]
    candidates, d = segment_distance_candidates(p0, p1, q0, q1)
    candidate_depths = []
    for cp, cq in candidates:
        candidate_distance = np.linalg.norm(cp - cq, axis=-1)
        valid = candidate_distance <= d + 1e-9
        s, t = _share(cp, p0, p1), _share(cq, q0, q1)
        ri = placed.radius[i, 0] + s * (placed.radius[i, 1] - placed.radius[i, 0])
        rj = placed.radius[j, 0] + t * (placed.radius[j, 1] - placed.radius[j, 0])
        candidate_depths.append(np.where(valid, ri + rj + placed.extra[i, j] - candidate_distance, -np.inf))
    pair_depth = np.maximum.reduce(candidate_depths)
    out = np.full((placed.start.shape[0], len(pairs)), -np.inf)
    np.maximum.at(out.T, np.asarray(which), pair_depth.T)
    return out


def dressed(model, cover, parts):
    """A copy of the model in which each of `parts` keeps the garment of the parts in `cover` ({part: m at template scale}) between them
    (feature 027 FR-017: the correction keeps forearms and hands out of the shirt, not only out of the bare body; an upper arm hanging
    against its side, sleeve on shirt, stays as it is)."""
    return dict(model, cover=[[a, b, c] for a in parts for b, c in cover.items()])


def load(listing, preset):
    """The body model of a built preset from the presets listing (presets.json), or None (built before the body model, or not built)."""
    return ((listing.get("built") or {}).get(preset) or {}).get("bodyModel")


def preset_of(meta, entity, listing):
    """The preset a player's figure wears, as the viewer chooses it (web/app/lib/scene/presets.ts presetFor)."""
    built = listing.get("built") or {}
    figure = entity.get("figure")
    if figure and figure in built:
        return figure
    team = entity.get("team")
    wanted = ((meta.get("teams") or {}).get(team) or {}).get("figure") or (REFEREE_PRESET if team == "referee" else None)
    return wanted if wanted and wanted in built else listing["default"]
