#!/usr/bin/env python3
"""Recomputes the motion (paths and poses) of a finished scene and keeps the previous one next to it.

A scene folder holds more than the motion: looks, faces, kit sheets, figure presets, events. To judge a change of the pose chain the
motion has to be rebuilt without touching the rest. This tool runs the scene pipeline (tools/veo_scene.py) with the arguments of the run
the scene came from into a temporary folder, checks that it produced the same entities in the same order and the same number of frames,
moves the scene's current `poses/` and `tracks.bin` (with a copy of meta.json) into `motion.previous/` (only the first time: the previous motion stays the one before
the whole piece of work until the owner accepts it) and copies the new `poses/`, `tracks.bin`, `motion/raw.npz` in. meta.json gets the
new `poses` block, the new `filled` list, the build's `bodyCollision` and `spacing` reports and `motion: {version, previous}`; everything else stays.
The build corrects body parts not through each other with the team's figures; players that wear a figure of their own
(`entities[].figure`, tools/body_girth.py) are then corrected again with its body model (tools/body_collision.py).

Usage:
    .venv/bin/python tools/motion_update.py SCENE [--match-tracks] -- <arguments of tools/veo_scene.py for the run the scene came from>
    .venv/bin/python tools/motion_update.py SCENE --drop-previous

The last positional argument of veo_scene.py (the output folder) is replaced by the temporary folder. Prints the time of the run.
--match-tracks: the scene was built with other entity ids (e.g. before shirt numbers were read); the rebuilt entities are paired with
the scene's by their positions and take the scene's ids and order (tools/entity_align.py).
Contract: specs/018-natural-motion/contracts/cli.md. Tests: tests/test_motion_update.py.
"""
import datetime
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import body_collision  # noqa: E402
import entity_align  # noqa: E402

PREVIOUS = "motion.previous"
MOVED = ("poses", "tracks.bin")
COPIED = ("poses", "tracks.bin", "motion")
SCENE_ARGS = 8   # positional arguments of tools/veo_scene.py; the last one is the output folder


class Mismatch(Exception):
    """The rebuilt motion does not belong to the scene (other entities, order or length)."""


class Staging(RuntimeError):
    """The staging folder of the previous motion cannot be recovered (a staged and a scene entry of the same name)."""


