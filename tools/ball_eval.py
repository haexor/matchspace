"""Measures the automatic ball detection against the reference (tools/ball_reference.py).

Target values (specs/005-best-scenes/spec.md, SC-003): mean timing error at most 3 frames, at least 80 % of the reference contacts found,
at most 15 % of the detected contacts invented. The values are also reported when they are missed.
"""
import numpy as np

TOLERANCE_FRAMES = 4      # how far a detected contact may be from the reference contact and still count as the same one
SURE = 0.5                # from this confidence on, detected contacts count as "sure" (with a figure of their own)


def match(found: list, truth: list, tolerance: int = TOLERANCE_FRAMES) -> list:
    """Pairs detected (frame numbers) with reference contacts: at most one detected per reference contact, the nearest first.
    Returns: list (index detected, index reference)."""
    pairs = sorted(((abs(f - t), i, j) for i, f in enumerate(found) for j, t in enumerate(truth) if abs(f - t) <= tolerance))
    used_f, used_t, out = set(), set(), []
    for _, i, j in pairs:
        if i not in used_f and j not in used_t:
            used_f.add(i)
            used_t.add(j)
            out.append((i, j))
    return out


def evaluate(contacts: list, reference: dict, fps: float, tolerance: int = TOLERANCE_FRAMES) -> dict:
    """contacts: detected (ball_events.Contact); reference: file as per ball_reference. Contacts in sections marked "not visible"
    count neither as found nor as invented."""
    unseen = [tuple(u) for u in reference.get("unseen", [])]
    skip = lambda f: any(a <= f <= b for a, b in unseen)  # noqa: E731
    truth = [c for c in reference["contacts"] if not skip(c["frame"])]
    found = [c for c in contacts if not skip(c.frame)]
    pairs = match([c.frame for c in found], [t["frame"] for t in truth], tolerance)
    errors = np.array([found[i].frame - truth[j]["frame"] for i, j in pairs], float)
    kinds = [(found[i].kind, truth[j]["kind"]) for i, j in pairs if truth[j]["kind"] in ("touch", "pass", "shot")]
    kind_ok = sum(a == b for a, b in kinds)
    matched_found = {i for i, _ in pairs}
    sure = [i for i, c in enumerate(found) if c.confidence >= SURE]
    return {
        "referenz": len(truth), "erkannt": len(found), "gefunden": len(pairs),
        "gefundenAnteil": round(len(pairs) / len(truth), 3) if truth else None,
        "erfunden": len(found) - len(pairs),
        "erfundenAnteil": round((len(found) - len(pairs)) / len(found), 3) if found else None,
        "erfundenSicherAnteil": round(sum(i not in matched_found for i in sure) / len(sure), 3) if sure else None,
        "zeitfehlerMittelBilder": round(float(np.abs(errors).mean()), 2) if len(errors) else None,
        "zeitfehlerMittelSekunden": round(float(np.abs(errors).mean()) / fps, 3) if len(errors) else None,
        "zeitfehlerVorzeichenBilder": round(float(errors.mean()), 2) if len(errors) else None,
        "artRichtigAnteil": round(kind_ok / len(kinds), 3) if kinds else None,
        "verpasst": [truth[j]["frame"] for j in range(len(truth)) if j not in {j for _, j in pairs}],
    }


def meets_targets(result: dict) -> dict:
    """Against the target values from SC-003; None where there was nothing to measure."""
    f, e, t = result["gefundenAnteil"], result["erfundenAnteil"], result["zeitfehlerMittelBilder"]
    return {"gefunden>=80%": None if f is None else f >= 0.8, "erfunden<=15%": None if e is None else e <= 0.15,
            "zeitfehler<=3Bilder": None if t is None else t <= 3}


def height_error(fitted_z: np.ndarray, reference_apex: float) -> float:
    """Error of the apex height of a confirmed flight in metres (positive: estimated too high)."""
    return float(np.nanmax(fitted_z) - reference_apex)
