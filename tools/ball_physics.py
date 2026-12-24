"""Ball physics: flight with height, rolling on the ground, bouncing.

The panorama shows the ball only as a direction (viewing ray through the ball pixel). On the ground the height is known (ball diameter) and
with it the point on the ray. In flight it is not: the same direction fits many heights. Then physics helps: between two
contacts the ball flies on a projectile parabola (gravity known, air resistance small). Position and velocity at the start time
are six unknowns; each ray gives two equations (the point must lie on the ray), so the path is determined with around ten
frames, as long as the ray turns enough during the flight. If the ball flies exactly towards the camera or away from it,
the height stays undetermined; that is reported as uncertainty, not concealed.

Rolling: uniformly decelerated on the ground (height = ball radius), the same calculation with the height held fixed.
Which model fits better is decided by the residual error to the rays and by plausibility (path never below the ground).
Bouncing: if one model explains the course poorly and two models clearly better, it is split at the best cut.

The input is rays, not pixels: this makes the calculation testable without a camera model (tools/ball_motion.py connects it to the camera).
"""
from dataclasses import dataclass

import numpy as np

G = 9.81               # m/s²
RADIUS = 0.11          # m: ball radius (the centre on the ground is this high)
MIN_OBS = 8            # observations from which a piece is fitted
FLIGHT_GAIN = 0.7      # flight only counts if its residual error is below this share of the rolling one
MIN_APEX = 0.35        # m: lower flight arcs count as rolling
MAX_Z_SIGMA = 0.6      # m: report an uncertain height as "undetermined"
MIN_RANGE = 3.0        # m: closer than this in front of the camera is no ball path (the camera position is the trivial solution of all rays)
MAX_HEIGHT = 15.0      # m
AREA = (65.0, 45.0)    # m: largest values of x and y (pitch with margin)
MAX_SPEED = 35.0       # m/s: no ball rolls faster; a "rolling" above it is a wrongly assumed flight or a wrong track
BOUNCE_TOL = 0.12      # m: how far a flight path may fall below the ground before it counts as impossible
SPLIT_MIN_RMS = 0.05   # m: a split is only attempted at a larger residual error of a model
SPLIT_GAIN = 0.5       # the split only counts if the residual error stays below this share
MAX_GAIN = 0.7         # m/s: a rolling ball only gets slower; a larger gain in speed within a piece is a contact that was not seen
NOISE_FLOOR_RAD = 1e-4 # rad: minimum noise of the ray direction


@dataclass
class Fit:
    kind: str          # flight, ground
    p0: np.ndarray     # position at time t0 (3)
    v: np.ndarray      # velocity (3)
    a: np.ndarray      # acceleration (3): gravity in flight, friction on the ground
    t0: float
    rms: float         # m: mean perpendicular distance of the path from the rays
    z_sigma: float     # m: uncertainty of the height (largest value over the times)

    def at(self, t):
        x = np.asarray(t, float)[..., None] - self.t0
        return self.p0 + self.v * x + 0.5 * self.a * x * x


def _equations(origins, dirs, t, ranges, mode, t0):
    """Linear system A θ = b. flight: θ = (p0, v) with fixed gravity; ground: θ = (p0xy, vxy, axy) with height RADIUS."""
    n = len(t)
    x = t - t0
    I = np.eye(3)
    rows_A, rows_b = [], []
    for i in range(n):
        d = dirs[i] / np.linalg.norm(dirs[i])
        M = (I - np.outer(d, d)) / max(ranges[i], 1e-3)       # distance from the ray, weighted as an angle times 1 m
        e3 = np.array([0.0, 0.0, 1.0])
        if mode == "flight":
            A = np.hstack([M, M * x[i]])
            b = M @ (origins[i] + 0.5 * G * x[i] ** 2 * e3)
        else:
            Mxy = M[:, :2]
            A = np.hstack([Mxy, Mxy * x[i]] + ([Mxy * 0.5 * x[i] ** 2] if mode == "ground" else []))
            b = M @ (origins[i] - RADIUS * e3)
        rows_A.append(A)
        rows_b.append(b)
    return np.vstack(rows_A), np.concatenate(rows_b)


def gains_speed(f: Fit, t) -> bool:
    """The path gets faster along the way by more than MAX_GAIN (also after turning round): impossible for a ball that nobody touches."""
    speed = np.linalg.norm(f.v + f.a * (np.linspace(t[0], t[-1], 25) - f.t0)[:, None], axis=1)
    return bool((speed - np.minimum.accumulate(speed)).max() > MAX_GAIN)


