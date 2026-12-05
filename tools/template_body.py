"""The body model of a template figure (feature 026; runs inside Blender, called by tools/template_blender.py; research R2).

Per body part a volume fitted to the template's body mesh, from the vertices weighted mostly to the part's bones, before the build removes
the faces under the garments:

  - limbs (upper arm, forearm, hand, thigh, shin, foot): a tapered capsule along the segment between two joints of the 20-joint skeleton;
    the radius at each end is a percentile of the vertices' distance from the axis in a band at that end, and the axis ends where the body
    ends minus that radius (the capsule's round end reaches the skin);
  - trunk: three capsules across the body (pelvis, waist, chest) at their height between pelvis and neck, with the radius of half the
    body's depth there: side by side they give the oval section a round capsule cannot;
  - head: an upright capsule around the skull, anchored at the neck as the viewer hangs the head on the spine.
Limbs and head are chains: several radii along the axis follow calf, thigh and skull better than one taper.

At rest the template's skin does not pass through itself, so neither may the model: where two parts that may not touch overlap at rest
(the inner thighs), both shrink there until they only touch. The fit is reported per part (share of its skin within 1 cm of the volume's
surface, how far the volume stands out of the skin). Contract: specs/026-body-collision/contracts/body-model.md.
Axes as in the pose chain and in Blender's world: m, z up, the figure looks along -y, its left is +x. Tests: tests/test_template_body.py.
"""
import numpy as np

import body_model
from segment_geometry import segment_distance

PERCENTILE = 70          # radius at a station: this percentile of the vertices' distance from the axis around it
BAND = 0.25              # of a limb with two stations, the share of its length around each station whose vertices give its radius
STATIONS = {"upperArm": 3, "foreArm": 3, "hand": 2, "thigh": 4, "shin": 4, "foot": 3}   # calf and thigh bulge: more radii along them
TRUNK_BAND = 0.2         # share of the trunk's height around a trunk capsule's height whose vertices fit it
TRUNK_HEIGHTS = {"trunk.pelvis": 0.1, "trunk.waist": 0.45, "trunk.chest": 0.8}
TRUNK_EDGE = 2           # percent of the trunk's points left outside at front, back and sides (single outlying vertices; 5 % made the chest worse: 0.43 within 1 cm)
HEAD_PERCENTILE = 60     # the skull is an oval; the capsule follows its middle, not the nose or the back of the head
WEIGHT = 0.5             # a vertex belongs to a part when its weights to the part's bones add up to this at least
NECK_LIFT = 0.31         # the data's neck joint lies this share of the shoulder half-width above the shoulders (pose-driver.ts neckLift)
LIMBS = (("upperArm", "Shoulder", "Elbow", ("upperarm",)), ("foreArm", "Elbow", "Wrist", ("lowerarm",)),
         ("hand", "Elbow", "Wrist", ("hand", "index", "middle", "ring", "pinky", "thumb")),
         ("thigh", "Hip", "Knee", ("thigh",)), ("shin", "Knee", "Ankle", ("calf",)), ("foot", "Heel", "Toe", ("foot", "ball")))
TRUNK_BONES = ("pelvis", "spine_01", "spine_02", "spine_03", "clavicle_l", "clavicle_r")


def fit_limb(points, a, b, stations=2, percentile=PERCENTILE, frame=None):
    """Shares along a → b, radii and offsets of a chain of tapered capsules around the points (n, 3), with `stations` radii spread over
    their length; the end stations sit their radius inside the points' ends, so the round ends reach them. With `frame` (forward, side:
    unit vectors square to the axis) each station moves to the middle of its cross-section, offsets as (forward, side) in m (the calf lies
    behind the shin bone); without, the stations stay on the axis."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    length = float(np.linalg.norm(b - a))
    axis = (b - a) / length
    s = (points - a) @ axis / length
    across = points - a - np.outer(s * length, axis)
    lo, hi = np.percentile(s, 1), np.percentile(s, 99)
    shares = lo + (hi - lo) * np.arange(stations) / (stations - 1)
    half = (hi - lo) * BAND / (stations - 1)
    radii, offsets = [], []
    for t in shares:
        near = across[np.abs(s - t) <= half]
        centre = np.zeros(3)
        if frame is not None:
            f, side = (near @ frame[0], near @ frame[1])
            offset = [float((np.percentile(f, 2) + np.percentile(f, 98)) / 2), float((np.percentile(side, 2) + np.percentile(side, 98)) / 2)]
            centre = offset[0] * np.asarray(frame[0]) + offset[1] * np.asarray(frame[1])
            offsets.append(offset)
        radii.append(float(np.percentile(np.linalg.norm(near - centre, axis=1), percentile)))
    shares[0] += radii[0] / length
    shares[-1] -= radii[-1] / length
    if shares[0] > shares[-1]:
        shares[:] = (shares[0] + shares[-1]) / 2
    shares = np.maximum.accumulate(np.clip(shares, shares[0], shares[-1]))
    return [float(x) for x in shares], radii, (offsets or [[0.0, 0.0]] * stations)


def fit_trunk(points, pelvis, neck, hip_half, shoulder_half, height, band=TRUNK_BAND):
    """Frame and radius of a trunk capsule across the body at `height` (share from pelvis to neck), from the trunk's points (n, 3)."""
    pelvis, neck = np.asarray(pelvis, float), np.asarray(neck, float)
    z = pelvis[2] + height * (neck[2] - pelvis[2])
    near = points[np.abs(points[:, 2] - z) <= band * (neck[2] - pelvis[2]) / 2]
    back, front = np.percentile(near[:, 1], 100 - TRUNK_EDGE), np.percentile(near[:, 1], TRUNK_EDGE)
    radius = float((back - front) / 2)
    line_y = pelvis[1] + height * (neck[1] - pelvis[1])
    half = (1 - height) * hip_half + height * shoulder_half
    left = max(0.0, float(np.percentile(near[:, 0], 100 - TRUNK_EDGE) - radius)) / half
    right = max(0.0, float(-np.percentile(near[:, 0], TRUNK_EDGE) - radius)) / half
    return {"height": height, "left": left, "right": right, "forward": float(line_y - (back + front) / 2)}, [radius, radius]


