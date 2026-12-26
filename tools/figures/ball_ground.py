"""The ball on the grass where the ball search of the scene lost it: resting before a kick, or rolling. Used by ball_path.py. Tests: tests/test_figures_ball.py."""
from dataclasses import dataclass

import numpy as np

from figures import ball_rays as br
from scene_util import runs

MIN_REST = 0.5            # s
WITHOUT_GAP = 0.8         # share of its frames in which a resting ball is found
PAUSE = 1.0               # s without a find after which a ball at the same place rests there anew
REST_SCORE = 0.25         # a mark on the pitch looks less like a ball
KNOWN = 0.3               # a rest the path of the scene explains to this share is no news
NEAR_PATH = 6.0           # m: the path passes this close before or after the rest
LEAD = 0.6                # s: from the rest straight to the next place where the ball was seen
OUTSIDE = 1.0             # m: so far beside the pitch a ball may roll
FASTEST = 28.0            # m/s: hard pass
FOUND, PER_GAP, PER_SPEED = 0.25, 0.08, 0.012      # worth of a find beside its score, price per frame without one, price per m/s
MIN_FOUND = 0.5           # share of the frames in which a rolling ball is found
CALM = 1.3                # frames: smoothing of a rolling ball


@dataclass(frozen=True)
class Clock:
    """Frames of the scene and of the video."""

    scene_fps: float
    frames: int               # of the scene
    video_fps: float
    video_frames: int

    @property
    def times(self) -> np.ndarray:
        return np.arange(self.frames) / self.scene_fps

    def scene(self, video_frame: float) -> float:
        return video_frame / self.video_fps * self.scene_fps


def resting(sightings: br.Sightings, ball: np.ndarray, agrees: np.ndarray, clock: Clock, half_pitch: tuple[float, float]) -> list[tuple[int, int]]:
    """A ball that rests looks like a mark on the pitch to the search. But it is found without a gap and gone once it is played. Writes the places into `ball`
    (frames, 3), marks the frames in `agrees` and returns the stretches [(from, to)] of the scene (inclusive)."""
    finds, left, out = sightings.still, np.ones(len(sightings.still), bool), []
    rests: list[np.ndarray] = []
    while left.any():
        k = int(np.flatnonzero(left)[0])
        mark = np.flatnonzero(left & br.same_mark(finds, k))
        left[mark] = False
        if finds.frame[mark].min() <= 3 and finds.frame[mark].max() >= clock.video_frames - 4:       # always there: a mark on the pitch
            continue
        rests += _split(finds, mark, PAUSE * clock.video_fps)
    for mark in rests:
        frames = np.unique(finds.frame[mark])
        first, last = int(frames[0]), int(frames[-1])
        if len(frames) < MIN_REST * clock.video_fps or len(frames) < WITHOUT_GAP * (last - first + 1) or np.median(finds.score[mark]) < REST_SCORE:
            continue
        place = _place(finds, mark)
        if abs(place[0]) > half_pitch[0] or abs(place[1]) > half_pitch[1] or agrees[first:last + 1].mean() > KNOWN:
            continue
        start, end = int(np.ceil(clock.scene(first))), min(clock.frames - 1, int(clock.scene(last)))
        beside = [f for f in (start - 3, end + 3) if 0 <= f < clock.frames]
        if not any(np.linalg.norm(ball[f] - place) < NEAR_PATH for f in beside):
            continue
        ball[start:end + 1] = place
        seen = runs(agrees)
        after, before = next((a for a, _ in seen if a > last), None), next((b for _, b in reversed(seen) if b < first), None)
        for edge, step, target in ((end, 1, after), (start, -1, before)):
            if target is not None:
                _lead(ball, place, edge, step, int(round(clock.scene(target))), clock)
        agrees[first:last + 1] = True
        out.append((start, end))
    return out


def _split(finds: br.Finds, mark: np.ndarray, pause: float) -> list[np.ndarray]:
    """The finds of one place, apart wherever nothing was found there for more than `pause` frames."""
    mark = mark[np.argsort(finds.frame[mark], kind="stable")]
    return np.split(mark, np.flatnonzero(np.diff(finds.frame[mark]) > pause) + 1)


