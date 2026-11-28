#!/usr/bin/env python3
"""Natural movement sequences (standing, walking, running) as a template for the pose (helper module).

The body model web/models/Xbot.glb comes with recorded movements of a human
(motion capture, Mixamo): standing, walking, running, each in place. From these the
directions of the bones of the 20-joint skeleton are read and made
retrievable by step phase and speed. This template fills in everything the video does not show: occluded players,
undetected joints, the depth of the pose. It replaces the earlier, hand-built
run cycle.

Phase 0 is the moment the left foot lands in front; one revolution (2π) is a double step.
Body system: x forward, y left, z up.

To have a look:
    .venv/bin/python tools/motion_clips.py            # prints speed and step frequency of the templates
"""
import json
import math
import struct
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from synth_poses import NAMES  # noqa: E402

MODEL = Path(__file__).parent.parent / "web" / "models" / "Xbot.glb"
PREFIX = "mixamorig:"
SAMPLES = 48          # sample points per double step
I = {n: i for i, n in enumerate(NAMES)}
PARENT = {"neck": "pelvis", "head": "neck", "nose": "head", "lShoulder": "neck", "rShoulder": "neck",
          "lElbow": "lShoulder", "rElbow": "rShoulder", "lWrist": "lElbow", "rWrist": "rElbow",
          "lHip": "pelvis", "rHip": "pelvis", "lKnee": "lHip", "rKnee": "rHip", "lAnkle": "lKnee", "rAnkle": "rKnee",
          "lHeel": "lAnkle", "rHeel": "rAnkle", "lToe": "lHeel", "rToe": "rHeel"}
ORDER = [n for n in NAMES if n != "pelvis"]
MAX_CADENCE = 1.75    # double steps per second in a sprint
SPRINT = 8.0          # m/s
STANDING = 0.5        # m/s: below this the player is standing (the measured path jitters by a few decimetres per second)
GAIT_RAMP = 0.25      # m/s above STANDING until the legs show the full knee flexion of the gait