def fit_head(points, neck):
    """The head as an upright capsule around the skull's points (n, 3): its two points as (left, up, forward) from the neck, and radii."""
    lo, hi = np.percentile(points, 2, axis=0), np.percentile(points, 98, axis=0)
    centre = (lo + hi) / 2
    bottom, top = np.array([centre[0], centre[1], lo[2]]), np.array([centre[0], centre[1], hi[2]])
    shares, radii, _ = fit_limb(points, bottom, top, 2, HEAD_PERCENTILE)
    neck = np.asarray(neck, float)
    out = []
    for t in shares:
        offset = bottom + t * (top - bottom) - neck
        out.append([float(offset[0]), float(offset[2]), float(-offset[1])])
    return out, radii


def fit_report(points, start, end, radii):
    """Share of the points within 1 cm of a chain's surface, and how far the chain stands out of them (95th percentile, m). start, end: the
    chain's segments (S, 3); radii (S, 2)."""
    gap = np.full(len(points), np.inf)
    for a, b, (r0, r1) in zip(np.asarray(start, float), np.asarray(end, float), radii):
        d = b - a
        length2 = float(d @ d)
        s = np.clip((points - a) @ d / length2, 0, 1) if length2 > 1e-12 else np.zeros(len(points))
        gap = np.minimum(gap, np.linalg.norm(points - a - np.outer(s, d), axis=1) - (r0 + s * (r1 - r0)))
    return {"within1cm": round(float(np.mean(np.abs(gap) <= 0.01)), 3), "outward95": round(float(np.percentile(np.maximum(0.0, -gap), 95)), 4)}


def _closest(placed, seg, at):
    """Share along a segment of the point `at` on it, and the segment's radius there."""
    a, b = placed.start[0, seg], placed.end[0, seg]
    s = float(np.linalg.norm(at - a) / max(np.linalg.norm(b - a), 1e-12))
    return s, placed.radius[seg, 0] + s * (placed.radius[seg, 1] - placed.radius[seg, 0])


def clear_at_rest(model, rest, rounds=30):
    """Shrinks the radii of parts that overlap at rest (joints (20, 3), the template's) until they only touch; returns what was shrunk."""
    shrunk = {}
    for _ in range(rounds):
        placed, worst = body_model.place(model, rest[None], 1.0), 0.0
        for a, b in body_model.forbidden(model):
            for i in placed.segments_of(placed.names[a]):
                for j in placed.segments_of(placed.names[b]):
                    cp, cq, d = segment_distance(placed.start[0, i], placed.end[0, i], placed.start[0, j], placed.end[0, j])
                    (si, ri), (sj, rj) = _closest(placed, i, cp), _closest(placed, j, cq)
                    dep = float(ri + rj - d)
                    worst = max(worst, dep)
                    if dep <= 1e-4:
                        continue
                    for seg, s, part in ((i, si, model["parts"][a]), (j, sj, model["parts"][b])):
                        # the smallest change of the segment's two radii that lowers the radius at the closest point by half the depth
                        c = (dep / 2 + 1e-4) / ((1 - s) ** 2 + s ** 2)
                        n0, n1 = placed.station[seg]
                        part["radius"][n0] = max(0.005, part["radius"][n0] - c * (1 - s))
                        if n1 != n0:
                            part["radius"][n1] = max(0.005, part["radius"][n1] - c * s)
                        shrunk[part["name"]] = shrunk.get(part["name"], 0.0) + dep / 2
        if worst <= 1e-4:
            break
    return {k: round(v, 4) for k, v in shrunk.items()}