def _place(finds: br.Finds, mark: np.ndarray) -> np.ndarray:
    """Where the ball of these finds lies: the middle of their rays, which all but coincide."""
    ray = np.median(finds.ray[mark], axis=0)
    return br.on_grass(finds.origin[mark[0]], ray)


def _lead(ball: np.ndarray, place: np.ndarray, edge: int, step: int, target: int, clock: Clock) -> None:
    """Straight way from the rest at frame `edge` to where the ball is at frame `target`."""
    length = abs(target - edge)
    if 1 < length <= LEAD * clock.scene_fps and 0 <= target < clock.frames:
        for k in range(1, length):
            ball[edge + step * k] = place + (ball[target] - place) * k / length


def link(frames: np.ndarray, places: np.ndarray, worth: np.ndarray, fps: float) -> list[int] | None:
    """The chain of finds from the first row to the last that explains most and is never faster than a hard pass. Rows sorted by frame; None when there is no way."""
    best, before = np.full(len(frames), -np.inf), np.full(len(frames), -1)
    best[0] = 0
    for k in range(1, len(frames)):
        earlier = np.flatnonzero((frames[:k] < frames[k]) & (best[:k] > -np.inf))
        if not len(earlier):
            continue
        gap = frames[k] - frames[earlier]
        speed = np.hypot(*(places[k] - places[earlier]).T) / (gap / fps)
        total = np.where(speed > FASTEST, -np.inf, best[earlier] + worth[k] - PER_GAP * (gap - 1) - PER_SPEED * speed)
        best[k], before[k] = total.max(), earlier[total.argmax()]
    if best[-1] == -np.inf:
        return None
    chain = [len(frames) - 1]
    while chain[-1] != 0:
        chain.append(int(before[chain[-1]]))
    return chain[::-1]


def calm(path: np.ndarray, reach: int = 4) -> np.ndarray:
    """Path (n, 2) without the jitter of the single finds. Both ends stay where they are."""
    weight = np.exp(-0.5 * (np.arange(-reach, reach + 1) / CALM) ** 2)
    padded = np.pad(path, ((reach, reach), (0, 0)), "reflect", reflect_type="odd")
    return np.column_stack([np.convolve(column, weight / weight.sum(), "valid") for column in padded.T])


def rolling(sightings: br.Sightings, ball: np.ndarray, first: int, last: int, clock: Clock, half_pitch: tuple[float, float]) -> tuple[np.ndarray, np.ndarray] | None:
    """The ball between the video frames `first` and `last`, at which it is known: the finds on the grass that link up best. Returns the frames of the scene and the
    places (n, 2), None when too little was found."""
    finds = sightings.moving
    finds = finds.take(np.flatnonzero((finds.frame > first) & (finds.frame < last) & (finds.ray[:, 2] < 0)))
    ground = br.on_grass(finds.origin, finds.ray)[:, :2]
    inside = (np.abs(ground) < np.add(half_pitch, OUTSIDE)).all(axis=1)
    ends = br.at_times(ball, clock.times, np.array([first, last]) / clock.video_fps)[:, :2]
    frames = np.r_[first, finds.frame[inside], last]
    places = np.vstack([ends[:1], ground[inside], ends[1:]])
    worth = np.r_[0, FOUND + finds.score[inside], 0]
    order = np.argsort(frames, kind="stable")
    chain = link(frames[order], places[order], worth[order], clock.video_fps)
    if chain is None or len(chain) - 2 < MIN_FOUND * (last - first - 1):
        return None
    chain = order[chain]
    video = np.arange(first, last + 1)
    path = calm(br.at_times(places[chain], frames[chain], video))
    scene = np.arange(int(np.ceil(clock.scene(first))), int(np.floor(clock.scene(last))) + 1)
    return scene, br.at_times(path, video / clock.video_fps, scene / clock.scene_fps)
