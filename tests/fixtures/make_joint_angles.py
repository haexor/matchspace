"""Builds tests/fixtures/joint-angles.json (feature 027, T006): poses constructed from known angles; the expected values are the
construction parameters, not read back by tools/joint_angles.py. Run from the repository root: .venv/bin/python tests/fixtures/make_joint_angles.py"""
import json, math
import numpy as np
NAMES = ["pelvis","neck","head","nose","lShoulder","rShoulder","lElbow","rElbow","lWrist","rWrist","lHip","rHip","lKnee","rKnee","lAnkle","rAnkle","lHeel","rHeel","lToe","rToe"]
X, Y, Z = np.eye(3)
def rod(v, axis, deg):
    k = np.asarray(axis, float); k /= np.linalg.norm(k); a = math.radians(deg)
    return v*math.cos(a) + np.cross(k, v)*math.sin(a) + k*np.dot(k, v)*(1-math.cos(a))
def turn(frm, to, v):
    frm, to = frm/np.linalg.norm(frm), to/np.linalg.norm(to)
    ax = np.cross(frm, to); s = np.linalg.norm(ax)
    if s < 1e-12: return v.copy()
    return rod(v, ax, math.degrees(math.atan2(s, np.dot(frm, to))))
def unit(v): return v/np.linalg.norm(v)
def leg(p, side, thigh, shank, foot):
    hip = p[side+"Hip"]; knee = hip + 0.43*unit(thigh); ankle = knee + 0.42*unit(shank)
    s, f = -unit(shank), unit(foot)
    heel = ankle - 0.07*s - 0.05*f
    p[side+"Knee"], p[side+"Ankle"], p[side+"Heel"], p[side+"Toe"] = knee, ankle, heel, heel + 0.22*f
def arm(p, side, upper, fore):
    e = p[side+"Shoulder"] + 0.28*unit(upper); p[side+"Elbow"] = e; p[side+"Wrist"] = e + 0.25*unit(fore)
def standing():
    p = {"pelvis": np.array([0, 0, .95]), "neck": np.array([0, 0, 1.45]), "head": np.array([0, 0, 1.62]), "nose": np.array([.1, 0, 1.62]),
         "lShoulder": np.array([0, .18, 1.42]), "rShoulder": np.array([0, -.18, 1.42]), "lHip": np.array([0, .1, .95]), "rHip": np.array([0, -.1, .95])}
    for s in "lr":
        leg(p, s, -Z, -Z, X); arm(p, s, -Z, -Z)
    return p
def out(name, p, expected, violations=()):
    return {"name": name, "joints": [[round(float(c), 6) for c in p[n]] for n in NAMES], "expected": expected,
            "violations": [{"key": k, "excess": e} for k, e in violations]}
poses = []
zero_l = {f"{j}.{s}": 0 for j in ["hip.flexion","hip.extension","hip.abduction","hip.adduction","knee.flexion","knee.extension","ankle.dorsiflexion",
         "ankle.plantarflexion","ankle.inversion","ankle.eversion","shoulder.flexion","shoulder.extension","shoulder.abduction","elbow.flexion"] for s in "lr"}
undef = {f"{j}.{s}": None for j in ["hip.internalRotation","hip.externalRotation","shoulder.internalRotation",
         "shoulder.externalRotation","shoulder.horizontalAdduction"] for s in "lr"}
# 028 R1: the foot's turn is read at every knee bend (against the hips' forward plane while the knee is nearly straight)
undef.update({f"ankle.{d}.{s}": 0 for d in ("footTurnOut", "footTurnIn") for s in "lr"})
poses.append(out("standing", standing(), {**zero_l, **undef, "spine.rotation": 0, "spine.lateralBend": 0, "neck.flexion": 0, "neck.extension": 0,
                                          "neck.lateralBend": 0, "neck.rotation": 0}))
p = standing(); leg(p, "l", X, -Z, X)
poses.append(out("knee bent 90, foot square to the shank", p, {"hip.flexion.l": 90, "knee.flexion.l": 90, "ankle.dorsiflexion.l": 0, "ankle.plantarflexion.l": 0,
    "hip.internalRotation.l": 0, "hip.externalRotation.l": 0, "ankle.footTurnOut.l": 0, "ankle.footTurnIn.l": 0, "ankle.inversion.l": 0}))
