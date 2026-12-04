"""The cloth report of the match viewer (feature 025, specs/025-cloth-motion/contracts/cloth-report.md), run by tools/viewer_shot.py
--cloth-report: window.__clothReport with cloth off and on, both written to one JSON file and printed side by side.

Exit status 1 when, with cloth on, shorts come through the shirt in a checked frame (SC-001), or a point ends up beyond its maximum
distance plus the engine's slack, an edge stretches beyond the limit, or a garment is missing (SC-004).
"""

# fx=0 keeps the page's own rendering light, as for the garment check; on a check page the figures carry the cloth at every level (the
# report steps it, the page itself does not), and the measured geometry does not depend on the materials
CLOTH_QUERY = "check=1&fx=0"
CLOTH_RUN = "(step) => window.__clothReport(step)"
STATES = ("off", "on")
REGIONS = ("hem", "sleeves", "shortsLegs", "held")


def cloth_query(state, extra=""):
    """Query parameters of the match viewer for one run of the report (state 'off' or 'on'), followed by those of --query."""
    extra = extra.lstrip("&?")
    return f"{CLOTH_QUERY}&cloth={'1' if state == 'on' else '0'}" + (f"&{extra}" if extra else "")


def run_report(page, open_page, check_step):
    """Both runs: `open_page(state)` loads the viewer with cloth_query(state) and waits until the scene is ready."""
    runs = {}
    for state in STATES:
        open_page(state)
        page.wait_for_function("typeof window.__clothReport === 'function'", timeout=60000)
        runs[state] = page.evaluate(CLOTH_RUN, check_step)
    return {"runs": runs}


def cloth_exit(result):
    """0 when the cloth-on run is complete and meets SC-001 and SC-004; 1 on a limit failure; 3 when incomplete."""
    on = result.get("runs", {}).get("on")
    if not on:
        return 3
    players = on.get("players", [])
    checks = on.get("checks", {})
    if not players or on.get("failedChunks") or any(p.get("incomplete") or not p.get("frames", 0) for p in players):
        return 3
    if any(p["id"] not in checks for p in players):
        return 3
    if any(checks[p["id"]].get("incomplete") or not checks[p["id"]].get("frames", 0) for p in players):
        return 3
    if any((c.get("shortsInShirt") or {}).get("frames", 0) for c in checks.values()):
        return 1
    if any(on["limits"].values()):
        return 1
    return 0


def _cm(value):
    return "    -" if value is None else f"{value * 100:5.1f}"


def _region_cell(region):
    if not region:
        return f"{'':>27}"
    settle = region["settle"]["p50"]
    return (f"{_cm(region['swing']['p95'])} {('  -' if settle is None else f'{settle:3.1f}')} {_cm(region['distance']['p95'])} "
            f"{_cm(region['distance']['max'])} {region['stretch']['p95'] * 100:4.1f}")


def _check_cell(check):
    shorts = check.get("shortsInShirt")
    body = check["bodyThrough"]
    shorts_text = "   -   " if shorts is None else f"{shorts['frames']:>2} {shorts['deepest'] * 1000:4.1f}"
    return f"{shorts_text}  {body['frames']:>2} {body['deepest'] * 1000:4.1f}"


def cloth_lines(result):
    """Readable side-by-side report: per player and region (swing p95 cm, settle s, distance p95 and max cm, stretch p95 %), the garment
    checks (frames, deepest mm), then the limits and the cost of each run."""
    runs = result["runs"]
    lines = [f"cloth report: {runs[STATES[0]]['frames']} frames; per region: swing p95 cm, settle s, distance p95/max cm, stretch p95 %; "
             "checks: shorts through shirt (frames, deepest mm), body through garments (frames, deepest mm)"]
    ids = sorted({p["id"] for state in STATES for p in runs[state]["players"]})
    by_state = {state: {p["id"]: p for p in runs[state]["players"]} for state in STATES}
    width = max((len(i) for i in ids), default=0)
    for region in REGIONS:
        lines.append(f"  {region}:")
        for pid in ids:
            cells = [_region_cell(by_state[s].get(pid, {}).get("regions", {}).get(region)) for s in STATES]
            if any(cell.strip() for cell in cells):
                lines.append(f"    {pid:<{width}}  off {cells[0]}  |  on {cells[1]}")
    lines.append("  checks:")
    for pid in ids:
        cells = [_check_cell(runs[s]["checks"][pid]) if pid in runs[s]["checks"] else "" for s in STATES]
        lines.append(f"    {pid:<{width}}  off {cells[0]}  |  on {cells[1]}")
    for state in STATES:
        r = runs[state]
        limits = ", ".join(f"{k} {v}" for k, v in r["limits"].items())
        cost = r["cost"]
        lines.append(f"  {state}: limits {limits}; cloth {cost['stepMs']['p50']:.1f} ms per frame (p95 {cost['stepMs']['p95']:.1f}), "
                     f"{cost['perPlayerMs']:.2f} ms per simulated player; {r['seconds']:.0f} s")
    status = cloth_exit(result)
    verdict = "pass" if status == 0 else "INCOMPLETE" if status == 3 else "fail"
    lines.append(f"verdict: {verdict} (SC-001 no shorts through the shirt, SC-004 limits, with cloth on)")
    return lines