def code_version() -> str:
    """Short commit of the code that computed the motion, with '-dirty' when tools/ has uncommitted changes."""
    here = Path(__file__).parent
    try:
        head = subprocess.run(["git", "-C", str(here), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(here), "status", "--porcelain", "--", "."], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return head + ("-dirty" if dirty else "")


def pipeline_args(args: list, out_dir) -> list:
    """veo_scene.py arguments with the output folder replaced; --squad FILE is passed through."""
    args = list(args)
    extra = []
    if "--squad" in args:
        i = args.index("--squad")
        extra, args[i:i + 2] = args[i:i + 2], []
    if len(args) != SCENE_ARGS:
        raise ValueError(f"tools/veo_scene.py takes {SCENE_ARGS} positional arguments, got {len(args)}")
    return args[:-1] + [str(out_dir)] + extra


def check_match(scene_meta: dict, new_meta: dict) -> None:
    old = [e["id"] for e in scene_meta["entities"]]
    new = [e["id"] for e in new_meta["entities"]]
    if scene_meta["frames"] != new_meta["frames"]:
        raise Mismatch(f"frames differ: scene {scene_meta['frames']}, rebuilt {new_meta['frames']}")
    if old != new:
        gone, added = sorted(set(old) - set(new)), sorted(set(new) - set(old))
        raise Mismatch(f"entities differ: missing {gone}, new {added}" if gone or added else "entities in a different order")


def recover(staging, scene) -> bool:
    """Moves the originals an interrupted staging still holds back into the scene and removes the staging folder.

    Returns whether there was a staging folder. A name that exists in both places is not touched: Staging is raised and both copies stay."""
    staging, scene = Path(staging), Path(scene)
    if not staging.exists():
        return False
    for name in MOVED:
        staged, target = staging / name, scene / name
        if staged.exists() and target.exists():
            raise Staging(f"{staged} and {target} both exist; nothing removed")
    for name in MOVED:
        staged = staging / name
        if staged.exists():
            shutil.move(str(staged), str(scene / name))
    shutil.rmtree(staging)
    return True


def update(scene, build, version=None, reason="pose chain changed", match_tracks=False) -> float:
    """Rebuilds the motion of `scene`; build(out_dir) runs the pipeline into out_dir. Returns the seconds the build took.

    match_tracks: when the ids differ, give the rebuilt entities the scene's ids and order by pairing their tracks (tools/entity_align.py)."""
    scene = Path(scene)
    previous = scene / PREVIOUS
    if not previous.exists():
        recover(scene / f".{PREVIOUS}.tmp", scene)
    meta = json.loads((scene / "meta.json").read_text())
    version = version or code_version()
    with tempfile.TemporaryDirectory(dir=scene.parent, prefix=f".{scene.name}.motion-") as tmp:
        out = Path(tmp)
        began = time.monotonic()
        build(out)
        seconds = time.monotonic() - began
        new_meta = json.loads((out / "meta.json").read_text())
        same = [e["id"] for e in meta["entities"]] == [e["id"] for e in new_meta["entities"]]
        if match_tracks and not same and meta["frames"] == new_meta["frames"]:
            absorbed = {}
            try:
                renamed = entity_align.align(out, scene, meta, absorbed)
            except entity_align.Unpaired as err:
                raise Mismatch(str(err)) from err
            if renamed:
                print("renamed to the scene's ids: " + ", ".join(f"{a} -> {b}" for a, b in renamed.items()), flush=True)
            for field in ("events", "ballContacts", "ballHeld"):
                for item in meta.get(field, []):
                    if item.get("player") in absorbed:
                        item["player"] = absorbed[item["player"]]
            new_meta = json.loads((out / "meta.json").read_text())
        check_match(meta, new_meta)
        previous = scene / PREVIOUS
        if not previous.exists():
            staging = scene / f".{PREVIOUS}.tmp"
            staging.mkdir()
            moved = []
            try:
                for name in MOVED:
                    if (scene / name).exists():
                        shutil.move(str(scene / name), str(staging / name))
                        moved.append(name)
                atomic_write.write_json(staging / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)   # readers of the old poses need its layout
                atomic_write.write_json(staging / "note.json", {"date": datetime.date.today().isoformat(), "version": meta.get("motion", {}).get("version", "before 018"),
                                                                "reason": reason}, trailing_newline=True, indent=2)
            except BaseException:
                for name in moved:
                    shutil.move(str(staging / name), str(scene / name))
                shutil.rmtree(staging, ignore_errors=True)
                raise
            staging.rename(previous)
        for name in COPIED:
            target, source = scene / name, out / name
            if not source.exists():
                continue
            if target.is_dir():
                shutil.rmtree(target)
            elif target.exists():
                target.unlink()
            shutil.move(str(source), str(target))
        meta["poses"] = new_meta["poses"]
        if "filled" in new_meta:
            meta["filled"] = new_meta["filled"]
        meta["motion"] = {"version": version, "previous": f"{PREVIOUS}/"}
        if "nature" in new_meta.get("motion", {}):   # joint range and crouch counts of the build (feature 027)
            meta["motion"]["nature"] = new_meta["motion"]["nature"]
        for report in ("bodyCollision", "spacing"):      # what the build did to these paths and poses
            if report in new_meta:
                meta[report] = new_meta[report]
            else:
                meta.pop(report, None)
        atomic_write.write_json(scene / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)
    figured = {e["id"] for e in meta["entities"] if e.get("kind") == "player" and e.get("figure")}
    if figured:     # the build knew only the team presets; these players wear a figure of their own (tools/body_girth.py)
        body_collision.correct_step(scene, figured)
    return seconds


def drop_previous(scene) -> bool:
    """Removes motion.previous/ and meta.motion.previous (after acceptance). Returns whether there was one."""
    scene = Path(scene)
    had = (scene / PREVIOUS).exists()
    shutil.rmtree(scene / PREVIOUS, ignore_errors=True)
    meta = json.loads((scene / "meta.json").read_text())
    if "previous" in meta.get("motion", {}):
        del meta["motion"]["previous"]
        atomic_write.write_json(scene / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)
    return had


def run_pipeline(args: list):
    """build() for update(): tools/veo_scene.py with the given arguments, output into the temporary folder; log next to it."""
    def build(out_dir):
        command = [sys.executable, "-u", str(Path(__file__).parent / "veo_scene.py")] + pipeline_args(args, out_dir)
        with open(Path(out_dir).parent / f"{Path(out_dir).name}.log", "w") as log:
            done = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
        if done.returncode:
            raise RuntimeError(f"tools/veo_scene.py failed (exit {done.returncode}); log: {log.name}")
        Path(log.name).unlink()
    return build


def main(argv: list) -> int:
    if not argv or argv[0].startswith("-"):
        print(__doc__, file=sys.stderr)
        return 2
    scene, rest = Path(argv[0]), argv[1:]
    if rest == ["--drop-previous"]:
        print("previous motion removed" if drop_previous(scene) else "no previous motion")
        return 0
    match_tracks = rest[:1] == ["--match-tracks"]
    rest = rest[1:] if match_tracks else rest
    if not rest or rest[0] != "--":
        print(__doc__, file=sys.stderr)
        return 2
    try:
        pipeline_args(rest[1:], "-")
        seconds = update(scene, run_pipeline(rest[1:]), match_tracks=match_tracks)
    except (ValueError, Mismatch, RuntimeError) as err:
        print(f"{scene}: {err}", file=sys.stderr)
        return 1
    print(f"{scene}: motion rebuilt in {seconds:.0f} s; previous motion in {scene / PREVIOUS}/")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
