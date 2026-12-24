"""From recordings to a report (T024): finds the flash in every unit, puts the units on one timeline, runs the detector on the frames
around the reference points, measures, and benchmarks the detector on the same frames.

A recording is a unit folder as `live.unit record` writes it: `rec-NNNNNN.mkv` segments and `index.csv`.
"""
from dataclasses import dataclass
from pathlib import Path

import cv2

from live.calib import intrinsics as intrinsics_module
from live.calib import report as calibration
from live.eval import bench, flash, metrics, models as candidates, report
from live.fusion import triangulate
from live.unit import recorder

NS = 1_000_000_000
PADDING_S = 0.3                # frames this close to a reference interval are analysed
BENCH_IMAGES = 8


class EvaluationError(RuntimeError):
    pass


@dataclass
class Unit:
    unit_id: str
    folder: Path
    times_ns: list
    segments: list              # [(path, first frame number, frame count)]
    camera: triangulate.Camera
    size: tuple


def load_unit(folder, calibration_path, intrinsics_path):
    folder = Path(folder)
    index = folder / recorder.INDEX_NAME
    if not index.exists():
        raise EvaluationError(f"{folder} has no {recorder.INDEX_NAME}")
    times, segments = _match_index(folder, recorder.read_rows(index))
    calib = calibration.load(calibration_path)
    lens = intrinsics_module.load(intrinsics_path)
    camera = triangulate.Camera(lens.camera_matrix(), lens.dist_coeffs(), calib.pose, width=lens.image_size[0])
    return Unit(calib.unit_id, folder, times, segments, camera, tuple(lens.image_size))


def _count_frames(path):
    """(Frames in the file, whether the recorder closed it)."""
    cap = cv2.VideoCapture(str(path))
    try:
        if flash.is_closed(cap):
            return int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), True
        count = 0
        while cap.grab():
            count += 1
        return count, False
    finally:
        cap.release()


def _match_index(folder, rows):
    """(Capture time of every usable frame, segments). A recorder that was killed loses the end of its open file, but not the index rows
    of those frames: they are left out. In a file that was closed, and in an index without file numbers, every row must have its frame; a
    closed file can hold one frame more, when the recorder died between the frame and its row and ffmpeg closed the file."""
    files = [(path, *_count_frames(path)) for path in sorted(folder.glob("rec-??????.mkv"))]
    total = sum(count for _, count, _ in files)
    if total == 0:
        raise EvaluationError(f"{folder} has no recorded frames")
    by_file = {}
    for _, time_ns, file in rows:
        by_file.setdefault(file, []).append(time_ns)
    if None in by_file:
        if total != len(rows):
            raise EvaluationError(f"{folder}: {total} frames in the files but {len(rows)} in the index")
        by_file = None
    times, segments = [], []
    for path, count, closed in files:
        if by_file is None:
            mine = [t for _, t, _ in rows[len(times):len(times) + count]]
        else:
            mine = by_file.pop(int(path.stem[4:]), [])
            if closed and count not in (len(mine), len(mine) + 1):
                raise EvaluationError(f"{path}: {count} frames in the file but {len(mine)} in the index")
        count = min(count, len(mine))
        segments.append((path, len(times), count))
        times += mine[:count]
    if by_file:
        raise EvaluationError(f"{folder}: the index names files that are missing: {sorted(by_file)}")
    if not times:
        raise EvaluationError(f"{folder} has no recorded frames")
    return times, segments


def find_unit_marks(unit, head_s=120.0, tail_s=120.0):
    """The flashes at the start and at the end of the recording (the middle is not read)."""
    head_end, tail_start = unit.times_ns[0] + head_s * NS, unit.times_ns[-1] - tail_s * NS
    series = []
    for path, first, count in unit.segments:              # the end can reach back into the file before the last one
        times = unit.times_ns[first:first + count]
        if count and (times[0] < head_end or times[-1] >= tail_start):
            series += flash.scan(path, times, head_s=max(0.0, (head_end - times[0]) / NS), tail_s=max(0.0, (times[-1] - tail_start) / NS))
    return flash.find_marks(series)


