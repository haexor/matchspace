#!/usr/bin/env python3
"""Measurements of the inventory (feature 031, task T015): what the figure is made of and how much picture the faces have. Read only; no network, no GPU.

Usage (from the repository root):
    .venv/bin/python specs/031-figure-and-face-quality/measure.py [--preset template-youth-14-male] [--scene veo-szene-nah-ki] [--out FILE.json]

Reads web/models/player/<preset>.glb (meshes: vertices, triangles, material; maps: size and kind), web/data/<scene>/faces/*.png (the face image of each
player), web/data/<scene>/looks.png and meta.json (the video texture: tile size per player). Prints markdown tables for inventory.md and writes the numbers
as JSON. Nothing in the output identifies a person: faces are listed by player id and pixel size only.
"""
import argparse
import json
from pathlib import Path
import struct
import sys

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def read_glb(path: Path) -> tuple:
    data = path.read_bytes()
    if data[:4] != b"glTF":
        raise ValueError(f"{path} is not a glb file")
    offset, doc, binary = 12, None, b""
    while offset < len(data):
        length, kind = struct.unpack("<I4s", data[offset:offset + 8])
        chunk = data[offset + 8:offset + 8 + length]
        if kind == b"JSON":
            doc = json.loads(chunk)
        elif kind == b"BIN\x00":
            binary = chunk
        offset += 8 + length
    return doc, binary


def image_size(doc: dict, binary: bytes, index: int) -> tuple:
    view = doc["bufferViews"][doc["images"][index]["bufferView"]]
    raw = np.frombuffer(binary[view.get("byteOffset", 0):view.get("byteOffset", 0) + view["byteLength"]], np.uint8)
    image = cv2.imdecode(raw, cv2.IMREAD_UNCHANGED)
    return (int(image.shape[1]), int(image.shape[0])) if image is not None else (0, 0)


def material_maps(doc: dict, binary: bytes, material: dict) -> dict:
    """The maps of a material by kind with their pixel size."""
    pbr = material.get("pbrMetallicRoughness", {})
    slots = {"baseColor": pbr.get("baseColorTexture"), "metallicRoughness": pbr.get("metallicRoughnessTexture"), "normal": material.get("normalTexture"),
             "occlusion": material.get("occlusionTexture"), "emissive": material.get("emissiveTexture")}
    maps = {}
    for kind, slot in slots.items():
        if slot is not None:
            texture = doc["textures"][slot["index"]]
            source = texture.get("source", next((e["source"] for e in texture.get("extensions", {}).values() if "source" in e), None))
            if source is None:
                continue
            maps[kind] = list(image_size(doc, binary, source))
    return maps


def figure(path: Path) -> dict:
    doc, binary = read_glb(path)
    meshes = []
    for node in doc["nodes"]:
        if "mesh" not in node:
            continue
        mesh = doc["meshes"][node["mesh"]]
        vertices = triangles = 0
        for primitive in mesh["primitives"]:
            vertices += doc["accessors"][primitive["attributes"]["POSITION"]]["count"]
            if "indices" in primitive:
                triangles += doc["accessors"][primitive["indices"]]["count"] // 3
        material = doc["materials"][mesh["primitives"][0]["material"]] if "material" in mesh["primitives"][0] else {}
        meshes.append({"node": node.get("name", mesh.get("name")), "vertices": vertices, "triangles": triangles, "material": material.get("name"),
                       "alphaMode": material.get("alphaMode", "OPAQUE"), "maps": material_maps(doc, binary, material),
                       "morphTargets": len(mesh.get("extras", {}).get("targetNames", []))})
    return {"file": path.name, "bytes": path.stat().st_size, "meshes": meshes, "images": len(doc.get("images", []))}