p = standing(); leg(p, "l", X, -Z, rod(X, Z, 50))
poses.append(out("knee bent 90, foot turned out 50", p, {"ankle.footTurnOut.l": 50, "ankle.footTurnIn.l": 0, "knee.flexion.l": 90},
                 [("ankle.footTurnOut.l", 5)]))
p = standing(); leg(p, "l", X, -Z, rod(X, Y, -80))
poses.append(out("knee bent 90, toes folded along the shin", p, {"ankle.dorsiflexion.l": 80, "ankle.footTurnOut.l": None, "ankle.footTurnIn.l": None},
                 [("ankle.dorsiflexion.l", 50)]))
p = standing(); leg(p, "r", X, -Z, rod(X, Z, -50))
poses.append(out("right knee bent 90, foot turned out 50", p, {"ankle.footTurnOut.r": 50, "ankle.footTurnIn.r": 0}, [("ankle.footTurnOut.r", 5)]))
p = standing(); leg(p, "l", -Z, -Z, rod(X, Y, -60))
poses.append(out("toes folded onto the shin", p, {"ankle.dorsiflexion.l": 60, "ankle.plantarflexion.l": 0}, [("ankle.dorsiflexion.l", 30)]))
p = standing(); leg(p, "l", -Z, -Z, rod(X, Y, 50))
poses.append(out("foot pointed 50", p, {"ankle.plantarflexion.l": 50, "ankle.dorsiflexion.l": 0}))
t = rod(-Z, Y, -130)
p = standing(); leg(p, "l", t, t, turn(-Z, t, X))
poses.append(out("thigh 130 forward, knee straight", p, {"hip.flexion.l": 130, "knee.flexion.l": 0, "hip.internalRotation.l": None,
    "ankle.dorsiflexion.l": 0}, [("hip.flexion.l", 10)]))
p = standing(); leg(p, "l", t, turn(-Z, t, -X), turn(-Z, t, turn(-Z, -X, X)))
poses.append(out("thigh 130 forward, knee bent 90", p, {"hip.flexion.l": 130, "knee.flexion.l": 90, "hip.internalRotation.l": 0, "hip.externalRotation.l": 0,
    "ankle.dorsiflexion.l": 0, "ankle.footTurnOut.l": 0}))
p = standing(); leg(p, "l", rod(-Z, X, -30), rod(-Z, X, -30), X)
# foot flat in the world, leg leaning inwards 30 (adducted): heel and toe as when standing, ankle above the heel
p["lHeel"] = p["lAnkle"] + np.array([-0.05, 0, -0.07]); p["lToe"] = p["lHeel"] + 0.22*X
poses.append(out("foot flat, shank leaning 30 inwards", p, {"ankle.eversion.l": 30, "ankle.inversion.l": 0, "hip.adduction.l": 30, "ankle.dorsiflexion.l": 0},
                 [("ankle.eversion.l", 5)]))
p = standing()
for n in ["lShoulder","rShoulder","lElbow","rElbow","lWrist","rWrist","nose"]:
    p[n] = rod(p[n], Z, 30)
poses.append(out("shoulders turned 30", p, {"spine.rotation": 30, "spine.lateralBend": 0, "neck.rotation": 0, "shoulder.flexion.l": 0}))
p = standing()
for n in ["lShoulder","rShoulder","lElbow","rElbow","lWrist","rWrist","head","nose"]:
    p[n] = p["neck"] + rod(p[n] - p["neck"], X, 30)
poses.append(out("shoulders bent 30 to the side", p, {"spine.lateralBend": 30, "spine.rotation": 0, "neck.lateralBend": 30}, [("spine.lateralBend", 5)]))
for deg, viol in ((90, [("neck.rotation", 5)]), (87, [])):
    p = standing(); p["nose"] = p["head"] + 0.1*rod(X, Z, deg)
    poses.append(out(f"head turned {deg}", p, {"neck.rotation": deg, "neck.flexion": 0, "neck.lateralBend": 0}, viol))
