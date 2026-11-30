#!/usr/bin/env python3
"""Build the template figure of a body preset (tools/template_presets.json) with MakeHuman data in Blender.

    python3 tools/template_build.py PRESET [--out web/models/player] [--work data/work/template]
    python3 tools/template_build.py PRESET --check          # what a built figure contains (meshes, bones, size)

The sources are pinned (template_presets.json, `source`) and come through Nix: MPFB (the MakeHuman plugin for Blender) as GitHub archive of
a commit, the MakeHuman source (eyes) and the MakeHuman asset pack (skins, hair, eyebrows, eyelashes) from the nixpkgs revision in
`source.nixpkgs` (the asset pack is offline upstream; the Nix binary cache still has it under its content hash). Blender comes from the nixpkgs of
this repository's flake. MPFB is installed into a Blender profile of its own under WORK, the user's Blender settings stay untouched.

Writes OUT/template-PRESET.glb, OUT/presets.json (the presets file plus the built files) and OUT/LICENSE-template.txt. MPFB code is GPL and only runs
here; the data and therefore the built figure are CC0.
"""
import argparse
import atomic_write
import json
import os
import shutil
import struct
import subprocess
import sys
import zipfile
from pathlib import Path

import template_preset

ROOT = Path(__file__).resolve().parent.parent
BLENDER_SCRIPT = Path(__file__).resolve().parent / "template_blender.py"


def nix(args, env=None):
    """Output of a nix command (stripped); exit with its message when it fails."""
    run = subprocess.run(["nix", *args], capture_output=True, text=True, env=env)
    if run.returncode != 0:
        raise SystemExit(f"nix {' '.join(args[:2])} failed:\n{run.stderr.strip()[-2000:]}")
    return run.stdout.strip()


def fetch_sources(source):
    """Store paths of MPFB, the MakeHuman source and the asset pack; the hashes in `source` are checked by Nix."""
    mpfb = source["mpfb"]
    mpfb_path = nix(["eval", "--impure", "--raw", "--expr",
                     f'builtins.fetchTarball {{ url = "{mpfb["repository"]}/archive/{mpfb["commit"]}.tar.gz"; sha256 = "{mpfb["unpackedSha256"]}"; }}'])
    env = {**os.environ, "NIXPKGS_ALLOW_BROKEN": "1"}      # the MakeHuman package is marked broken, its sources are fine
    srcs = f'(builtins.getFlake "github:NixOS/nixpkgs/{source["nixpkgs"]}").legacyPackages.${{builtins.currentSystem}}.makehuman.srcs'
    paths = []
    for index, key in ((0, "makehuman"), (1, "assets")):
        expr = f"(builtins.elemAt {srcs} {index})"
        have = nix(["eval", "--impure", "--raw", "--expr", f"{expr}.outputHash"], env)
        if have != source[key]["nixHash"]:
            raise SystemExit(f"{key}: nixpkgs {source['nixpkgs']} has hash {have}, expected {source[key]['nixHash']}")
        paths.append(nix(["build", "--impure", "--no-link", "--print-out-paths", "--expr", expr], env))
    return Path(mpfb_path), Path(paths[0]), Path(paths[1])


def remove(path):
    """Delete a folder even when it holds read-only copies from the Nix store."""
    path = Path(path)
    if path.is_symlink() or path.is_file():
        path.unlink()
        return
    if not path.exists():
        return
    for p in [path, *path.rglob("*")]:
        if not p.is_symlink():
            p.chmod(p.stat().st_mode | 0o700)
    shutil.rmtree(path)


def copy_writable(src, dst):
    """Copy the files of a folder tree into dst (writable, unlike copies of the read-only Nix store); existing files are kept."""
    for path in Path(src).rglob("*"):
        if path.is_file():
            target = Path(dst) / path.relative_to(src)
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                shutil.copyfile(path, target)


def zip_folder(parent, name, target):
    """Zip parent/name as name/… with a fixed date (files in the Nix store are dated 1970, which ZIP cannot store)."""
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted((parent / name).rglob("*")):
            if path.is_file():
                info = zipfile.ZipInfo(str(path.relative_to(parent)), date_time=(1980, 1, 1, 0, 0, 0))
                info.external_attr = 0o644 << 16
                z.writestr(info, path.read_bytes(), zipfile.ZIP_DEFLATED)
    return str(target)


