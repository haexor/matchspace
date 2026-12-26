#!/usr/bin/env python3
"""One person led as two tracks becomes one, in a copy of the scene that all later steps work on.

    .venv/bin/python tools/figures/join_tracks.py SCENE.json

Two tracks of one team are the same person when each was only filled in (meta "filled") where the other was really seen, apart from a short overlap in which
both ran side by side. The earlier track goes on with the later one, blended where they are closest. The later one gets no positions any more. meta.json
lists the pairs under "joined". The source scene stays as it is. Tests: tests/test_figures_join_tracks.py.
"""
import argparse
import json
import shutil
import sys
from itertools import permutations
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
import atomic_write  # noqa: E402
from figures import scene_file  # noqa: E402
import scene_util  # noqa: E402
import track_file  # noqa: E402

GAP = 25                # frames that may lie between the end of one track and the start of the next
MAX_OVERLAP = 0.3       # share of the scene in which both may be seen
MIN_ALONE = 25          # frames each must be seen without the other
NEAR, TOUCH = 3.0, 1.5  # m: median and smallest distance of the two around the hand-over
BLEND = 12              # frames over which one path turns into the other


def seen_frames(meta: dict, raw: np.ndarray) -> dict[int, np.ndarray]:
    """{column: mask of the frames in which the player was really seen}: has a position that was not filled in."""
    missing, seen = meta["tracks"]["missing"], {}
    for k, entity in enumerate(meta["entities"]):
        if entity["kind"] != "player":
            continue
        mask = raw[:, k, 0] != missing
        for first, last in meta.get("filled", {}).get(entity["id"], []):
            mask[first:last + 1] = False
        seen[k] = mask
    return seen


def hand_over(seen_a: np.ndarray, seen_b: np.ndarray, distance: np.ndarray) -> int | None:
    """Frame at which track a goes on as track b, None when they are not the same person. distance: metres between them per frame."""
    if not seen_a.any() or not seen_b.any():
        return None
    first_a, last_a = np.flatnonzero(seen_a)[[0, -1]]
    first_b, last_b = np.flatnonzero(seen_b)[[0, -1]]
    if not (first_a < first_b <= last_a + GAP and last_a < last_b):
        return None
    alone = min((seen_a & ~seen_b).sum(), (seen_b & ~seen_a).sum())
    near = distance[max(0, first_b - GAP):last_a + GAP + 1]
    if (seen_a & seen_b).sum() > MAX_OVERLAP * len(seen_a) or alone < MIN_ALONE or np.median(near) > NEAR or near.min() > TOUCH:
        return None
    low, high = sorted((int(first_b), int(last_a)))
    return low + int(np.argmin(distance[low:high + 1]))


def join(meta: dict, raw: np.ndarray, poses: np.ndarray) -> list[dict]:
    """Joins in place. raw: tracks (frames, entities, 3), poses (frames, players, joints, 3), both int16 as stored. Returns the joined pairs."""
    entities, missing = meta["entities"], meta["tracks"]["missing"]
    seen = seen_frames(meta, raw)
    slot = {k: i for i, k in enumerate(seen)}
    filled, joined = meta.setdefault("filled", {}), []
    again = True
    while again:      # a joined track is longer and may now reach a third one
        again = False
        for a, b in permutations(seen, 2):
            if entities[a].get("team") != entities[b].get("team") or (raw[:, [a, b], 0] == missing).any():
                continue
            distance = np.linalg.norm((raw[:, a, :2].astype(float) - raw[:, b, :2]) * meta["tracks"]["scale"], axis=1)
            frame = hand_over(seen[a], seen[b], distance)
            if frame is None:
                continue
            weight = np.clip((np.arange(len(raw)) - frame + BLEND / 2) / BLEND, 0, 1)
            raw[:, a] = np.round(raw[:, a] * (1 - weight[:, None]) + raw[:, b] * weight[:, None])
            w = weight[:, None, None]
            poses[:, slot[a]] = np.round(poses[:, slot[a]] * (1 - w) + poses[:, slot[b]] * w)
            raw[:, b] = missing
            joined.append({"kept": entities[a]["id"], "dropped": entities[b]["id"], "frame": frame, "overlap": int((seen[a] & seen[b]).sum()),
                           "distance": round(float(distance[frame]), 2)})
            seen[a], seen[b] = seen[a] | seen[b], np.zeros(len(raw), bool)
            filled.pop(entities[b]["id"], None)
            filled.pop(entities[a]["id"], None)
            gaps = [[first, last] for first, last in scene_util.runs(~seen[a])]
            if gaps:
                filled[entities[a]["id"]] = gaps
            again = True
    meta["joined"] = joined
    return joined


def copy_scene(source: Path, target: Path) -> list[dict]:
    """The scene `source` with joined tracks in `target` (paths, poses and pictures of the ground and surroundings). meta.json comes last: with it the copy is complete."""
    meta = json.loads((source / "meta.json").read_text())
    layout, raw = meta["poses"], track_file.read_raw(source, meta).copy()
    players, joints = sum(e["kind"] == "player" for e in meta["entities"]), len(layout["skeleton"]["joints"])
    chunks = [np.fromfile(source / layout["path"].format(chunk=f"{k:03d}"), "<i2").reshape(-1, players, joints, 3) for k in range(layout["chunks"])]
    poses = np.concatenate(chunks)
    joined = join(meta, raw, poses[:meta["frames"]])
    (target / layout["path"]).parent.mkdir(parents=True, exist_ok=True)
    for file in source.iterdir():
        if file.is_file() and file.name not in ("meta.json", meta["tracks"]["file"]):
            shutil.copy2(file, target / file.name)
    start = 0
    for k, chunk in enumerate(chunks):
        atomic_write.write_bytes(target / layout["path"].format(chunk=f"{k:03d}"), poses[start:start + len(chunk)].astype("<i2").tobytes())
        start += len(chunk)
    atomic_write.write_bytes(target / meta["tracks"]["file"], raw.astype("<i2").tobytes())
    atomic_write.write_json(target / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)
    return joined


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scene")
    config = scene_file.load(parser.parse_args(argv).scene)
    print("joined", copy_scene(config.source, config.scene) or "none")
    return 0


if __name__ == "__main__":
    sys.exit(main())
