"""Ball contacts, passes and shots from the ball track.

A ball only changes its speed at a contact (foot, head, body, post) or when it bounces; otherwise it rolls or flies
smoothly. Contacts are searched for on that basis: before and after each frame a straight path is fitted to the found positions
(rolling with friction and flight look straight enough over such short pieces); the jump in velocity between the two paths
is the strength of the contact. Peaks above that, at least MIN_DV m/s, with a minimum spacing, are contacts.

The kind follows from the speed before and after the contact: light touch (dribbling), pass, shot. The limits are initial values for
youth football and are measured against the reference (tools/ball_eval.py). Foot and player come from tools/ball_events.assign.

A contact is only as accurate as the track in the frame allows: where the ball could not be seen before or after the contact, the
path is missing on one side, and the confidence drops accordingly.
"""
from dataclasses import dataclass, field

import numpy as np

SIDE_S = 0.25          # s: this much track before and after a frame goes into the fit
MIN_SIDE = 4           # found positions per side for a side to count
NOISE_FLOOR_M = 0.03   # m: less position noise is not assumed
MIN_Z = 4.0            # the jump must be this many uncertainties large (otherwise noise)
MIN_DV = 1.5           # m/s: a smaller jump in velocity is not a contact
MIN_GAP_S = SIDE_S     # s: a shorter distance counts as the same event (a contact throws side peaks at the spacing of the window width)
TOUCH_MS = 6.0         # m/s: up to here light touch (dribbling)
SHOT_MS = 16.0         # m/s: from here shot
NEAR_FOOT_M = 1.1      # m: a foot must be this close to the ball for a player to be assigned


@dataclass
class Contact:
    frame: int
    time: float
    pos: tuple
    speed_in: float
    speed_out: float
    jump: float                # m/s jump in velocity
    kind: str                  # touch, pass, shot
    sides: int                 # 2 = track seen before and after the contact, 1 = only one side
    confidence: float
    player: object = None
    foot: object = None
    extra: dict = field(default_factory=dict)


def fit_side(t: np.ndarray, p: np.ndarray, at: float):
    """Straight path with constant velocity through positions p (n, 2) at times t; position and velocity at `at`.
    Straight instead of a parabola: the positions in the frame are noisy by decimetres, a parabola over such short pieces would inflate the noise into
    velocity jumps; the deceleration of rolling (around 1 m/s²) hardly matters over 0.25 s.
    Returns: position, velocity, uncertainty of the velocity (m/s, from the noise of the positions, at least NOISE_FLOOR_M
    assumed). Fewer than three positions: None."""
    if len(t) < 3:
        return None
    x = t - at
    A = np.column_stack([np.ones_like(x), x])
    coef, *_ = np.linalg.lstsq(A, p, rcond=None)
    resid = p - A @ coef
    sigma = max(NOISE_FLOOR_M, float(np.sqrt((resid ** 2).sum() / max(1, len(t) - 2) / 2)))
    return coef[0], coef[1], sigma / float(np.sqrt(((x - x.mean()) ** 2).sum()))


def jumps(pos: np.ndarray, fps: float) -> tuple:
    """Per frame: jump in velocity (m/s) between the path before and after, speed before, speed after, number of sides
    with a track, jump in units of its uncertainty. Frames without a track on both sides: NaN."""
    n = len(pos)
    ok = ~np.isnan(pos[:, 0])
    side = max(2, round(SIDE_S * fps))
    jump, z = np.full(n, np.nan), np.full(n, np.nan)
    v_in, v_out = np.full(n, np.nan), np.full(n, np.nan)
    sides = np.zeros(n, int)
    t_all = np.arange(n) / fps
    for f in range(n):
        lo, hi = max(0, f - side), min(n, f + side + 1)
        before = [i for i in range(lo, f + 1) if ok[i]]
        after = [i for i in range(f, hi) if ok[i]]
        a = fit_side(t_all[before], pos[before], f / fps) if len(before) >= MIN_SIDE else None
        b = fit_side(t_all[after], pos[after], f / fps) if len(after) >= MIN_SIDE else None
        sides[f] = (a is not None) + (b is not None)
        if a is not None:
            v_in[f] = np.linalg.norm(a[1])
        if b is not None:
            v_out[f] = np.linalg.norm(b[1])
        if a is not None and b is not None:
            jump[f] = np.linalg.norm(b[1] - a[1])
            z[f] = jump[f] / np.hypot(a[2], b[2])
    return jump, v_in, v_out, sides, z


def classify(speed_out: float) -> str:
    return "shot" if speed_out >= SHOT_MS else "pass" if speed_out > TOUCH_MS else "touch"


def find_contacts(pos: np.ndarray, fps: float) -> list:
    """Contacts from the ball track pos (n, 2) in metres (NaN = not found); sorted by time."""
    jump, v_in, v_out, sides, z = jumps(pos, fps)
    strength = np.where(np.nan_to_num(z, nan=0.0) >= MIN_Z, np.nan_to_num(jump, nan=0.0), 0.0)
    gap = max(1, round(MIN_GAP_S * fps))
    found = []
    for f in np.argsort(-strength):
        if strength[f] < MIN_DV:
            break
        if all(abs(f - c) >= gap for c in found):
            found.append(int(f))
    contacts = []
    for f in sorted(found):
        sure = min(1.0, strength[f] / (3 * MIN_DV), z[f] / (3 * MIN_Z))
        contacts.append(Contact(f, f / fps, tuple(pos[f]), float(v_in[f]), float(v_out[f]), float(strength[f]),
                                classify(float(v_out[f])), int(sides[f]), float(sure)))
    return contacts


def assign(contacts: list, feet: np.ndarray, keys: list) -> list:
    """Assigns the nearest foot to each contact. feet: (T, F, 2) foot positions of all players (NaN = none), keys: player per F.
    If no foot is closer than NEAR_FOOT_M, the contact stays without a player (ball far from everyone: head, post or track wrong)."""
    for c in contacts:
        d = np.linalg.norm(feet[c.frame] - np.asarray(c.pos), axis=1)
        if np.isnan(d).all():
            continue
        k = int(np.nanargmin(d))
        if d[k] <= NEAR_FOOT_M:
            c.player = keys[k]
            c.extra["footDistance"] = round(float(d[k]), 2)
    return contacts