def blender(args, profile, check=True):
    """Run Blender from the flake's nixpkgs with the isolated profile."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("BLENDER_USER_")}      # the caller's directories would win over the isolated profile
    env["BLENDER_USER_RESOURCES"] = str(profile)
    cmd = ["nix", "shell", "--inputs-from", str(ROOT), "nixpkgs#blender", "--command", "blender", *args]
    run = subprocess.run(cmd, env=env, text=True, capture_output=True)
    if check and run.returncode != 0:
        raise SystemExit(f"blender failed:\n{(run.stdout + run.stderr)[-4000:]}")
    return run


def prepare_profile(work, mpfb, makehuman, assets, commit):
    """Blender profile with MPFB installed and its user data pointing at the assets; reused while the MPFB commit stays the same."""
    profile = work / "blender"
    marker = profile / "mpfb-commit"
    if not (marker.exists() and marker.read_text() == commit):
        remove(profile)
        profile.mkdir(parents=True)
        archive = zip_folder(mpfb / "src", "mpfb", work / "mpfb.zip")
        blender(["--command", "extension", "install-file", "-r", "user_default", "-e", archive], profile)
        marker.write_text(commit)
    data = profile / "extensions" / ".user" / "user_default" / "mpfb" / "data"
    remove(data)
    data.mkdir(parents=True)
    base = assets / "base"
    for sub in base.iterdir():
        if sub.is_dir() and sub.name != "eyes":
            (data / sub.name).symlink_to(sub)        # MPFB walks each asset folder from its top, so a link per folder is enough
    eyes = data / "eyes"                             # eyes: mesh and brown material from the MakeHuman source, more colours from the asset pack; real folders (MPFB does not follow links below the top)
    source = makehuman / "makehuman" / "data" / "eyes"
    for name in ("low-poly", "high-poly", "materials"):
        copy_writable(source / name, eyes / name)
    copy_writable(base / "eyes" / "materials", eyes / "materials")
    return profile


def glb_json(path):
    """The JSON chunk of a GLB file."""
    raw = Path(path).read_bytes()
    length, kind = struct.unpack_from("<II", raw, 12)
    if kind != 0x4E4F534A:
        raise ValueError(f"{path}: no JSON chunk")
    return json.loads(raw[20:20 + length])


def describe(path):
    """Meshes, bone names and size of a built figure."""
    g = glb_json(path)
    bones = [g["nodes"][j]["name"] for j in g["skins"][0]["joints"]] if g.get("skins") else []
    return {"file": Path(path).name, "bytes": Path(path).stat().st_size, "meshes": sorted(n["name"] for n in g["nodes"] if "mesh" in n), "bones": bones}


def write_outputs(out, data, built):
    """presets.json and LICENSE-template.txt next to the figures (LICENSE.txt stays the notice of the previous figure, player.glb)."""
    listing = {**data, "built": built}
    atomic_write.write_json(out / "presets.json", listing, trailing_newline=True, indent=2)
    s = data["source"]
    atomic_write.write_text(out / "LICENSE-template.txt",
        "template-*.glb – template figures of the viewer\n\n"
        f"{data['licence']}\n\n"
        f"MPFB: {s['mpfb']['repository']} commit {s['mpfb']['commit']} (code GPL, only run to build; data CC0)\n"
        f"MakeHuman: {s['makehuman']['repository']} commit {s['makehuman']['commit']} (eyes)\n"
        f"Asset pack: {s['assets']['repository']} {s['assets']['tag']}, Nix hash {s['assets']['nixHash']}\n"
        "Licence: CC0 1.0 Universal, https://creativecommons.org/publicdomain/zero/1.0/\n\n"
        "Rebuild: python3 tools/template_build.py PRESET\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("preset")
    ap.add_argument("--out", default=str(ROOT / "web" / "models" / "player"))
    ap.add_argument("--work", default=str(ROOT / "data" / "work" / "template"))
    ap.add_argument("--check", action="store_true", help="describe the built figure instead of building it")
    a = ap.parse_args()
    data = template_preset.load()
    if a.preset not in data["presets"]:
        raise SystemExit(f"unknown preset {a.preset}; presets: {', '.join(data['presets'])}")
    out, work = Path(a.out), Path(a.work)
    target = out / template_preset.output_name(a.preset)
    if a.check:
        if not target.exists():
            raise SystemExit(f"{target} is not built yet")
        info = describe(target)
        print(json.dumps(info, indent=2))
        if not template_preset.within_budget([info["bytes"]], data["budgetMB"]):
            raise SystemExit(f"{target.name}: {info['bytes'] / 1e6:.1f} MB, over the budget of {data['budgetMB']} MB")
        return
    work.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    mpfb, makehuman, assets = fetch_sources(data["source"])
    profile = prepare_profile(work, mpfb, makehuman, assets, data["source"]["mpfb"]["commit"])
    preset = data["presets"][a.preset]
    staged = work / f"{a.preset}.glb"              # built next to the log; the viewer's figure is replaced only by a finished build
    spec = {"name": a.preset, "macros": template_preset.macros(preset), "skin": preset["skin"], "hair": data["hair"], "face": data["face"], "boots": data["boots"],
            "output": str(staged), "tools": str(Path(__file__).resolve().parent)}
    spec_file = work / f"{a.preset}.json"
    spec_file.write_text(json.dumps(spec, indent=2))
    staged.unlink(missing_ok=True)
    run = blender(["-b", "--python-exit-code", "1", "--python", str(BLENDER_SCRIPT), "--", str(spec_file)], profile, check=False)
    log = work / f"{a.preset}.log"
    log.write_text(run.stdout + run.stderr)
    if run.returncode != 0 or not staged.exists():
        raise SystemExit(f"Blender did not build {target.name}; log: {log}\n{(run.stdout + run.stderr)[-3000:]}")
    info = describe(staged)
    if not template_preset.within_budget([info["bytes"]], data["budgetMB"]):
        raise SystemExit(f"{target.name}: {info['bytes'] / 1e6:.1f} MB, over the budget of {data['budgetMB']} MB; the published figure is unchanged")
    atomic_write.write_bytes(target, staged.read_bytes())
    built = {}
    for glb in sorted(out.glob("template-*.glb")):
        try:
            sibling = describe(glb)
        except (ValueError, KeyError, IndexError, struct.error, OSError) as err:      # a truncated file of another preset must not block this build
            print(f"warning: {glb.name} is not a readable figure and is not listed ({err})", file=sys.stderr)
            continue
        built[glb.stem.removeprefix("template-")] = {"file": sibling["file"], "bytes": sibling["bytes"]}
    if data["default"] in built:
        write_outputs(out, data, built)
    else:      # without the default preset the viewer rejects the catalogue; no catalogue keeps the previous figure as the fallback
        print(f"note: the default preset {data['default']} is not built yet; presets.json is not written (build it with tools/template_build.py {data['default']})", file=sys.stderr)
    print(f"{target}: {info['bytes'] / 1e6:.1f} MB, meshes {', '.join(info['meshes'])}, {len(info['bones'])} bones")


if __name__ == "__main__":
    main()
