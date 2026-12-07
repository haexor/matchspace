"""Report lines of the body checks in window.__figureCheck for tools/viewer_shot.py --penetration: body parts in each other (feature 026)
and forearm or hand in the trunk as drawn (feature 027 US4)."""


def self_collision_lines(result):
    """Body parts through each other (window.__figureCheck's `selfCollision` per figure, feature 026): one line per figure with frames over the
    touching tolerance, its pairs with the most frames first, and the total."""
    measured = [f for f in result["figures"] if f.get("selfCollision")]
    if not measured:
        return []
    tolerance = measured[0]["selfCollision"]["tolerance"]
    lines = [f"body parts in each other (pairs of parts that may not touch, more than {tolerance * 100:g} cm deep):"]
    width = max(len(f["id"]) for f in measured)
    for f in sorted(measured, key=lambda f: (-f["selfCollision"]["overlapping"], f["id"])):
        s = f["selfCollision"]
        if not s["overlapping"]:
            continue
        pairs = ", ".join(f"{p['pair']} {p['frames']} ({p['deepest'] * 100:.1f} cm)" for p in s["pairs"][:3])
        lines.append(f"  {f['id']:<{width}}  {s['overlapping']:>3}/{s['frames']:<3} frames  {pairs}")
    total, over = sum(f["selfCollision"]["frames"] for f in measured), sum(f["selfCollision"]["overlapping"] for f in measured)
    lines.append(f"body parts total: {over} of {total} figure frames ({over / max(total, 1):.1%}); "
                 f"{len(result['figures']) - len(measured)} figures without a body model")
    return lines


def arm_trunk_lines(result):
    """Forearm and hand in the trunk as drawn (window.__figureCheck's `armInTrunk` per figure, feature 027 US4): one line per figure with
    frames over the tolerance, its deepest frames, and the total."""
    measured = [f for f in result["figures"] if f.get("armInTrunk")]
    if not measured:
        return []
    tolerance = measured[0]["armInTrunk"]["tolerance"]
    lines = [f"forearm or hand in the trunk as drawn (more than {tolerance * 1000:g} mm inside shirt, shorts or trunk skin):"]
    width = max(len(f["id"]) for f in measured)
    for f in sorted(measured, key=lambda f: (-f["armInTrunk"]["inside"], f["id"])):
        a = f["armInTrunk"]
        if not a["inside"]:
            continue
        worst = ", ".join(f"frame {w['frame']} {w['part']}.{w['side']} {w['depth'] * 100:.1f} cm" for w in a["worst"][:3])
        lines.append(f"  {f['id']:<{width}}  {a['inside']:>3}/{a['frames']:<3} frames {a['share']:6.1%}  deepest: {worst}")
    total, inside = sum(f["armInTrunk"]["frames"] for f in measured), sum(f["armInTrunk"]["inside"] for f in measured)
    lines.append(f"arms in the trunk total: {inside} of {total} figure frames ({inside / max(total, 1):.1%})")
    return lines


def joint_range_lines(result):
    """Poses outside the joint range table (window.__figureCheck's `jointRange` per figure, feature 027 US4, SC-008): one line per figure
    with frames beyond the tolerance and its largest excesses, and the total."""
    measured = [f for f in result["figures"] if f.get("jointRange")]
    if not measured:
        return []
    tolerance = measured[0]["jointRange"]["tolerance"]
    lines = [f"joint range (scene joints and the figure's forearm, wrist and elbow, more than {tolerance:g}° beyond the table):"]
    width = max(len(f["id"]) for f in measured)
    for f in sorted(measured, key=lambda f: (-f["jointRange"]["violating"], f["id"])):
        r = f["jointRange"]
        if not r["violating"]:
            continue
        worst = ", ".join(f"{w['joint']}.{w['direction']}{'.' + w['side'] if w['side'] else ''} +{w['excess']:g}° (frame {w['frame']})"
                          for w in r["worst"][:3])
        lines.append(f"  {f['id']:<{width}}  {r['violating']:>3}/{r['frames']:<3} frames {r['share']:6.1%}  {worst}")
    total, over = sum(f["jointRange"]["frames"] for f in measured), sum(f["jointRange"]["violating"] for f in measured)
    lines.append(f"joint range total: {over} of {total} figure frames ({over / max(total, 1):.1%})")
    return lines