def faces(scene: str) -> dict:
    folder = ROOT / "web" / "data" / scene / "faces"
    sizes = {}
    for file in sorted(folder.glob("*.png")) if folder.is_dir() else []:
        image = cv2.imread(str(file), cv2.IMREAD_UNCHANGED)
        if image is not None:
            alpha = image[..., 3] if image.ndim == 3 and image.shape[2] == 4 else None
            sizes[file.stem] = {"size": [int(image.shape[1]), int(image.shape[0])], "alphaShare": float((alpha > 0).mean()) if alpha is not None else None}
    return sizes


def video_texture(scene: str) -> dict:
    meta = json.loads((ROOT / "web" / "data" / scene / "meta.json").read_text())
    looks = meta.get("looks", {})
    image = cv2.imread(str(ROOT / "web" / "data" / scene / looks.get("file", "looks.png")), cv2.IMREAD_UNCHANGED)
    return {"file": looks.get("file"), "tile": looks.get("tile"), "columns": looks.get("columns"), "headShare": looks.get("headShare"),
            "players": len(looks.get("players", {})), "imageSize": [int(image.shape[1]), int(image.shape[0])] if image is not None else None}


def video_boxes(scene: str) -> dict:
    """Height in pixels of the detection boxes in the video's lens pictures (the real pixel supply per player), from the fidelity inputs of the scene."""
    inputs = ROOT / "web" / "data" / scene / "fidelity" / "inputs.json"
    if not inputs.exists():
        return {}
    detections = json.loads((ROOT / json.loads(inputs.read_text())["detections"]).read_text())
    heights = [b[3] - b[1] for f in detections["frames"] for lens in ("left", "right") for b in f.get(lens, []) if b[4] >= 0.5 and b[5] in (0, 1)]
    if not heights:
        return {}
    q = np.percentile(heights, [10, 50, 90])
    return {"lensSize": detections.get("lensSize"), "boxes": len(heights), "heightPx": {"p10": round(float(q[0]), 1), "median": round(float(q[1]), 1), "p90": round(float(q[2]), 1)}}


def tables(result: dict) -> str:
    lines = [f"### Figure `{result['figure']['file']}` ({result['figure']['bytes'] / 1e6:.1f} MB)", "",
             "| Mesh | Vertices | Triangles | Material | Blend | Maps (px) |", "|------|---------:|----------:|----------|-------|-----------|"]
    for m in result["figure"]["meshes"]:
        maps = ", ".join(f"{k} {v[0]}x{v[1]}" for k, v in m["maps"].items()) or "none"
        lines.append(f"| {m['node']} | {m['vertices']} | {m['triangles']} | {m['material']} | {m['alphaMode']} | {maps} |")
    total_v = sum(m["vertices"] for m in result["figure"]["meshes"])
    total_t = sum(m["triangles"] for m in result["figure"]["meshes"])
    lines += ["", f"Total {total_v} vertices, {total_t} triangles in {len(result['figure']['meshes'])} meshes.", ""]
    for scene, data in result["scenes"].items():
        sizes = data["faces"]
        lines += [f"### Scene `{scene}`", "", f"Video texture: {data['videoTexture']}", "", f"Detection boxes in the video: {data['videoBoxes'] or 'none found'}", ""]
        if sizes:
            pixel = sorted({tuple(v["size"]) for v in sizes.values()})
            lines += [f"Face images: {len(sizes)} players, sizes {pixel}.", ""]
        else:
            lines += ["Face images: none (standard faces only).", ""]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--preset", default="template-youth-14-male")
    ap.add_argument("--scene", action="append")
    ap.add_argument("--out", default=str(ROOT / "data" / "work" / "figure-face-031" / "measure.json"))
    args = ap.parse_args(argv)
    scenes = args.scene or ["veo-szene-nah-ki", "veo-szene-722"]
    result = {"figure": figure(ROOT / "web" / "models" / "player" / f"{args.preset}.glb"),
              "scenes": {s: {"faces": faces(s), "videoTexture": video_texture(s), "videoBoxes": video_boxes(s)} for s in scenes}}
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(result, indent=1))
    print(tables(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
