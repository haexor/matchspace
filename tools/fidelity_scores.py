#!/usr/bin/env python3
"""Noise floor, tolerances, summary, score and comparison of fidelity reports (helper module, pure).

The noise of every measure comes from the material itself (FR-007, research R5): the same measure between the video frame and its twin
(the neighbouring raw frame the scene does not use, 33 ms away). Per measure: the noise floor (median of the twin values: what a perfect
render could score), the item tolerance (P90 of the twin values) and the tolerance of a mean (2 · standard deviation / √n). A change of a
scene mean counts as worse when it exceeds the mean's tolerance in the bad direction. The score (0-100, research R6) is a summary for the
owner, never a gate. Tests: tests/test_fidelity_measure_scores.py.
"""
import math

import numpy as np

COLOUR_REGIONS = ("shirt", "shorts", "socks", "skin", "hair")
LOWER = ("positionM", "acrossM", "alongM", "ballM", "pitch.deltaE") + tuple(f"deltaE.{r}" for r in COLOUR_REGIONS) + ("deltaE.all",)
HIGHER = ("iou", "pitch.stripeCorrelation")
SCORED = ("positionM", "iou", "deltaE.all", "ballM")
DIGITS = 4


def rnd(x):
    return None if x is None or (isinstance(x, float) and not math.isfinite(x)) else round(float(x), DIGITS)


def item_values(player: dict) -> dict:
    """Flat measure -> value of one measured player entry (absolute values for the signed splits)."""
    out = {}
    for k in ("positionM", "iou"):
        if player.get(k) is not None:
            out[k] = player[k]
    for k in ("acrossM", "alongM"):
        if player.get(k) is not None:
            out[k] = abs(player[k])
    de = player.get("deltaE") or {}
    for r in COLOUR_REGIONS:
        if de.get(r) is not None:
            out[f"deltaE.{r}"] = de[r]
    return out


def collect(items) -> dict:
    """Measure -> list of values over item dicts (flat)."""
    out = {}
    for it in items:
        for k, v in it.items():
            if v is not None:
                out.setdefault(k, []).append(float(v))
    regions = [v for k, vs in out.items() if k.startswith("deltaE.") for v in vs]
    if regions:
        out["deltaE.all"] = regions
    return out


def noise(twin_items) -> tuple:
    """(noiseFloor, tolerances) from the twin values (flat measure -> list)."""
    values = collect(twin_items)
    floor, item, mean = {}, {}, {}
    for k, vs in sorted(values.items()):
        a = np.asarray(vs, float)
        floor[k] = rnd(np.median(a))
        item[k] = rnd(np.percentile(a, 90) if k not in HIGHER else np.median(a) - np.percentile(a, 10))
        mean[k] = rnd(2 * a.std() / math.sqrt(len(a)))
    return floor, {"item": item, "mean": mean}


def summarise(items) -> dict:
    """Measure -> {mean, median, n} over item dicts."""
    return {k: {"mean": rnd(np.mean(vs)), "median": rnd(np.median(vs)), "n": len(vs)} for k, vs in sorted(collect(items).items())}


def score(summary: dict, floor: dict) -> float | None:
    """0-100: mean of the per-measure scores (100 = as close as the video to itself)."""
    parts = []
    for k in SCORED:
        value, f = (summary.get(k) or {}).get("mean"), floor.get(k)
        if value is None or f is None:
            continue
        if k in HIGHER:
            parts.append(100 * min(1.0, value / f) if f > 0 else 0.0)
        else:
            parts.append(100 * f / max(f, value) if max(f, value) > 0 else 100.0)
    return rnd(np.mean(parts)) if parts else None


def _means(report: dict) -> dict:
    s = report.get("summary", {})
    out = {k: v.get("mean") for k, v in s.items() if isinstance(v, dict) and "mean" in v}
    for k, v in (s.get("pitch") or {}).items():
        out[f"pitch.{k}"] = v
    if s.get("score") is not None:
        out["score"] = s["score"]
    return out


def _items(report: dict) -> dict:
    out = {}
    for m in report.get("moments", []):
        for p in m.get("players", []):
            if p.get("status") == "measured":
                out[(m["frame"], p["id"])] = item_values(p)
    return out


def compare_reports(new: dict, old: dict, against: str, file: str) -> dict:
    """Change per summary measure, the worse ones (beyond the mean tolerance of the new report), the largest drop of a single item."""
    a, b = _means(new), _means(old)
    tol_mean = new.get("tolerances", {}).get("mean", {})
    tol_item = new.get("tolerances", {}).get("item", {})
    change, worse = {}, []
    for k in sorted(set(a) & set(b)):
        if a[k] is None or b[k] is None:
            continue
        d = a[k] - b[k]
        change[k] = rnd(d)
        bad = d if k in LOWER else (-d if k in HIGHER else 0.0)
        tol = tol_mean.get(k)
        if tol is not None and bad > tol:
            worse.append({"measure": k, "change": rnd(d), "tolerance": tol})
    largest, best = None, 0.0
    old_items = _items(old)
    for key, vals in sorted(_items(new).items()):
        before = old_items.get(key, {})
        for k, v in sorted(vals.items()):
            if k not in before:
                continue
            d = v - before[k]
            bad = d if k in LOWER else (-d if k in HIGHER else 0.0)
            rel = bad / max(tol_item.get(k) or 0.0, 1e-6)
            if bad > 0 and rel > best:
                best, largest = rel, {"frame": key[0], "id": key[1], "measure": k, "change": rnd(d)}
    return {"against": against, "file": file, "change": change, "worse": worse, "largestDrop": largest}


def strip_run(report: dict) -> dict:
    """The report without the parts two runs may differ in (run, comparison): for the repeatability check."""
    return {k: v for k, v in report.items() if k not in ("run", "comparison")}
