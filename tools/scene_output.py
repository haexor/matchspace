"""Output of the scene (end of tools/veo_scene.py): paths, poses, 2D keypoints, images of the pitch, meta.json and report."""
import json
import math
import shutil
import sys
from array import array
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import body_collision  # noqa: E402
import ball_carry  # noqa: E402
import ball_motion  # noqa: E402
import ball_physics  # noqa: E402
import check_motion  # noqa: E402
import motion_raw  # noqa: E402
import nature_report  # noqa: E402
import player_spacing  # noqa: E402
import scene_quality  # noqa: E402
import self_collision  # noqa: E402
import track_file  # noqa: E402
from own_scene import BALL_REACH, attach_ball  # noqa: E402
from scene_poses import CHUNK_FRAMES, MISSING, POSE_SCALE, SEEN_SHARE  # noqa: E402
from scene_positions import OUT_FPS  # noqa: E402
from synth_poses import BONES, I, JOINTS, NAMES  # noqa: E402


RELEASE_FRAMES = 3   # frames before the end of a run in the hand: there a contact still counts as a release
THROW_REACH = 2.5  # m: the thrower must stand this close to the ball
CONTACT_REACH = 1.5  # m: the player must stand this close to the ball at a contact (hip to ball)
CONTACT_PULL = 3   # frames before and after a contact in which the ball is pulled to the foot


def nearest_player(xy: np.ndarray, entities: list, ball: int, frame: int, reach: float):
    """ID of the player (not the ball, not the referee) closest to the ball in the frame, at most `reach` m; otherwise None."""
    pos = xy[frame, ball]
    if np.isnan(pos).any():
        return None
    dist = np.linalg.norm(xy[frame] - pos, axis=1)
    for i, e in enumerate(entities):
        if i == ball or e["kind"] != "player" or e.get("team") == "referee":
            dist[i] = np.inf
    dist = np.where(np.isnan(dist), np.inf, dist)
    k = int(np.argmin(dist))
    return entities[k]["id"] if dist[k] <= reach else None


def ball_events(det_path, xy: np.ndarray, entities: list, ball: int, fps: float = OUT_FPS, held: list | None = None) -> dict:
    """Events and flight paths from {det}.outlook.json (tools/ball_outlook.py) for meta.json, times as frames of the output. For a throw-in
    the thrower is the player closest to the ball in the release frame (at most THROW_REACH m). Without the file: empty.
    held: runs in which a player holds the ball in his hand (carry_ball); contacts in the middle of them are hand movements, not ball contacts (the release at the end stays)."""
    path = Path(f"{det_path}.outlook.json")
    if not path.exists():
        return {}
    data = json.loads(path.read_text())
    total = len(xy)
    events = []
    for e in data["events"]:
        frame = min(total - 1, int(round(e["time"] * fps)))
        events.append({"kind": e["kind"], "frame": frame, "player": nearest_player(xy, entities, ball, frame, THROW_REACH), "pos": e["pos"], "height": e["height"]})
    contacts = []
    for c in data.get("contacts", []):
        frame = min(total - 1, int(round(c["time"] * fps)))
        if any(h["fromFrame"] <= frame < h["toFrame"] - RELEASE_FRAMES for h in held or []):
            continue
        contacts.append({"frame": frame, "kind": c["kind"], "speedIn": c["speed_in"], "speedOut": c["speed_out"], "confidence": c["confidence"],
                         "player": nearest_player(xy, entities, ball, frame, CONTACT_REACH)})
    flights = [{"fromFrame": int(round(f["t_start"] * fps)), "toFrame": int(round(f["t_end"] * fps)), "apex": f["apex"], "speed": f["speed"],
                "reliable": f["reliable"], "continuation": f["continuation"]} for f in data["flights"]]
    return {"events": events, "ballContacts": contacts, "ballFlights": flights, "ballOutlookNote": data["note"]}