def fit(origins, dirs, t, ranges, mode: str) -> Fit | None:
    """Fit a path to rays. origins, dirs (n, 3), t (n,) in seconds, ranges (n,) approximate distance (for the weighting).
    mode: flight, ground (rolling, never getting faster) or steady (ground at constant velocity)."""
    origins, dirs, t = np.asarray(origins, float), np.asarray(dirs, float), np.asarray(t, float)
    if len(t) < MIN_OBS:
        return None
    t0 = float(t.mean())
    A, b = _equations(origins, dirs, t, np.asarray(ranges, float), mode, t0)
    theta, *_ = np.linalg.lstsq(A, b, rcond=None)
    resid = A @ theta - b
    dof = max(1, 2 * len(t) - len(theta))      # a row block is projected off the viewing ray (rank 2): two independent equations per observation, not three
    s2 = float(resid @ resid) / dof
    s2 = max(s2, (NOISE_FLOOR_RAD) ** 2)
    rms = float(np.sqrt(resid @ resid / len(t))) * float(np.mean(ranges))   # angle back in metres (roughly, with the mean distance)
    if mode == "flight":
        p0, v, a = theta[:3], theta[3:6], np.array([0.0, 0.0, -G])
        cov = s2 * np.linalg.pinv(A.T @ A)
        zs = np.sqrt(np.maximum([cov[2, 2] + (ti - t0) ** 2 * cov[5, 5] + 2 * (ti - t0) * cov[2, 5] for ti in t], 0.0))
        z_sigma = float(zs.max())
    else:
        p0, v = np.append(theta[:2], RADIUS), np.append(theta[2:4], 0.0)
        a = np.append(theta[4:6], 0.0) if mode == "ground" else np.zeros(3)
        z_sigma = 0.0
    result = Fit("flight" if mode == "flight" else "ground", p0, v, a, t0, rms, z_sigma)
    too_fast = np.linalg.norm(result.v + result.a * (t - t0)[:, None], axis=1).max() > MAX_SPEED    # a wrong track, not a hidden kick: choose() sorts it out
    if mode == "ground" and not too_fast and gains_speed(result, t):
        return fit(origins, dirs, t, ranges, "steady")
    return result


@dataclass
class Segment:
    start: int
    stop: int          # exclusive
    kind: str          # flight, ground, unknown
    fit: Fit | None
    rms: float
    z_sigma: float


def inside(f: Fit, origins, dirs, t) -> bool:
    """Path lies in front of the camera (not on or behind it), below MAX_HEIGHT and within the terrain."""
    pts = f.at(t)
    ahead = ((pts - origins) * dirs).sum(axis=1)
    return bool((ahead >= MIN_RANGE).all() and (pts[:, 2] <= MAX_HEIGHT).all() and (np.abs(pts[:, 0]) <= AREA[0]).all()
                and (np.abs(pts[:, 1]) <= AREA[1]).all())


def choose(origins, dirs, t, ranges) -> tuple:
    """Better model for a piece. Returns: (kind, Fit). kind unknown if too few observations."""
    ground = fit(origins, dirs, t, ranges, "ground")
    if ground is None:
        return "unknown", None
    flight = fit(origins, dirs, t, ranges, "flight")
    if flight is None:
        return "ground", ground
    z = flight.at(t)[:, 2]
    plausible = (z.max() - RADIUS >= MIN_APEX and z.min() >= RADIUS - BOUNCE_TOL and flight.z_sigma <= MAX_Z_SIGMA
                 and inside(flight, origins, dirs, t))
    if plausible and flight.rms < FLIGHT_GAIN * ground.rms:
        return "flight", flight
    if (np.linalg.norm(ground.v + ground.a * (t - ground.t0)[:, None], axis=1).max() > MAX_SPEED
            or not inside(ground, origins, dirs, t)):
        return "unknown", ground    # neither rolling nor a plausible flight: claim nothing
    return "ground", ground


def _rms(kind_fit) -> float:
    return kind_fit[1].rms if kind_fit[1] is not None else float("inf")


def best_split(origins, dirs, t, ranges):
    """Split a piece in two if two models explain the course clearly better than one (bouncing, a contact
    that the track did not show). Returns: (index, residual error of both parts) or None."""
    whole = choose(origins, dirs, t, ranges)
    base = _rms(whole)
    if not np.isfinite(base) or base < SPLIT_MIN_RMS:
        return None
    best = None
    for cut in range(MIN_OBS, len(t) - MIN_OBS + 1):
        a = choose(origins[:cut], dirs[:cut], t[:cut], ranges[:cut])
        b = choose(origins[cut:], dirs[cut:], t[cut:], ranges[cut:])
        if a[0] == "unknown" or b[0] == "unknown":
            continue
        both = float(np.sqrt((_rms(a) ** 2 * cut + _rms(b) ** 2 * (len(t) - cut)) / len(t)))
        if best is None or both < best[1]:
            best = (cut, both)
    if best is not None and best[1] < SPLIT_GAIN * base:
        return best
    return None


def segment_track(origins, dirs, t, ranges, frames, depth: int = 2) -> list:
    """Splits a sequence of observations (between two contacts) into pieces with one model per piece (bouncing splits)."""
    origins, dirs, t, ranges = (np.asarray(x, float) for x in (origins, dirs, t, ranges))
    cut = best_split(origins, dirs, t, ranges) if depth > 0 else None
    if cut is not None:
        c = cut[0]
        return (segment_track(origins[:c], dirs[:c], t[:c], ranges[:c], frames[:c], depth - 1) +
                segment_track(origins[c:], dirs[c:], t[c:], ranges[c:], frames[c:], depth - 1))
    kind, f = choose(origins, dirs, t, ranges)
    return [Segment(int(frames[0]), int(frames[-1]) + 1, kind, f, f.rms if f else float("nan"), f.z_sigma if f else float("nan"))]
