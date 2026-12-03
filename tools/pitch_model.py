"""Geometry of the standard football pitch: the dimensions of the markings and the lines as point sequences.

World coordinates: metres, origin at the centre spot, x along the pitch, y across, z up.
"""
import numpy as np

BOX, BOX_W, SIX, SIX_W, RADIUS, SPOT = 16.5, 40.32, 5.5, 18.32, 9.15, 11.0
GOAL_W, GOAL_H = 7.32, 2.44


def model_lines(length, width, step=0.05):
    """Lines of the standard pitch and the crossbars as point sequences (n, 3), point spacing step in metres."""
    hl, hw = length / 2, width / 2

    def seg(a, b):
        a, b = np.array(a, float), np.array(b, float)
        n = int(np.linalg.norm(b - a) / step) + 2
        p = a + np.linspace(0, 1, n)[:, None] * (b - a)
        return p if p.shape[1] == 3 else np.column_stack([p, np.zeros(n)])

    def arc(cx, a0, a1):
        ang = np.linspace(a0, a1, int(abs(a1 - a0) * RADIUS / step) + 2)
        return np.column_stack([cx + RADIUS * np.cos(ang), RADIUS * np.sin(ang), np.zeros(len(ang))])

    lines = {"touch-": seg((-hl, -hw), (hl, -hw)), "touch+": seg((-hl, hw), (hl, hw)), "half": seg((0, -hw), (0, hw)),
             "circle": arc(0, 0, 2 * np.pi)}
    half = np.arccos((BOX - SPOT) / RADIUS)
    for s, tag in ((-1, "L"), (1, "R")):
        g = s * hl
        lines["goal" + tag] = seg((g, -hw), (g, hw))
        for name, depth, wide in (("box", BOX, BOX_W), ("six", SIX, SIX_W)):
            lines[name + tag + "a"] = seg((g, -wide / 2), (g - s * depth, -wide / 2))
            lines[name + tag + "b"] = seg((g - s * depth, -wide / 2), (g - s * depth, wide / 2))
            lines[name + tag + "c"] = seg((g - s * depth, wide / 2), (g, wide / 2))
        turn = np.pi if s == 1 else 0.0
        lines["arc" + tag] = arc(g - s * SPOT, turn - half, turn + half)
        lines["bar" + tag] = seg((g, -GOAL_W / 2, GOAL_H), (g, GOAL_W / 2, GOAL_H))
    return lines