def carry_ball(run, game, result) -> list:
    """Ball in the hands (tools/ball_carry.py): where the viewing ray of the detected ball passes through a player's hands, the ball follows his hands.
    Writes to game.xy and game.ball_track.z; returns: runs as [{fromFrame, toFrame, player}]."""
    ball, track, total = game.ball, game.ball_track, game.total
    path = Path(f"{run.det_path}.ball.npz")
    if ball is None or track is None or not result.hands or not path.exists():
        return []
    pix = np.load(path)["pixel"]
    origin, direction, _ = ball_motion.observations(run.cam, pix)
    vf = np.minimum(np.round(np.arange(total) * game.ratio).astype(int), len(pix) - 1)
    names = sorted(result.hands)
    hands = np.stack([result.hands[n] for n in names])
    unknown = np.isnan(game.xy[:, ball, 0])
    found, xyz = ball_carry.carry(origin[vf], direction[vf], ~np.isnan(origin[vf, 0]) & ~track.flight, hands, unknown & ~track.flight, game.xy[:, ball])
    held = ~np.isnan(xyz[:, 0]) & ~track.flight         # in flight the path from the physics applies
    game.xy[held, ball] = xyz[held, :2]
    track.z[held] = np.maximum(xyz[held, 2] - ball_physics.RADIUS, 0.0)
    return [{"fromFrame": int(a), "toFrame": int(b), "player": names[p]} for a, b, p in found]


def scene_source(base_name: str, start: float, no_veo: bool) -> dict:
    """The `source` block of a scene's meta.json. `ownTracking` tells readers which players file belongs to the scene (tools/veo_looks.py); the notes are text for people and no code may decide anything from them."""
    notes = ("Positions and tracks measured from the panorama (own tracking, without Veo), shirt numbers read from the video itself (tools/jersey_reader.py), unreadable ones stay unknown. " if no_veo else
             "Positions measured from the panorama (foot point on the ground), shirt numbers and gaps from Veo. ")
    return {"name": f"{base_name}, scene from video second {start:.0f}",
            "notes": notes + "Body pose fitted in the camera image to the detected keypoints (one viewpoint); depth, occluded joints and gaps follow a natural motion in step with the strides.",
            **({"ownTracking": True} if no_veo else {})}


def write_scene(run, game, result) -> list:
    """Writes tracks.bin, poses/, meta.json and the images of the pitch to game.out_dir and the 2D keypoints per player
    (for tools/veo_looks.py, stay local with the raw data) next to the detections. Returns the runs in which a player holds the ball; what depends on the final
    paths (events, quality, report) follows in finish_scene after the gaps are closed."""
    base, base_dir, out_dir, xy, total, tscale = game.base, game.base_dir, game.out_dir, game.xy, game.total, game.tscale
    slots, ball, ball_source, det_path = game.slots, game.ball, game.ball_source, run.det_path
    E = len(base["entities"])
    J = len(JOINTS)
    run.clock("Poses")
    track = game.ball_track
    if ball is not None and result.toes:
        active = None
        if track is not None:   # with detected contacts pull to the foot only around them, in between the path from the physics applies
            active = np.zeros(total, bool)
            for c in track.contacts:
                active[max(0, c - CONTACT_PULL):c + CONTACT_PULL + 1] = True
        xy[:, ball] = attach_ball(xy[:, ball], np.stack(result.toes, axis=1), OUT_FPS, active, eye=np.asarray(run.cam_pos[:2], float))
    carried = carry_ball(run, game, result)
    print(f"Ball {'without a path' if ball_source == 'none' else 'from ' + ball_source}; pulled to the foot where it was within {BALL_REACH} m of a toe"
          + (f", only around {len(track.contacts)} detected contacts; height from the throwing parabola in {int(track.flight.sum())} frames" if track is not None else ""))
    # 2D keypoints per player at the pace of the output, for tools/veo_looks.py (stays local with the raw data)
    atomic_write.save_npz(f"{det_path}.players{'_own' if run.no_veo else ''}.npz",
                          **{f"{k}.{part}": v for k, view in result.views.items() for part, v in view.items()})
    flat = np.array(game.data, np.int64).reshape(total, E, 3)
    flat[:, :, :2] = np.where(np.isnan(xy), base["tracks"]["missing"], np.round(xy / tscale))
    if ball_source == "Video":   # without physics (no .ball3d.npz): on the ground
        flat[:, ball, 2] = 0 if track is None else np.round(np.nan_to_num(track.z) / tscale)
    atomic_write.atomic_write(out_dir / "tracks.bin", array("h", flat.ravel().tolist()).tofile)

    ids = [base["entities"][i]["id"] for i in slots]
    motion_raw.write(out_dir, ids, result.raw, total, NAMES, OUT_FPS, run.start)   # raw body-model readings for tools/motion_report.py (local)
    pose_dir = out_dir / "poses"
    pose_dir.mkdir(exist_ok=True)
    per_chunk = CHUNK_FRAMES * len(slots) * J * 3
    chunks = math.ceil(total / CHUNK_FRAMES)
    for c in range(chunks):
        atomic_write.atomic_write(pose_dir / f"{c:03d}.bin", result.buf[c * per_chunk:(c + 1) * per_chunk].tofile)
    # take along the images of the pitch (aerial image, backdrop) from the base match
    pitch = base["pitch"]
    for name in [pitch.get("texture", {}).get("file")] + [w.get("file") for w in pitch.get("backdrop", {}).get("walls", [])]:
        if name and (base_dir / name).exists():
            shutil.copyfile(base_dir / name, out_dir / name)

    meta = dict(base)
    meta.update({
        "frames": total,
        "periods": [{"id": game.period["id"], "startFrame": 0, "endFrame": total - 1, "clockStartS": game.clock_start}],
        "source": scene_source(base["source"]["name"], run.start, run.no_veo),
        "poses": {
            "synthetic": False,
            "estimatedShare": round(result.estimated / max(1, result.present_total), 3),
            "source": "2D keypoints (ViTPose) per player, skeleton fitted to them (tools/pose_fit.py) with natural "
                      "motion as the template (tools/motion_clips.py), bounded by tools/pose_limits.py. "
                      "Depth inferred, feet set on the ground.",
            "path": "poses/{chunk}.bin", "chunkFrames": CHUNK_FRAMES, "chunks": chunks, "dtype": "int16le",
            "layout": "frame, player, joint, [x, y, z]", "relativeTo": "track", "scale": POSE_SCALE, "missing": MISSING,
            "skeleton": {"joints": [{"name": a, "radius": r, "part": part} for a, r, part in JOINTS],
                         "bones": [{"from": NAMES.index(a), "to": NAMES.index(b), "radius": r, "part": part} for a, b, r, part in BONES]},
        },
    })
    old_meta = out_dir / "meta.json"
    if old_meta.exists() and (out_dir / "looks.png").exists():   # keep the video textures of the players (tools/veo_looks.py)
        looks = json.loads(old_meta.read_text()).get("looks")
        if looks:
            meta["looks"] = looks
    atomic_write.write_json(out_dir / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)
    return carried