p = standing(); p["head"] = p["neck"] + 0.17*rod(Z, Y, 40); p["nose"] = p["head"] + 0.1*rod(X, Y, 40)
poses.append(out("head bent 40 forward", p, {"neck.flexion": 40, "neck.extension": 0, "neck.rotation": 0}))
p = standing(); arm(p, "l", -Z, X)
poses.append(out("elbow bent 90, forearm forward", p, {"elbow.flexion.l": 90, "shoulder.externalRotation.l": 0, "shoulder.internalRotation.l": 0}))
p = standing(); arm(p, "l", -Z, rod(X, Z, 115))
poses.append(out("forearm turned out 115", p, {"elbow.flexion.l": 90, "shoulder.externalRotation.l": 115}, [("shoulder.externalRotation.l", 5)]))
p = standing(); arm(p, "r", -Z, rod(X, Z, -115))
poses.append(out("right forearm turned out 115", p, {"shoulder.externalRotation.r": 115}, [("shoulder.externalRotation.r", 5)]))
p = standing(); arm(p, "l", X, X)
poses.append(out("arm forward", p, {"shoulder.flexion.l": 90, "shoulder.extension.l": 0, "shoulder.horizontalAdduction.l": 90, "elbow.flexion.l": 0}))
p = standing(); arm(p, "l", rod(-Z, Y, 80), rod(-Z, Y, 80))
poses.append(out("arm 80 behind", p, {"shoulder.extension.l": 80, "shoulder.flexion.l": 0}, [("shoulder.extension.l", 5)]))
p = standing(); arm(p, "l", Y, Y)
poses.append(out("arm out to the side", p, {"shoulder.abduction.l": 90, "shoulder.flexion.l": None, "shoulder.horizontalAdduction.l": 0}))
# 028 T006: the foot's turn at every knee bend and the knee's overstretch against the hips' forward plane
p = standing(); leg(p, "l", -Z, -Z, rod(X, Z, -20))
poses.append(out("straight leg, foot turned in 20", p, {"ankle.footTurnIn.l": 20, "ankle.footTurnOut.l": 0, "knee.flexion.l": 0},
                 [("ankle.footTurnIn.l", 10)]))
p = standing(); leg(p, "l", -Z, -Z, rod(X, Z, 20))
poses.append(out("straight leg, foot turned out 20", p, {"ankle.footTurnOut.l": 20, "ankle.footTurnIn.l": 0, "knee.flexion.l": 0}))
# A 90° knee bend defines the foot plane fully. The hips-front fallback is
# parallel to the shank here, so its zero vector must not poison the reading.
p = standing(); leg(p, "l", -Z, -Y, X)
poses.append(out("knee bent 90 across the shank, foot across", p,
                 {"knee.flexion.l": 90, "ankle.footTurnIn.l": 90, "ankle.footTurnOut.l": 0},
                 [("ankle.footTurnIn.l", 65), ("hip.externalRotation.l", 35)]))
for bend in (9, 19, 20, 21, 31):
    shank = rod(-Z, Y, bend)                       # folded back in the hips' forward plane
    p = standing(); leg(p, "l", -Z, shank, rod(rod(X, Y, bend), -shank, -15))
    allowed = 10 + bend / 90 * 15                  # the table's footTurnIn by knee flexion: 10° straight, 25° at 90°
    poses.append(out(f"knee bent {bend}, foot turned in 15", p, {"knee.flexion.l": bend, "ankle.footTurnIn.l": 15, "ankle.footTurnOut.l": 0,
                                                                "ankle.dorsiflexion.l": 0},
                     [("ankle.footTurnIn.l", round(15 - allowed, 2))] if 15 - allowed > 3 else []))
p = standing(); leg(p, "l", -Z, rod(-Z, Y, -10), rod(X, Y, -10))
poses.append(out("knee overstretched 10", p, {"knee.extension.l": 10, "knee.flexion.l": 0}, [("knee.extension.l", 5)]))
shank = unit(np.array([math.tan(math.radians(2)), math.tan(math.radians(12)), -1.0]))
p = standing(); leg(p, "l", -Z, shank, X)
p["lToe"] = p["lHeel"] + 0.22*unit(X - np.dot(X, shank)*shank)
poses.append(out("knee bent 12 sideways and 2 forward", p, {"knee.extension.l": 2, "knee.flexion.l": 0}))
fix = {"note": "Poses of the 20-joint skeleton (x forward, y left, z up) built from known angles; expected: degrees, null = undefined. "
       "Built by tests/fixtures/make_joint_angles.py (027 T006, 028 T006); shared by tests/test_joint_angles.py and web/app/lib/scene/joint-angles.test.ts.",
       "names": NAMES, "tolerance": 0.1, "poses": poses}
open("tests/fixtures/joint-angles.json", "w").write(json.dumps(fix, indent=1) + "\n")
print(len(poses))
