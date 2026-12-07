"""Body presets of the template figure (helper module for tools/template_build.py, without Blender).

A preset names age and sex of a figure plus a few build values; tools/template_presets.json lists them together with the pinned sources. MakeHuman
describes a body by macro values between 0 and 1; `macros` converts a preset into them. Age: MakeHuman puts 1 year at 0, 11 years at 0.1875,
25 years at 0.5 and 90 years at 1, linear in between.

A built figure carries the fingerprint of the inputs it was built from (`fingerprint`); a figure whose fingerprint differs from that of the
current inputs is stale and is not listed (`split_current`).
"""
import hashlib
import json
import re
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
PRESETS = TOOLS / "template_presets.json"
# The scripts whose code shapes a built figure (template_build.py only fetches, runs and checks)
FINGERPRINT_TOOLS = ("body_model.py", "segment_geometry.py", "template_blender.py", "template_body.py", "template_boots.py", "template_cloth.py",
                     "template_faces.py", "template_garments.py", "template_hem.py", "template_preset.py", "template_profile.py", "template_skin.py")
AGE_POINTS = ((1.0, 0.0), (11.0, 0.1875), (25.0, 0.5), (90.0, 1.0))
SEXES = {"male": 1.0, "female": 0.0}
BUILD = ("muscle", "weight", "proportions")


def age_macro(years):
    """MakeHuman age value (0..1) of an age in years; outside 1..90 the ends."""
    years = min(max(float(years), AGE_POINTS[0][0]), AGE_POINTS[-1][0])
    for (a, va), (b, vb) in zip(AGE_POINTS, AGE_POINTS[1:]):
        if years <= b:
            return va + (years - a) / (b - a) * (vb - va)
    return AGE_POINTS[-1][1]


def macros(preset):
    """MakeHuman macro values of a preset: age, gender and the build values (default 0.5 each)."""
    if preset.get("sex") not in SEXES:
        raise ValueError(f"sex must be one of {sorted(SEXES)}, not {preset.get('sex')!r}")
    out = {"age": age_macro(preset["age"]), "gender": SEXES[preset["sex"]]}
    for key in BUILD:
        value = float(preset.get(key, 0.5))
        if not 0.0 <= value <= 1.0:
            raise ValueError(f"{key} must lie between 0 and 1, not {value}")
        out[key] = value
    return out


def load(path=PRESETS):
    """The presets file, checked: `default` names a preset, every preset has age and a known sex, every hair style an asset."""
    data = json.loads(Path(path).read_text())
    problems = check(data)
    if problems:
        raise ValueError("; ".join(problems))
    return data


def check(data):
    """Problems of a presets file as messages (empty when it is fine)."""
    problems = []
    if not isinstance(data, dict):
        return ["the presets file is not an object"]
    presets = data.get("presets")
    if not isinstance(presets, dict) or not presets:
        return ["presets must be a non-empty object"]
    if not isinstance(data.get("default"), str) or data["default"] not in presets:
        problems.append(f"default {data.get('default')!r} is not a preset")
    for name, preset in presets.items():
        if not re.fullmatch(r"[a-z0-9-]+", str(name)):
            problems.append(f"{name}: preset names use a-z, 0-9 and - only")
        if not isinstance(preset, dict):
            problems.append(f"{name}: not an object")
            continue
        try:
            macros(preset)
        except (KeyError, ValueError, TypeError) as err:
            problems.append(f"{name}: {err!r}" if isinstance(err, (KeyError, TypeError)) else f"{name}: {err}")
        if "skin" not in preset:
            problems.append(f"{name}: no skin")
    for key in ("face", "boots", "source", "budgetMB"):
        if key not in data:
            problems.append(f"no {key}")
    if not isinstance(data.get("hair"), dict):
        problems.append("hair must be an object")
    for style in ("short", "medium", "long"):
        if not str((data.get("hair") if isinstance(data.get("hair"), dict) else {}).get(style, "")).endswith(".mhclo"):
            problems.append(f"hair style {style} has no .mhclo asset")
    return problems


def output_name(preset_name):
    """File name of the built figure."""
    return f"template-{preset_name}.glb"


def within_budget(sizes, budget_mb):
    """True when the files (bytes) together stay within the download budget in MB."""
    return sum(sizes) <= budget_mb * 1_000_000


def fingerprint(data, preset_name, tools):
    """Fingerprint (sha256, hex) of the inputs a figure is built from: its preset, the hair, face and boots assets, the source pins and the
    contents of the build scripts (tools: {file name: bytes}). Other presets, the budget and the licence text do not enter it."""
    inputs = {"preset": data["presets"][preset_name], "hair": data["hair"], "face": data["face"], "boots": data["boots"], "source": data["source"],
              "standardFaces": data.get("standardFaces") or {},
              "tools": {name: hashlib.sha256(content).hexdigest() for name, content in tools.items()}}
    return hashlib.sha256(json.dumps(inputs, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def current_fingerprint(data, preset_name, folder=TOOLS):
    """Fingerprint of a preset with the build scripts as they are now in `folder`."""
    return fingerprint(data, preset_name, {name: (Path(folder) / name).read_bytes() for name in FINGERPRINT_TOOLS})


def split_current(found, current):
    """Built figures ({preset: {file, bytes, fingerprint}}) split by the fingerprints of the current inputs ({preset: fingerprint}): the
    entries built from the current inputs, and the names of the others (sorted): built from other inputs, without a fingerprint (built
    before fingerprints existed) or of a preset that is no longer defined."""
    built, stale = {}, []
    for name, entry in sorted(found.items()):
        if entry.get("fingerprint") and entry["fingerprint"] == current.get(name):
            built[name] = entry
        else:
            stale.append(name)
    return built, stale