def timeline(units):
    """Clock models that turn each unit's time into seconds on the timeline of the first unit (0 = its first flash), and the offset report."""
    marks = {u.unit_id: find_unit_marks(u) for u in units}
    for unit in units:
        if not marks[unit.unit_id]:
            raise EvaluationError(f"no flash found in {unit.unit_id}")
    base = units[0].unit_id
    zero = marks[base][0].time_ns
    models, offsets, notes = {}, {}, []
    for unit in units:
        mine, ref = marks[unit.unit_id], marks[base]
        count = min(len(mine), len(ref))
        if len(mine) != len(ref):
            notes.append(f"{unit.unit_id}: {len(mine)} flashes against {len(ref)} in {base}; the first {count} were used")
        model, _ = flash.clock_between(ref[:count], mine[:count])
        models[unit.unit_id] = model
        offsets[unit.unit_id] = model.offset_ns / 1e6
    return models, zero, offsets, notes


def frame_selection(unit, model, zero, reference, stride):
    """Frame numbers whose timeline time lies within a reference interval, at every stride-th frame."""
    spans = [(p.start - PADDING_S, p.end + PADDING_S) for p in reference.points if p.start is not None]
    chosen = []
    for number, t in enumerate(unit.times_ns):
        seconds = (model.to_fusion(t) - zero) / NS
        if number % stride == 0 and any(a <= seconds <= b for a, b in spans):
            chosen.append((number, seconds))
    return chosen


def read_frames(unit, chosen):
    """(timeline seconds, image) for the chosen frame numbers, read segment by segment with a seek to the first wanted frame."""
    wanted = dict(chosen)
    for path, first, count in unit.segments:
        numbers = sorted(n for n in wanted if first <= n < first + count)
        if not numbers:
            continue
        cap = cv2.VideoCapture(str(path))
        flash.seek(cap, numbers[0] - first)
        position = numbers[0]
        for number in numbers:
            while position < number:
                cap.grab()
                position += 1
            ok, image = cap.read()
            position += 1
            if not ok:
                break
            yield wanted[number], image
        cap.release()


def analyse(unit, model, zero, reference, detector, stride=1):
    """The unit's frames in the metrics format and the images used, from running the detector around the reference intervals."""
    frames, images = [], []
    for seconds, image in read_frames(unit, frame_selection(unit, model, zero, reference, stride)):
        result = detector.detect(image)
        frames.append({"time": seconds,
                       "persons": [{"box": list(p.box), "conf": p.conf, "kp": p.kp.tolist()} for p in result.persons],
                       "ball": [{"x": b.x, "y": b.y, "r": b.r, "conf": b.conf} for b in result.balls]})
        if len(images) < BENCH_IMAGES:
            images.append(image)
    return frames, images


def evaluate(unit_folders, calibration_paths, intrinsics_paths, reference, detector, board, model_name, bench_seconds=5400.0, stride=1, sensors=None, clock=None):
    """Runs the whole evaluation and returns an EvaluationReport."""
    units = [load_unit(f, c, i) for f, c, i in zip(unit_folders, calibration_paths, intrinsics_paths)]
    if not units or len({u.unit_id for u in units}) != len(units):
        raise EvaluationError("give one recording, calibration and intrinsics per unit, with different unit ids")
    models, zero, offsets, notes = timeline(units)
    notes += [f"not evaluated: {name} {reason}" for name, reason in candidates.missing_adapters().items()]
    runs, images = [], []
    for unit in units:
        frames, used = analyse(unit, models[unit.unit_id], zero, reference, detector, stride)
        if not frames:
            notes.append(f"{unit.unit_id}: no frames inside the reference intervals")
        runs.append(metrics.UnitRun(unit.unit_id, unit.camera, unit.size, frames))
        images += used
    if not images:
        raise EvaluationError("no frames inside any reference interval; check the times in the reference file")
    measured = metrics.measure(runs, reference)
    ran = bench.run(detector, images, bench_seconds, sensors=sensors, **({'clock': clock} if clock else {}))
    return report.build(board, model_name, [u.unit_id for u in units], measured, ran, offsets, notes)