def rename_holders(carried: list, merged: list) -> list:
    """Held-ball runs with the IDs of tracks that gap closing joined into another one (scene_fill report `merged`: (target, source, frames)) renamed to the target."""
    out = [dict(h) for h in carried]
    for target, source, _ in merged:
        for h in out:
            if h["player"] == source:
                h["player"] = target
    return out


def drop_removed_holders(carried: list, xy: np.ndarray, entities: list) -> list:
    """Held-ball runs of players that have no position at all during the run in the closed scene (gap closing removed the track as noise) are dropped:
    nobody holds the ball there, and the run would suppress real contacts."""
    ids = [e["id"] for e in entities]
    return [h for h in carried if h["player"] in ids and not np.isnan(xy[h["fromFrame"]:h["toFrame"], ids.index(h["player"]), 0]).all()]


def final_paths(game, meta: dict) -> np.ndarray:
    """Ground positions (frames, figures, 2) of the closed scene: as stored in tracks.bin where gap closing changed something, otherwise the unrounded
    values from the computation (so a scene in which nothing is closed gets the same quality figures as before the closing existed)."""
    stored = track_file.read_tracks(game.out_dir, meta)[:, :, :2]
    written = np.where(np.isnan(game.xy), np.nan, np.round(game.xy / game.tscale) * meta["tracks"]["scale"])
    unchanged = (stored == written) | (np.isnan(stored) & np.isnan(written))
    return np.where(unchanged, game.xy, stored)


def finish_scene(run, game, result, carried: list, merged: list) -> None:
    """Final part of the scene, after the gaps are closed (tools/scene_fill.py rewrote tracks.bin and meta.json): players out of each other
    (tools/player_spacing.py), ball events, contacts, held-ball runs and `quality` from the paths as they are now, so they cover filled stretches; then the
    body collision correction (tools/body_collision.py)
    and the report with the check for impossible movements."""
    out_dir, ball = game.out_dir, game.ball
    carried = rename_holders(carried, merged)
    print(player_spacing.line(player_spacing.space_players(out_dir, held=carried)))   # nobody inside another player; before the events, which use the paths
    meta = json.loads((out_dir / "meta.json").read_text())
    if ball is not None:
        xy = final_paths(game, meta)
        carried = drop_removed_holders(carried, xy, meta["entities"])
        closing = {key: meta.pop(key) for key in ("filled", "filledNote") if key in meta}   # these stay at the end of meta.json
        meta.update(ball_events(run.det_path, xy, meta["entities"], ball, held=carried))
        if carried:
            meta["ballHeld"] = carried
        meta["quality"] = scene_quality.quality(meta, xy, run.cam)
        meta.update(closing)
    atomic_write.write_json(out_dir / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)
    correction = body_collision.correct_step(out_dir)        # body parts not through each other; the check below sees the corrected scene
    if correction is not None:
        realign_held_ball(out_dir, run.cam)
    report(result, game.total, out_dir)


