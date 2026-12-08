"""Gives a rebuilt motion the entity ids and order of the scene it replaces, by pairing the tracks.

A scene built before the pipeline read shirt numbers (e.g. veo-szene-4928-luft) has the same tracks as a rebuild, but other ids
(`opponent-1003` there is `opponent-66` now) and so another order. The looks, kits and faces of the scene hang on its ids, so the
rebuilt motion is renamed and reordered to the scene's, never the other way round.

Two entities are one person when they have the same kind and team and their positions agree (median distance at most PAIR_DIST over the
frames both have, covering at least PAIR_COVER of the scene entity's frames); the ball is the ball. A rebuilt track may cover several
scene tracks: the gap closing (tools/scene_fill.py) now joins fragments of one person that an older build kept apart. It takes the id of
the longest of them, the others stay without positions. A scene track with no partner at all is allowed only when it is shorter than what
the gap closing keeps (scene_fill.MIN_SHARE of the scene): it was removed as noise. A rebuilt track with positions that no scene track
claims, or a longer scene track without partner, is a Mismatch: the rebuild is then another scene.

Rewritten in the build folder: tracks.bin, poses/*.bin, motion/raw.npz (its `ids`), and in meta.json the entities, `filled` and the
`bodyCollision` report. Used by tools/motion_update.py --match-tracks. Tests: tests/test_entity_align.py.
"""
import json
from pathlib import Path

import numpy as np

import atomic_write
from scene_fill import MIN_SHARE
import track_file

PAIR_DIST = 0.05     # m: median distance of two tracks of the same person (positions are stored at 1 cm)
PAIR_COVER = 0.9     # share of the scene entity's frames the rebuilt one must also have


class Unpaired(Exception):
    """A scene or rebuilt entity with positions found no partner."""


def read_tracks(folder: Path, meta: dict) -> np.ndarray:
    """Raw int16 positions (frames, entities, 3)."""
    return track_file.read_raw(folder, meta)


def pair(scene_meta: dict, scene_tracks: np.ndarray, new_meta: dict, new_tracks: np.ndarray, claims_out: dict | None = None) -> list:
    """For each scene entity the index of its rebuilt partner, or None (it keeps no positions)."""
    scale = scene_meta["tracks"]["scale"]
    old_e, new_e = scene_meta["entities"], new_meta["entities"]
    have_old = (scene_tracks[:, :, :2] != scene_meta["tracks"]["missing"]).all(axis=2)
    have_new = (new_tracks[:, :, :2] != new_meta["tracks"]["missing"]).all(axis=2)
    key = lambda e: (e.get("kind"), e.get("team"))   # noqa: E731
    claims = {}     # rebuilt index -> scene indices whose positions it carries
    for i, e in enumerate(old_e):
        if not have_old[:, i].any():
            continue
        best = None
        for j, f in enumerate(new_e):
            both = have_old[:, i] & have_new[:, j]
            if key(e) != key(f) or not both.any():
                continue
            if e.get("kind") == "ball":
                best = (0.0, j)
                break
            if both.sum() < PAIR_COVER * have_old[:, i].sum():
                continue
            gap = float(np.median(np.linalg.norm((scene_tracks[both, i, :2].astype(float) - new_tracks[both, j, :2]) * scale, axis=1)))
            if gap <= PAIR_DIST and (best is None or gap < best[0]):
                best = (gap, j)
        if best is not None:
            claims.setdefault(best[1], []).append(i)
    if claims_out is not None:
        claims_out.update(claims)
    partner = [None] * len(old_e)
    for j, scene in claims.items():
        partner[max(scene, key=lambda i: have_old[:, i].sum())] = j
    claimed = {i for scene in claims.values() for i in scene}
    lost = [old_e[i]["id"] for i in range(len(old_e))
            if have_old[:, i].any() and i not in claimed and have_old[:, i].sum() >= MIN_SHARE * len(have_old)]
    extra = [new_e[j]["id"] for j in range(len(new_e)) if have_new[:, j].any() and j not in claims]
    if lost or extra:
        raise Unpaired(f"no partner by position: scene {lost}, rebuilt {extra}")
    return partner