def _quat_matrix(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


class _Glb:
    def __init__(self, path):
        raw = Path(path).read_bytes()
        size = struct.unpack("<I", raw[12:16])[0]
        self.g = json.loads(raw[20:20 + size])
        self.bin = raw[20 + size + 8:]
        self.nodes = self.g["nodes"]
        self.parent = {c: i for i, n in enumerate(self.nodes) for c in n.get("children", [])}
        self.index = {n.get("name"): i for i, n in enumerate(self.nodes)}

    def accessor(self, i):
        a = self.g["accessors"][i]
        view = self.g["bufferViews"][a["bufferView"]]
        width = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[a["type"]]
        offset = view.get("byteOffset", 0) + a.get("byteOffset", 0)
        return np.frombuffer(self.bin, np.float32, a["count"] * width, offset).reshape(a["count"], width)

    def world(self, local):
        """local: {node: (t, q, s)} overrides the rest pose. Returns: per node (rotation 3×3 including scale, location)."""
        cache = {}

        def solve(i):
            if i in cache:
                return cache[i]
            n = self.nodes[i]
            t, q, s = local.get(i, (n.get("translation", [0, 0, 0]), n.get("rotation", [0, 0, 0, 1]), n.get("scale", [1, 1, 1])))
            m, t = _quat_matrix(q) * np.asarray(s, float), np.asarray(t, float)
            if i in self.parent:
                pm, pt = solve(self.parent[i])
                m, t = pm @ m, pm @ t + pt
            cache[i] = (m, t)
            return cache[i]
        return solve

    def clip(self, name):
        """Returns: times (n) and per time a dict node -> (t, q, s)."""
        anim = next(a for a in self.g["animations"] if a["name"] == name)
        times, tracks = None, {}
        for ch in anim["channels"]:
            sampler = anim["samplers"][ch["sampler"]]
            t = self.accessor(sampler["input"])[:, 0]
            times = t if times is None or len(t) > len(times) else times
            tracks.setdefault(ch["target"]["node"], {})[ch["target"]["path"]] = (t, self.accessor(sampler["output"]))
        frames = []
        for now in times:
            local = {}
            for node, paths in tracks.items():
                n = self.nodes[node]
                value = {}
                for path, default in (("translation", [0, 0, 0]), ("rotation", [0, 0, 0, 1]), ("scale", [1, 1, 1])):
                    if path in paths:
                        t, v = paths[path]
                        k = int(np.clip(np.searchsorted(t, now), 0, len(t) - 1))
                        value[path] = v[k]
                    else:
                        value[path] = n.get(path, default)
                local[node] = (value["translation"], value["rotation"], value["scale"])
            frames.append(local)
        return times, frames


def _joints(glb, local, rest_foot):
    """20 joints in the body system (x forward, y left, z up) from a pose of the model."""
    solve = glb.world(local)
    to_body = np.array([[0, 0, 1.0], [1.0, 0, 0], [0, 1.0, 0]])  # glTF: x left, y up, z forward

    def at(name):
        return to_body @ solve(glb.index[PREFIX + name])[1]

    def turn(name):
        m = solve(glb.index[PREFIX + name])[0]
        return to_body @ (m / np.linalg.norm(m[:, 0]))
    out = np.zeros((20, 3))
    out[I["lHip"]], out[I["rHip"]] = at("LeftUpLeg"), at("RightUpLeg")
    out[I["pelvis"]] = (out[I["lHip"]] + out[I["rHip"]]) / 2
    out[I["neck"]] = at("Neck")
    out[I["head"]] = at("Head") + 0.45 * (at("HeadTop_End") - at("Head"))
    out[I["nose"]] = out[I["head"]] + turn("Head") @ np.array([0, 0, 0.1]) / 1.0
    for s, side in (("l", "Left"), ("r", "Right")):
        out[I[s + "Shoulder"]], out[I[s + "Elbow"]], out[I[s + "Wrist"]] = at(side + "Arm"), at(side + "ForeArm"), at(side + "Hand")
        out[I[s + "Knee"]], out[I[s + "Ankle"]] = at(side + "Leg"), at(side + "Foot")
        # Sole: horizontal in the rest pose; heel 6 cm behind, toe 19 cm in front of the ankle, both 7 cm lower
        r = turn(side + "Foot") @ rest_foot[side].T
        out[I[s + "Heel"]] = out[I[s + "Ankle"]] + r @ np.array([-0.06, 0, -0.07])
        out[I[s + "Toe"]] = out[I[s + "Ankle"]] + r @ np.array([0.19, 0, -0.07])
    return out


def _directions(joints):
    d = np.zeros(joints.shape)
    for name in ORDER:
        v = joints[..., I[name], :] - joints[..., I[PARENT[name]], :]
        d[..., I[name], :] = v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
    return d


def _cycle(glb, name, rest_foot):
    """One double step, resampled to SAMPLES sample points, phase 0 = left foot lands in front. Returns: joints, speed, duration."""
    times, frames = glb.clip(name)
    joints = np.array([_joints(glb, f, rest_foot) for f in frames])
    if np.allclose(joints[0], joints[-1], atol=0.02):   # the last frame repeats the first
        times, joints = times[:-1], joints[:-1]
        period = float(times[-1] - times[0] + (times[1] - times[0]))
    else:
        period = float(times[-1] - times[0] + (times[1] - times[0]))
    rel = joints - joints[:, :1]
    start = int(np.argmax(rel[:, I["lAnkle"], 0]))
    joints = np.roll(joints, -start, axis=0)
    n = len(joints)
    src = np.arange(SAMPLES) * n / SAMPLES
    a = src.astype(int) % n
    w = (src - src.astype(int))[:, None, None]
    even = joints[a] * (1 - w) + joints[(a + 1) % n] * w
    # Speed: this is how fast the planted foot moves backwards relative to the pelvis
    rel = even - even[:, :1]
    back = []
    for foot in ("lAnkle", "rAnkle"):
        x, z = rel[:, I[foot], 0], even[:, I[foot], 2]
        v = (np.roll(x, -1) - np.roll(x, 1)) / (2 * period / SAMPLES)
        low = z < np.percentile(z, 35)
        back.append(-np.median(v[low]))
    return even, float(np.mean(back)), period


class Clips:
    def __init__(self, path=MODEL):
        glb = _Glb(path)
        rest_solve = glb.world({})
        to_body = np.array([[0, 0, 1.0], [1.0, 0, 0], [0, 1.0, 0]])
        rest_foot = {}
        for side in ("Left", "Right"):
            m = rest_solve(glb.index[PREFIX + side + "Foot"])[0]
            rest_foot[side] = to_body @ (m / np.linalg.norm(m[:, 0]))
        walk, self.walk_speed, walk_period = _cycle(glb, "walk", rest_foot)
        run, self.run_speed, run_period = _cycle(glb, "run", rest_foot)
        _, idle = glb.clip("idle")
        stand = np.mean([_joints(glb, f, rest_foot) for f in idle], axis=0)
        self.walk, self.run = _directions(walk), _directions(run)
        self.idle = _directions(stand)
        self.walk_cadence, self.run_cadence = 1 / walk_period, 1 / run_period
        self.run_mean = self.run.mean(axis=0)

    def cadence(self, speed):
        """Double steps per second at this speed (m/s)."""
        speed = np.asarray(speed, float)
        return np.interp(speed, [0.0, self.walk_speed, self.run_speed, SPRINT],
                         [0.75 * self.walk_cadence, self.walk_cadence, self.run_cadence, MAX_CADENCE])

    def directions(self, phase, speed):
        """Bone directions (..., 20, 3) in the body system for phase (rad) and speed (m/s); both of the same shape."""
        phase, speed = np.asarray(phase, float), np.asarray(speed, float)
        pos = (phase % (2 * math.pi)) / (2 * math.pi) * SAMPLES
        a = pos.astype(int) % SAMPLES
        w = (pos - np.floor(pos))[..., None, None]
        walk = self.walk[a] * (1 - w) + self.walk[(a + 1) % SAMPLES] * w
        run = self.run[a] * (1 - w) + self.run[(a + 1) % SAMPLES] * w
        s = speed[..., None, None]
        to_run = np.clip((s - self.walk_speed) / (self.run_speed - self.walk_speed), 0, 1)
        # above the speed of the template: enlarge the swing around the mean running pose
        extra = np.clip((s - self.run_speed) / self.run_speed, 0, 1) * 0.35
        fast = run + extra * (run - self.run_mean)
        slow = self._slow(walk, s)
        d = np.where(s <= self.walk_speed, slow, walk * (1 - to_run) + fast * to_run)
        d = d / np.maximum(np.linalg.norm(d, axis=-1, keepdims=True), 1e-9)
        d[..., I["pelvis"], :] = 0
        return d

    def _slow(self, walk, s):
        """Slow walking: shorter steps, but the same knee flexion in the swing as when walking.

        If standing and walking are simply blended, every angle gets smaller, including the knee flexion; the leg
        then swings stiff like a stilt. Here only the swing of the thighs (and arms) is reduced to
        the shorter stride length. Lower leg and foot follow with the angles of the gait."""
        def unit(v):
            return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)

        def carry(u, v, w):  # rotates w with the shortest rotation that takes u onto v
            k, c = np.cross(u, v), (u * v).sum(axis=-1, keepdims=True)
            return w * c + np.cross(k, w) + k * (k * w).sum(axis=-1, keepdims=True) / np.maximum(1 + c, 1e-6)

        gait = np.clip((s - STANDING) / GAIT_RAMP, 0, 1)
        gait = gait * gait * (3 - 2 * gait)
        stride = (s / self.cadence(s[..., 0, 0])[..., None, None]) / (self.walk_speed / self.walk_cadence)
        swing = np.clip(stride, 0, 1) * gait
        idle = np.broadcast_to(self.idle, walk.shape)
        d = unit(idle * (1 - swing) + walk * swing)
        for side in "lr":
            hip, knee, ankle = I[side + "Knee"], I[side + "Ankle"], [I[side + "Heel"], I[side + "Toe"]]
            thigh = d[..., hip, :]
            shank = carry(walk[..., hip, :], walk[..., knee, :], thigh)
            shank = unit(idle[..., knee, :] * (1 - gait[..., 0, :]) + shank * gait[..., 0, :])
            d[..., knee, :] = shank
            for f in ankle:
                foot = carry(walk[..., knee, :], shank, walk[..., f, :])
                d[..., f, :] = unit(idle[..., f, :] * (1 - gait[..., 0, :]) + foot * gait[..., 0, :])
        return d


@lru_cache(maxsize=1)
def load():
    return Clips()


if __name__ == "__main__":
    c = load()
    print(f"Walking: {c.walk_speed:.2f} m/s at {c.walk_cadence:.2f} double steps/s; running: {c.run_speed:.2f} m/s at {c.run_cadence:.2f}")
    print("Step frequency at 0/2/4/6/8 m/s:", np.round(c.cadence([0, 2, 4, 6, 8]), 2))
