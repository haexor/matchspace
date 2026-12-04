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

from body_volumes import segment_distance
from synth_poses import I

# Parts that meet at a joint and may touch (research R10); every other pair is checked.
TOUCH = [("trunk.pelvis", "trunk.waist"), ("trunk.waist", "trunk.chest"), ("trunk.pelvis", "trunk.chest"), ("trunk.chest", "head")]
for _side in "lr":
    TOUCH += [("trunk.chest", f"upperArm.{_side}"), (f"upperArm.{_side}", f"foreArm.{_side}"), (f"foreArm.{_side}", f"hand.{_side}"),
              ("trunk.pelvis", f"thigh.{_side}"), (f"thigh.{_side}", f"shin.{_side}"), (f"shin.{_side}", f"foot.{_side}")]

REFEREE_PRESET = "adult-male"   # web/app/lib/scene/presets.ts


@dataclass
class Placed:
    """Parts placed on a player: per frame and part the two ends of the axis (T, P, 3), per part the radii at them (P, 2)."""
    names: list
    start: np.ndarray
    end: np.ndarray
    radius: np.ndarray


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


def _head(j, centre, k):
    head, up = j[:, I["head"]], _unit(j[:, I["head"]] - j[:, I["neck"]])
    look = j[:, I["nose"]] - head
    forward = _unit(look - up * np.sum(look * up, axis=-1, keepdims=True))
    left = np.cross(up, forward)
    at = head + k * (centre[0] * left + centre[1] * up + centre[2] * forward)
    return at, at


def place(model, joints, k):
    """The model's parts on the joints (T, 20, 3) of a player with scale k (contract body-model, steps 2-4)."""
    j = np.asarray(joints, float)
    names, starts, ends, radii = [], [], [], []
    for part in model["parts"]:
        if "frame" in part:
            a, b = _trunk(j, part["frame"], k)
        elif "centre" in part:
            a, b = _head(j, part["centre"], k)
        else:
            p, q = j[:, I[part["from"]]], j[:, I[part["to"]]]
            a, b = p + part["share"][0] * (q - p), p + part["share"][1] * (q - p)
        names.append(part["name"])
        starts.append(a)
        ends.append(b)
        radii.append([part["radius"][0] * k, part["radius"][1] * k])
    return Placed(names, np.stack(starts, axis=1), np.stack(ends, axis=1), np.asarray(radii, float))


def forbidden(model):
    """Index pairs (i < j) of the parts that may not touch: every pair the model's contact table does not list."""
    names = [p["name"] for p in model["parts"]]
    touch = {frozenset(p) for p in model["touch"]}
    return [(i, j) for i, j in combinations(range(len(names)), 2) if frozenset((names[i], names[j])) not in touch]


def _share(point, a, b):
    length = np.linalg.norm(b - a, axis=-1)
    return np.where(length > 1e-12, np.linalg.norm(point - a, axis=-1) / np.maximum(length, 1e-12), 0.0)


def depths(placed, pairs):
    """Depth per frame and pair (T, len(pairs)): radii at the closest points of the two axes minus their distance (contract step 5)."""
    i, j = np.asarray([p[0] for p in pairs], int), np.asarray([p[1] for p in pairs], int)
    p0, p1, q0, q1 = placed.start[:, i], placed.end[:, i], placed.start[:, j], placed.end[:, j]
    cp, cq, d = segment_distance(p0, p1, q0, q1)
    s, t = _share(cp, p0, p1), _share(cq, q0, q1)
    ri = placed.radius[i, 0] + s * (placed.radius[i, 1] - placed.radius[i, 0])
    rj = placed.radius[j, 0] + t * (placed.radius[j, 1] - placed.radius[j, 0])
    return ri + rj - d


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