def realign_held_ball(out_dir: Path, cam: dict) -> None:
    """Keep the stored ball at the corrected wrist midpoint during each recorded hand-held run."""
    meta, players, joints, _ = self_collision.load_poses(out_dir)
    held = meta.get("ballHeld", [])
    if not held:
        return
    entities = meta["entities"]
    ball = next((i for i, entity in enumerate(entities) if entity.get("kind") == "ball"), None)
    player_index = {entity["id"]: i for i, entity in enumerate(players)}
    if ball is None or any(item["player"] not in player_index for item in held):
        return
    raw = track_file.read_raw(out_dir, meta)
    paths = track_file.to_metres(raw, meta)
    scale = meta["tracks"]["scale"]
    for item in held:
        a, b = item["fromFrame"], item["toFrame"]
        entity_index = next(i for i, entity in enumerate(entities) if entity["id"] == item["player"])
        wrists = joints[a:b, player_index[item["player"]], [I["lWrist"], I["rWrist"]]].copy()
        wrists[:, :, :2] += paths[a:b, entity_index, :2][:, None, :]
        position = ball_carry.ball_in_hands(wrists)
        valid = np.isfinite(position).all(axis=1)
        frames = np.arange(a, b)[valid]
        raw[frames, ball, :2] = np.clip(np.round(position[valid, :2] / scale), -32767, 32767).astype("<i2")
        raw[frames, ball, 2] = np.clip(np.round(np.maximum(position[valid, 2] - ball_physics.RADIUS, 0) / scale),
                                       -32767, 32767).astype("<i2")
    atomic_write.write_bytes(out_dir / meta["tracks"]["file"], raw.astype("<i2").tobytes())
    paths = track_file.to_metres(raw, meta)
    meta["quality"] = scene_quality.quality(meta, paths[:, :, :2], cam)
    atomic_write.write_json(out_dir / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)


def report(result, total: int, out_dir: Path) -> None:
    """Summary of the computation and check for impossible movements (tools/check_motion.py)."""
    share = result.estimated / max(1, result.present_total)
    print(f"{total} frames ({total / OUT_FPS:.0f} s). Every figure has a skeleton in every frame; in {share:.0%} "
          f"of all player frames at least {SEEN_SHARE:.0%} of the joints are detected in the video, the rest follows the natural motion.")
    print("Share per player:", dict(sorted(result.summary.items(), key=lambda kv: -kv[1])))
    if result.errors:
        print(f"Deviation of skeleton from keypoints in the image: on average {np.mean(result.errors):.1f} pixels (worst player {np.max(result.errors):.1f}); "
              f"detected running backwards: {result.backward_frames} player frames")
    print("Interventions of the hard joint limits after the fit (frames, sum over players and body sides):", dict(result.stats))
    print(f"Falling, lying and getting up rendered from templates: {result.grounded} player frames")
    print(f"Foot placement (heel, toe) set from the image: {result.feet_from_video} foot frames")
    if result.shaped.get("frames"):
        print(f"Gait shaped where the image shows no limbs: {result.shaped}")
    if result.body_frames:
        print(f"Pose from the body model (tools/veo_body.py): {result.body_frames} player frames; path corrected to the hip in the image: on average "
              f"{result.position_shift / max(result.position_players, 1):.2f} m; occluded, bridged between the neighbouring frames: {result.body_bridged} player frames")
    print(f"Standing feet slid over the grass at {result.slip_before / max(1, result.slip_frames):.2f} m/s on average, "
          f"after pinning at {result.slip_after / max(1, result.slip_frames):.2f} m/s ({result.slip_frames} foot frames with ground contact)")
    print(f"-> {out_dir}")
    print("Check for impossible movements (tools/check_motion.py):")
    checked = check_motion.check(out_dir)
    check_motion.report(checked)
    counts = nature_report.build_counts(checked)
    if counts:   # information only (feature 027): it does not fail the run
        print(nature_report.build_line(counts))
        meta = json.loads((out_dir / "meta.json").read_text())
        meta.setdefault("motion", {})["nature"] = counts
        atomic_write.write_json(out_dir / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)