def rest_joints(bones, foot_points):
    """The template's rest pose as the 20-joint skeleton (synth_poses.NAMES order), from bone heads (name → (3,)) and the foot points per side."""
    from synth_poses import I, NAMES
    j = np.zeros((len(NAMES), 3))
    for s in "lr":
        for joint, bone in (("Hip", "thigh"), ("Knee", "calf"), ("Ankle", "foot"), ("Shoulder", "upperarm"), ("Elbow", "lowerarm"), ("Wrist", "hand")):
            j[I[s + joint]] = bones[f"{bone}_{s}"]
        foot = foot_points[s]
        sole = foot[:, 2].min()
        j[I[s + "Heel"]] = (j[I[s + "Ankle"]][0], np.percentile(foot[:, 1], 98), sole + 0.04)    # synth_poses radius of heel and toe
        j[I[s + "Toe"]] = (j[I[s + "Ankle"]][0], np.percentile(foot[:, 1], 2), sole + 0.035)
    j[I["pelvis"]] = (j[I["lHip"]] + j[I["rHip"]]) / 2
    shoulder_z = (j[I["lShoulder"]][2] + j[I["rShoulder"]][2]) / 2
    shoulder_half = abs(j[I["lShoulder"]][0] - j[I["rShoulder"]][0]) / 2
    j[I["neck"]] = (0.0, bones["neck_01"][1], shoulder_z + NECK_LIFT * shoulder_half)
    j[I["head"]] = j[I["neck"]] + (0.0, 0.0, 0.15)
    j[I["nose"]] = j[I["head"]] + (0.0, -0.1, 0.0)
    return j


def fit_model(rest, part_points, trunk_points, head_points):
    """The body model (contract body-model) from the rest joints (20, 3) and the points per limb part ('thigh.l' → (n, 3)), trunk and skull."""
    from synth_poses import I
    parts, fit = [], {}
    for s in "lr":
        for name, a, b, _ in LIMBS:
            part = {"name": f"{name}.{s}", "kind": "taperedCapsule", "from": s + a, "to": s + b}
            frame = body_model.limb_frame(rest[None], part)
            share, radius, offset = fit_limb(part_points[part["name"]], rest[I[s + a]], rest[I[s + b]], STATIONS[name],
                                             frame=None if frame is None else (frame[0][0], frame[1][0]))
            part.update(share=share, radius=radius, **({"offset": [[round(x, 4) for x in o] for o in offset]} if frame is not None else {}))
            parts.append(part)
    hip_half = np.linalg.norm(rest[I["lHip"]] - rest[I["rHip"]]) / 2
    shoulder_half = np.linalg.norm(rest[I["lShoulder"]] - rest[I["rShoulder"]]) / 2
    for name, height in TRUNK_HEIGHTS.items():
        frame, radius = fit_trunk(trunk_points, rest[I["pelvis"]], rest[I["neck"]], hip_half, shoulder_half, height)
        parts.append({"name": name, "kind": "capsule", "frame": frame, "radius": radius})
    points, radius = fit_head(head_points, rest[I["neck"]])
    parts.append({"name": "head", "kind": "taperedCapsule", "points": points, "radius": radius})
    model = {"version": 1, "legLength": float(np.linalg.norm(rest[I["lKnee"]] - rest[I["lHip"]]) + np.linalg.norm(rest[I["lAnkle"]] - rest[I["lKnee"]])),
             "parts": parts, "touch": [list(p) for p in body_model.TOUCH], "fit": fit}
    shrunk = clear_at_rest(model, rest)
    placed = body_model.place(model, rest[None], 1.0)
    height = rest[I["neck"]][2] - rest[I["pelvis"]][2]
    every = dict(part_points, head=head_points, **{name: trunk_points[np.abs(trunk_points[:, 2] - rest[I["pelvis"]][2] - h * height) <= TRUNK_BAND * height / 2]
                                                    for name, h in TRUNK_HEIGHTS.items()})
    for name in placed.names:
        seg = placed.segments_of(name)
        fit[name] = fit_report(every[name], placed.start[0, seg], placed.end[0, seg], placed.radius[seg])
        if name in shrunk:
            fit[name]["shrunkAtRest"] = shrunk[name]
    for p in parts:
        p["radius"] = [round(float(r), 4) for r in p["radius"]]
    return model


def body_points(body, bones):
    """World positions of the body's vertices whose weights to the given bones add up to WEIGHT at least."""
    groups = {g.index for g in body.vertex_groups if g.name in bones}
    m = body.matrix_world
    return np.array([tuple(m @ v.co) for v in body.data.vertices if sum(g.weight for g in v.groups if g.group in groups) >= WEIGHT]).reshape(-1, 3)


def build(body, rig):
    """The body model of the template (call before the covered body faces are removed)."""
    names = [g.name for g in body.vertex_groups]
    bones = {b.name: np.array(tuple(rig.matrix_world @ b.head_local)) for b in rig.data.bones}
    part_points = {}
    for s in "lr":
        for name, _, _, prefixes in LIMBS:
            part_points[f"{name}.{s}"] = body_points(body, [n for n in names if n.endswith("_" + s) and n.split("_")[0] in prefixes])
    rest = rest_joints(bones, {s: part_points[f"foot.{s}"] for s in "lr"})
    model = fit_model(rest, part_points, body_points(body, TRUNK_BONES), body_points(body, ["Head"]))
    return model