def _players(meta: dict) -> list:
    return [i for i, e in enumerate(meta["entities"]) if e.get("kind") == "player"]


def _reorder(rows: np.ndarray, columns: list, missing: int) -> np.ndarray:
    out = np.full((rows.shape[0], len(columns)) + rows.shape[2:], missing, rows.dtype)
    for k, j in enumerate(columns):
        if j is not None:
            out[:, k] = rows[:, j]
    return out


def apply(build: Path, scene_meta: dict, new_meta: dict, partner: list) -> dict:
    """Rewrites the build folder in the scene's ids and order; returns the rewritten meta (also written)."""
    build = Path(build)
    rename = {new_meta["entities"][j]["id"]: scene_meta["entities"][i]["id"] for i, j in enumerate(partner) if j is not None}
    tracks = _reorder(read_tracks(build, new_meta), partner, new_meta["tracks"]["missing"])
    atomic_write.atomic_write(build / new_meta["tracks"]["file"], tracks.astype("<i2").tofile)

    poses = new_meta["poses"]
    new_players, old_players = _players(new_meta), _players(scene_meta)
    files = [build / poses["path"].format(chunk=f"{k:03d}") for k in range(poses["chunks"])]
    joints = len(poses["skeleton"]["joints"])
    rows = np.concatenate([np.fromfile(f, "<i2") for f in files]).reshape(-1, len(new_players), joints, 3)
    columns = [None if partner[i] is None else new_players.index(partner[i]) for i in old_players]
    rows = _reorder(rows, columns, poses["missing"])
    per = poses["chunkFrames"]
    for k, f in enumerate(files):
        atomic_write.atomic_write(f, rows[k * per:(k + 1) * per].astype("<i2").tofile)

    raw = build / "motion" / "raw.npz"
    if raw.exists():
        with np.load(raw) as z:
            data = {k: z[k] for k in z.files}
        raw_ids = [str(i) for i in data["ids"]]
        scene_ids = [scene_meta["entities"][i]["id"] for i in old_players]
        raw_slots = {rename[raw_id]: k for k, raw_id in enumerate(raw_ids) if raw_id in rename}
        raw_order = [raw_slots[scene_id] for scene_id in scene_ids if scene_id in raw_slots]
        for key, value in data.items():
            if key != "ids" and value.ndim >= 2 and value.shape[1] == len(raw_ids):
                data[key] = value[:, raw_order]
        data["ids"] = np.array([rename[raw_ids[k]] for k in raw_order])
        with open(raw, "wb") as out:
            np.savez_compressed(out, **data)

    meta = dict(new_meta)
    meta["entities"] = [dict(e) for e in scene_meta["entities"]]
    if "filled" in meta:
        meta["filled"] = {rename.get(k, k): v for k, v in meta["filled"].items() if k in rename}
    for stage in meta.get("bodyCollision", {}).values():
        if isinstance(stage, dict):
            for player in stage.get("players", []):
                player["id"] = rename.get(player["id"], player["id"])
    atomic_write.write_json(build / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)
    return meta


def align(build: Path, scene: Path, scene_meta: dict, absorbed: dict | None = None) -> dict:
    """Pairs and rewrites the build folder; returns {rebuilt id: scene id} for the ids that changed."""
    build, scene = Path(build), Path(scene)
    new_meta = json.loads((build / "meta.json").read_text())
    scene_tracks = read_tracks(scene, scene_meta)
    claims = {}
    partner = pair(scene_meta, scene_tracks, new_meta, read_tracks(build, new_meta), claims)
    if absorbed is not None:
        have_scene = (scene_tracks[:, :, :2] != scene_meta["tracks"]["missing"]).all(axis=2)
        for indices in claims.values():
            survivor = max(indices, key=lambda i: have_scene[:, i].sum())
            survivor_id = scene_meta["entities"][survivor]["id"]
            absorbed.update({scene_meta["entities"][i]["id"]: survivor_id for i in indices if i != survivor})
    apply(build, scene_meta, new_meta, partner)
    return {new_meta["entities"][j]["id"]: e["id"] for e, j in zip(scene_meta["entities"], partner)
            if j is not None and new_meta["entities"][j]["id"] != e["id"]}
