#!/usr/bin/env python3
"""Schließt Lücken in den Bahnen einer fertigen Szene: Nichts darf verschwinden und wieder auftauchen.

Die eigene Ball- und Spielersuche verliert Figuren zeitweise (verdeckt, am Rand der Linse, Spur zerfallen). Im Viewer wäre das ein Verschwinden mit
plötzlichem Wiederauftauchen. Hier wird jede Szene (Viewer-Format, `tracks.bin` + `poses/`) nachträglich geschlossen, in dieser Reihenfolge:

 1. Bruchstücke derselben Person verbinden (gleiche Mannschaft): Zwei Spuren, die sich zeitlich ergänzen (die eine setzt ein, wo die andere abbricht,
    auch mitten in deren Lücke) und am Übergang nahe beieinander liegen, sind eine Person. Zwei Spuren, die sich kurz überlappen und dabei am selben Ort stehen
    (doppelt erkannt, Übergabe der Erkennung), ebenso; in der Überlappung wird von der einen Spur zur anderen übergeblendet (kein Sprung). Die Spur mit weniger Bildern wird in die andere übernommen und aus der Szene genommen (alles fehlt).
 2. Spuren, die nur einen kleinen Teil der Szene bestehen (unter MIN_SHARE), sind Rauschen: aus der Szene genommen, nicht ausgefüllt.
 3. Lücken innerhalb einer Spur: glatte Verbindung (Hermite-Kurve mit den Geschwindigkeiten an den Rändern; bei unplausiblem Tempo gerade).
 4. Lücken am Anfang oder Ende: die Bewegung läuft mit der Geschwindigkeit des ersten bzw. letzten erkannten Bildes aus (Abklingzeit TAU) und endet im Stand.
    Der Ball klingt schneller ab (Rollen); seine Höhe wird zwischen den Rändern verbunden bzw. am Rand gehalten.
 5. Haltung der ausgefüllten Bilder: natürliche Bewegung entlang der geschlossenen Bahn (tools/pose_fit.py, wie tools/synth_poses.py), an den Rändern zu den echten
    Haltungen übergeblendet (BLEND Bilder).

Jede ausgefüllte Strecke steht in meta.json unter `filled` (Kennung -> [[von, bis], ...] in Bildern, bis einschließlich): Das ist eine Annahme, keine Messung.

Aufruf:
    .venv/bin/python tools/scene_fill.py SZENENORDNER [--ausgabe ORDNER]
Ohne --ausgabe wird die Szene an Ort und Stelle überschrieben; die ursprünglichen Dateien bleiben einmalig als `tracks.bin.vor-fill` und `poses.vor-fill/` erhalten.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))

MIN_SHARE = 0.2         # Anteil der Bilder, den eine Spur mindestens bestehen muss (sonst Rauschen)
JOIN_REACH = 1.5        # m: so nah muss der Übergang zwischen zwei Bruchstücken liegen, dazu JOIN_SPEED mal Lückenzeit
JOIN_SPEED = 6.0        # m/s
JOIN_GAP = 3.0          # s: so lang darf die Lücke zwischen zwei Bruchstücken höchstens sein
DUPLICATE_DIST = 2.0    # m: so nah liegen zwei Spuren in ihrer Überlappung im Mittel, wenn es dieselbe Person ist (doppelt erkannt, Übergabe von einer Box zur nächsten)
DUPLICATE_SHARE = 0.4   # Anteil der kürzeren Spur, den die Überlappung höchstens haben darf
MAX_SPEED = 9.0         # m/s: schneller läuft niemand; Hermite-Verbindungen darüber werden gerade
TAU_PLAYER = 1.5        # s: Abklingzeit der Geschwindigkeit am Rand (Spieler)
TAU_BALL = 0.5          # s: dasselbe für den Ball
VEL_FRAMES = 5          # Bilder zur Schätzung der Randgeschwindigkeit
BLEND = 6               # Bilder, über die ausgefüllte Haltungen an echte angeglichen werden


def runs(mask):
    """Zusammenhängende True-Abschnitte als [(von, bis)] (bis einschließlich)."""
    edges = np.flatnonzero(np.diff(np.concatenate([[0], mask.astype(int), [0]])))
    return [(int(a), int(b) - 1) for a, b in zip(edges[::2], edges[1::2])]


def edge_velocity(xy, first, step, fps):
    """Geschwindigkeit (m/s) am Rand einer Spur: aus VEL_FRAMES gültigen Bildern ab `first` in Richtung `step` (+1 vorwärts, -1 rückwärts)."""
    idx = [first + step * k for k in range(VEL_FRAMES) if 0 <= first + step * k < len(xy) and not np.isnan(xy[first + step * k, 0])]
    if len(idx) < 2:
        return np.zeros(xy.shape[1])
    a, b = idx[0], idx[-1]
    return (xy[b] - xy[a]) * fps / (b - a)


def fill_xy(xy, fps, tau):
    """Lücken einer Bahn (T, D) schließen (NaN-Bilder); Rückgabe (gefüllt, Maske der ausgefüllten Bilder). Ohne gültiges Bild: unverändert."""
    out = xy.copy()
    good = ~np.isnan(xy[:, 0])
    if not good.any():
        return out, np.zeros(len(xy), bool)
    T = len(xy)
    first, last = int(np.flatnonzero(good)[0]), int(np.flatnonzero(good)[-1])
    for a, b in runs(~good):
        n = b - a + 1
        if a == 0:                      # Anfang: rückwärts auslaufen
            v = edge_velocity(xy, first, +1, fps)
            t = (first - np.arange(a, b + 1)) / fps
            out[a:b + 1] = xy[first] - v * tau * (1 - np.exp(-t / tau))[:, None]
        elif b == T - 1:                # Ende: vorwärts auslaufen
            v = edge_velocity(xy, last, -1, fps)
            t = (np.arange(a, b + 1) - last) / fps
            out[a:b + 1] = xy[last] + v * tau * (1 - np.exp(-t / tau))[:, None]
        else:                           # innen: Hermite zwischen den Rändern
            p0, p1 = xy[a - 1], xy[b + 1]
            span = (n + 1) / fps
            v0, v1 = edge_velocity(xy, a - 1, -1, fps), edge_velocity(xy, b + 1, +1, fps)
            direct = np.linalg.norm(p1 - p0) / span
            if direct > MAX_SPEED or np.linalg.norm(v0) > MAX_SPEED or np.linalg.norm(v1) > MAX_SPEED:
                v0 = v1 = (p1 - p0) / span          # unplausible Ränder: gerade Verbindung
            s = (np.arange(1, n + 1) / (n + 1))[:, None]
            h00, h10, h01, h11 = 2 * s ** 3 - 3 * s ** 2 + 1, s ** 3 - 2 * s ** 2 + s, -2 * s ** 3 + 3 * s ** 2, s ** 3 - s ** 2
            out[a:b + 1] = h00 * p0 + h10 * span * v0 + h01 * p1 + h11 * span * v1
    return out, ~good


def merge_fragments(pos, teams, fps):
    """Bruchstücke derselben Person verbinden. pos: (T, P, 2) mit NaN. Verändert pos; Rückgabe: Liste (Ziel, Quelle) der Verbindungen und Quelle -> Ziel-Bilder."""
    present = ~np.isnan(pos[:, :, 0])
    P = pos.shape[1]
    merges = []
    while True:
        best = None
        for i in range(P):
            for j in range(P):
                if i == j or teams[i] != teams[j] or not present[:, i].any() or not present[:, j].any():
                    continue
                if present[:, i].sum() < present[:, j].sum() or (present[:, i].sum() == present[:, j].sum() and i > j):
                    continue          # i ist das Ziel (die längere Spur), j das Bruchstück
                both = present[:, i] & present[:, j]
                overlap = int(both.sum())
                fj = np.flatnonzero(present[:, j])
                if overlap > 0:
                    near = float(np.mean(np.linalg.norm(pos[both, i] - pos[both, j], axis=1)))
                    if near <= DUPLICATE_DIST and overlap <= DUPLICATE_SHARE * len(fj):
                        score = near
                    else:
                        continue
                else:
                    # j setzt nach dem Ende von i oder in einer Lücke von i ein (oder davor): die Übergänge zu den Nachbarbildern von i prüfen
                    tested, score = 0, 0.0
                    for edge, step in ((fj[0], -1), (fj[-1], +1)):
                        k = edge + step
                        while 0 <= k < len(pos) and not present[k, i]:
                            k += step
                        if not (0 <= k < len(pos)) or abs(k - edge) / fps > JOIN_GAP:
                            continue          # an dieser Seite hat i keinen Nachbarn in der Nähe der Zeit
                        gap = abs(k - edge) / fps
                        dist = float(np.linalg.norm(pos[edge, j] - pos[k, i]))
                        if dist > JOIN_REACH + JOIN_SPEED * gap:
                            tested = -1
                            break
                        tested += 1
                        score += dist
                    if tested <= 0:
                        continue
                if best is None or score < best[0]:
                    best = (score, i, j)
        if best is None:
            break
        _, i, j = best
        both = present[:, i] & present[:, j]
        blend = np.zeros(len(pos))
        for a, b in runs(both):          # Überlappung: von i zu j überblenden, an der Seite, an der j weiterläuft, ganz auf j
            lead_in = a == 0 or not present[a - 1, j]            # j beginnt in dieser Überlappung: von i (0) zu j (1)
            ramp = np.linspace(0, 1, b - a + 3)[1:-1] if lead_in else np.linspace(1, 0, b - a + 3)[1:-1]
            blend[a:b + 1] = ramp
        pos[both, i] = (1 - blend[both, None]) * pos[both, i] + blend[both, None] * pos[both, j]
        take = present[:, j] & ~present[:, i]
        frag = pos[:, j].copy()
        for a, b in runs(take):            # Versatz an den Übergängen zu i (bis JOIN_GAP Sekunden entfernt) über das Stück ausgleichen: kein Ruck beim Wechsel der Spur
            left, right = a - 1, b + 1
            while left >= 0 and not present[left, i] and not present[left, j]:
                left -= 1                      # Lücke zwischen den Spuren überspringen (höchstens JOIN_GAP Sekunden)
            while right < len(pos) and not present[right, i] and not present[right, j]:
                right += 1
            left = left if left >= 0 and present[left, i] and (a - left) / fps <= JOIN_GAP else None
            right = right if right < len(pos) and present[right, i] and (right - b) / fps <= JOIN_GAP else None
            if left is None and right is None:
                continue
            d_left = pos[left, i] - frag[a] if left is not None else None
            d_right = pos[right, i] - frag[b] if right is not None else None
            n = b - a + 1
            for f in range(a, b + 1):
                t = (f - a) / max(n - 1, 1)
                if d_left is not None and d_right is not None:
                    frag[f] = frag[f] + (1 - t) * d_left + t * d_right
                elif d_left is not None:
                    frag[f] = frag[f] + d_left * np.exp(-(f - a) / (1.0 * 25))
                else:
                    frag[f] = frag[f] + d_right * np.exp(-(b - f) / (1.0 * 25))
        pos[take, i] = frag[take]
        pos[:, j] = np.nan
        present[:, i] |= take
        present[:, j] = False
        merges.append((i, j, take.copy(), both.copy(), blend))
    return merges


def fill_scene(scene, out=None, backup=True):
    """Szene schließen. scene: Szenenordner (Viewer-Format); out: Zielordner (Standard: an Ort und Stelle, mit Sicherung, außer backup=False). Rückgabe: Bericht (dict)."""
    scene = Path(scene)
    out = Path(out) if out else scene
    meta = json.loads((scene / "meta.json").read_text())
    fps, frames, entities = meta["fps"], meta["frames"], meta["entities"]
    scale, miss = meta["tracks"]["scale"], meta["tracks"]["missing"]
    raw = np.fromfile(scene / meta["tracks"]["file"], "<i2").reshape(frames, len(entities), 3).copy()
    present = raw[:, :, 0] != miss
    xyz = np.where(present[..., None], raw.astype(float) * scale, np.nan)
    players = [i for i, e in enumerate(entities) if e["kind"] == "player"]
    ball = next((i for i, e in enumerate(entities) if e["kind"] == "ball"), None)
    report = {"merged": [], "dropped": [], "filled": {}}

    poses = meta.get("poses")
    pose_raw = None
    if poses:
        block = poses["chunkFrames"]
        slots = players
        parts = [np.fromfile(scene / poses["path"].format(chunk=f"{k:03d}"), "<i2").reshape(block, len(slots), len(poses["skeleton"]["joints"]), 3) for k in range(poses["chunks"])]
        pose_raw = np.concatenate(parts)[:frames].copy()
        pose_ok = (pose_raw != poses["missing"]).all(axis=(2, 3))            # (T, P): echte Haltung vorhanden
    else:
        pose_ok = None

    # 1. Bruchstücke verbinden
    pxy = xyz[:, players, :2].copy()
    teams = [entities[i]["team"] for i in players]
    for i, j, take, both, blend in merge_fragments(pxy, teams, fps):
        report["merged"].append((entities[players[i]]["id"], entities[players[j]]["id"], int(take.sum())))
        if pose_raw is not None:
            ok = both & pose_ok[:, i] & pose_ok[:, j]
            if ok.any():
                import pose_limits
                sc = poses["scale"]
                ji, jj = pose_raw[ok, i].astype(float) * sc, pose_raw[ok, j].astype(float) * sc
                w3 = blend[ok, None, None]
                di, dj = pose_limits.directions_of(ji), pose_limits.directions_of(jj)
                mix = pose_limits.unit(np.nan_to_num((1 - w3) * di + w3 * dj))
                mix[:, 0] = 0
                lengths_i = {name: float(np.nanmedian(np.linalg.norm(ji[:, pose_limits.I[name]] - ji[:, pose_limits.I[pose_limits.PARENT[name]]], axis=1))) for name in pose_limits.ORDER}
                pose_raw[ok, i] = np.clip(np.round(pose_limits.build(pose_limits.limit_directions(mix), lengths_i) / sc), -32767, 32767).astype(np.int16)
            import pose_limits
            sc = poses["scale"]
            own_ok = pose_ok[:, i] & ~take
            if own_ok.any() and take.any():       # übernommene Haltungen mit den Knochenlängen dieser Figur neu aufbauen (die andere Spur kann eine etwas andere Größe haben)
                ji = pose_raw[own_ok, i].astype(float) * sc
                lengths_i = {name: float(np.nanmedian(np.linalg.norm(ji[:, pose_limits.I[name]] - ji[:, pose_limits.I[pose_limits.PARENT[name]]], axis=1))) for name in pose_limits.ORDER}
                moved = pose_raw[take, j].astype(float) * sc
                moved_ok = pose_ok[take, j]
                rebuilt = pose_limits.build(pose_limits.directions_of(np.where(moved_ok[:, None, None], moved, np.nan)), lengths_i)
                pose_raw[take, i] = np.where(moved_ok[:, None, None], np.clip(np.round(np.nan_to_num(rebuilt) / sc), -32767, 32767), poses["missing"]).astype(np.int16)
            else:
                pose_raw[take, i] = pose_raw[take, j]
            pose_ok[take, i] = pose_ok[take, j]
            pose_raw[:, j] = poses["missing"]
            pose_ok[:, j] = False
    # 2. Rauschen entfernen
    for k, i in enumerate(players):
        have = ~np.isnan(pxy[:, k, 0])
        if have.any() and have.mean() < MIN_SHARE:
            report["dropped"].append((entities[i]["id"], int(have.sum())))
            pxy[:, k] = np.nan
            if pose_raw is not None:
                pose_raw[:, k] = poses["missing"]
                pose_ok[:, k] = False
    xyz[:, players, :2] = pxy
    for k, i in enumerate(players):
        xyz[np.isnan(pxy[:, k, 0]), i] = np.nan

    # 3./4. Lücken der Bahnen
    filled = {}
    for i in players:
        xy, mask = fill_xy(xyz[:, i, :2], fps, TAU_PLAYER)
        if mask.any() and (~mask).any():
            xyz[:, i, :2] = xy
            xyz[mask, i, 2] = 0.0
            filled[i] = mask
    if ball is not None and (~np.isnan(xyz[:, ball, 0])).any():
        gaps = np.isnan(xyz[:, ball, 0])
        if gaps.any():
            z = xyz[:, ball, 2].copy()
            xy, mask = fill_xy(xyz[:, ball, :2], fps, TAU_BALL)
            zz, _ = fill_xy(np.where(np.isnan(z), np.nan, z)[:, None], fps, 1e-3)       # Höhe: zwischen den Rändern verbunden, am Rand gehalten
            xyz[:, ball, :2] = xy
            xyz[mask, ball, 2] = np.maximum(zz[mask, 0], 0.0)
            filled[ball] = mask

    # 5. Haltungen für Bilder, die keine echte Haltung haben (Lücke in der Bahn oder in den Haltungen)
    if pose_raw is not None:
        import foot_planting
        import pose_fit
        import pose_limits
        from synth_poses import NAMES
        scale_p, miss_p = poses["scale"], poses["missing"]
        ball_xy = xyz[:, ball, :2] if ball is not None else np.full((frames, 2), np.nan)
        for k, i in enumerate(players):
            have_track = ~np.isnan(xyz[:, i, 0])
            need = have_track & ~pose_ok[:, k]
            if not need.any():
                continue
            real = pose_ok[:, k] & have_track
            head = pose_raw[real, k, NAMES.index("head"), 2].astype(float) * scale_p if real.any() else np.array([1.45])
            height = float(np.clip(np.median(head) + 0.12, 1.4, 1.9))
            lengths = pose_limits.bone_lengths(height)
            body = dict(lengths)
            if real.sum() >= 5:                 # Knochenlängen dieser Figur aus ihren echten Haltungen (Median)
                rj = pose_raw[real, k].astype(float) * scale_p
                for name in pose_limits.ORDER:
                    body[name] = float(np.median(np.linalg.norm(rj[:, pose_limits.I[name]] - rj[:, pose_limits.I[pose_limits.PARENT[name]]], axis=1)))
            pos = xyz[:, i, :2]
            d, _ = pose_fit.natural_motion(pos, ball_xy, fps, lengths, start_phase=k * 1.7)
            d = pose_limits.limit_directions(pose_limits.limit_turn(d, fps))
            d, pos2 = pose_limits.balance_depth(d, lengths, pos.copy(), None, fps)
            d = pose_limits.limit_directions(d)
            joints, *_ = foot_planting.plant_feet(pose_limits.build(d, lengths), pos, fps, lengths)
            joints = pose_limits.build(pose_limits.limit_directions(pose_limits.directions_of(joints)), lengths)
            weight = np.zeros(frames)           # 1 = synthetische Haltung, 0 = echte; an den Rändern zu den echten Bildern übergeblendet
            weight[need] = 1.0
            for a, b in runs(need):
                for s_ in range(1, BLEND + 1):
                    w = 1 - s_ / (BLEND + 1)
                    if a - s_ >= 0 and real[a - s_]:
                        weight[a - s_] = max(weight[a - s_], w)
                    if b + s_ < frames and real[b + s_]:
                        weight[b + s_] = max(weight[b + s_], w)
            use = weight > 0
            # Überblenden in Knochenrichtungen (nicht in Gelenkpositionen: das verkürzte Knochen) und mit den Knochenlängen der echten Haltungen neu aufbauen
            real_joints = pose_raw[use, k].astype(float) * scale_p
            d_real = pose_limits.directions_of(np.where(pose_ok[use, k, None, None], real_joints, joints[use]))
            d_synth = pose_limits.directions_of(joints[use])
            mix = pose_limits.unit(np.nan_to_num((1 - weight[use, None, None]) * d_real + weight[use, None, None] * d_synth))
            mix[:, 0] = 0
            built = pose_limits.build(pose_limits.limit_directions(mix), body)
            pose_raw[use, k] = np.clip(np.round(built / scale_p), -32767, 32767).astype(np.int16)
            pose_ok[need, k] = True

    # schreiben
    out.mkdir(parents=True, exist_ok=True)
    if out == scene and backup:
        backup_file = scene / (meta["tracks"]["file"] + ".vor-fill")
        if not backup_file.exists():
            shutil.copy(scene / meta["tracks"]["file"], backup_file)
            if poses and (scene / "poses").exists():
                shutil.copytree(scene / "poses", scene / "poses.vor-fill")
    elif out != scene:
        for item in scene.iterdir():
            if item.name not in ("meta.json", meta["tracks"]["file"], "poses") and not (out / item.name).exists():
                (shutil.copytree if item.is_dir() else shutil.copy)(item, out / item.name)
    values = np.where(np.isnan(xyz), miss, np.clip(np.round(np.nan_to_num(xyz) / scale), -32767, 32767)).astype("<i2")
    values.tofile(out / meta["tracks"]["file"])
    if pose_raw is not None:
        (out / "poses").mkdir(exist_ok=True)
        block = poses["chunkFrames"]
        padded = np.full((poses["chunks"] * block,) + pose_raw.shape[1:], poses["missing"], np.int16)
        padded[:frames] = pose_raw
        for k in range(poses["chunks"]):
            padded[k * block:(k + 1) * block].astype("<i2").tofile(out / poses["path"].format(chunk=f"{k:03d}"))
    meta["filled"] = {entities[i]["id"]: [[a, b] for a, b in runs(mask)] for i, mask in filled.items()}
    meta["filledNote"] = "Ausgefüllte Strecken sind Annahmen (Interpolation der Bahn, natürliche Bewegung), keine Messung (tools/scene_fill.py)."
    (out / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
    report["filled"] = {entities[i]["id"]: [[a, b] for a, b in runs(mask)] for i, mask in filled.items()}
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("szene")
    ap.add_argument("--ausgabe")
    a = ap.parse_args()
    report = fill_scene(a.szene, a.ausgabe)
    for target, source, n in report["merged"]:
        print(f"verbunden: {target} <- {source} ({n} Bilder)")
    for who, n in report["dropped"]:
        print(f"entfernt (zu kurz, {n} Bilder): {who}")
    for who, spans in report["filled"].items():
        print(f"ausgefüllt: {who}: {', '.join(f'{x}-{y}' for x, y in spans)}")


if __name__ == "__main__":
    main()
