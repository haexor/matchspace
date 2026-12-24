"""Recorder (R2): copies the camera's MJPEG frames unchanged into Matroska files and writes a frame-time index (frame number, capture time, file number)."""
import subprocess
from pathlib import Path

INDEX_NAME = "index.csv"
_FRAME_PERIOD_TOLERANCE = 1.5       # a step above this many frame periods means frames are missing


class FfmpegMuxer:
    """Matroska file written by `ffmpeg -c copy`: the JPEG frames go in as they are, nothing is decoded or encoded.
    ffmpeg runs in its own session: Ctrl+C in a terminal goes to the whole process group and would end ffmpeg before the last frames are
    written. It ends when its input is closed."""

    def __init__(self, path, fps):
        self.path = Path(path)
        self._proc = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-y", "-f", "mjpeg", "-framerate", str(fps), "-i", "pipe:0", "-c", "copy", str(path)],
            stdin=subprocess.PIPE, start_new_session=True)

    def write(self, data):
        self._proc.stdin.write(data)
        self._proc.stdin.flush()       # the index row follows: the frame must not wait in a buffer that is lost when this process dies

    def close(self):
        self._proc.stdin.close()
        if self._proc.wait() != 0:
            raise RuntimeError(f"ffmpeg failed while writing {self.path.name}")


class Recorder:
    """Writes frames to `rec-NNNNNN.mkv` files of segment_seconds each (a crash then costs at most the open file's tail) and to one index file."""

    def __init__(self, folder, fps, segment_seconds=600, muxer_factory=None):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.fps = fps
        self._frames_per_file = max(1, round(segment_seconds * fps))
        self._factory = muxer_factory or (lambda path: FfmpegMuxer(path, fps))
        self._muxer = None
        self._in_file = 0
        existing_indices = [int(path.stem[4:]) for path in self.folder.glob("rec-??????.mkv") if path.stem[4:].isdigit()]
        self._file_index = max(existing_indices, default=-1)
        index_path = self.folder / INDEX_NAME
        existing_rows = read_index(index_path) if index_path.exists() and index_path.stat().st_size else []
        self._drop_cut_off_row(index_path)
        self._last_frame = existing_rows[-1][0] if existing_rows else -1
        self._frame_offset = None
        self._index = open(index_path, "a", encoding="utf-8")
        if self._index.tell() == 0:
            self._index.write("frame,time_ns,file\n")

    @staticmethod
    def _drop_cut_off_row(index_path):
        """A power loss can leave half a row at the end; the next row must not be appended to it."""
        if index_path.exists():
            with open(index_path, "r+b") as f:
                f.truncate(f.read().rfind(b"\n") + 1)

    def write(self, frame):
        if frame.jpeg is None:
            raise ValueError("the recorder needs the camera's MJPEG bytes (raw capture)")
        if self._muxer is None or self._in_file >= self._frames_per_file:
            self._rotate()
        self._muxer.write(frame.jpeg)
        self._in_file += 1
        if self._frame_offset is None:
            self._frame_offset = max(0, self._last_frame + 1 - frame.number)
        frame_number = frame.number + self._frame_offset
        self._index.write(f"{frame_number},{frame.time_ns},{self._file_index}\n")
        self._index.flush()
        self._last_frame = frame_number

    def _rotate(self):
        if self._muxer is not None:
            self._muxer.close()
        self._file_index += 1
        self._muxer = self._factory(self.folder / f"rec-{self._file_index:06d}.mkv")
        self._in_file = 0

    def close(self):
        if self._muxer is not None:
            self._muxer.close()
            self._muxer = None
        self._index.close()


def read_index(path):
    """Returns [(frame number, capture time in ns), ...] from an index file; a last row that was cut off while it was written is left out."""
    return [row[:2] for row in read_rows(path)]


def read_rows(path):
    """As read_index, with the number of the file that holds the frame (N of rec-N.mkv; None in an index written before it was recorded)."""
    rows = []
    with open(path, encoding="utf-8") as f:
        next(f, None)                             # header
        for line in f:
            if not line.endswith("\n"):
                break
            frame, time_ns, *file = line.split(",")
            rows.append((int(frame), int(time_ns), int(file[0]) if file else None))
    return rows


def missing_seconds(times_ns, fps):
    """Seconds of recording lost: for every step between two frames that is longer than 1.5 frame periods, the time beyond one period (SC-002)."""
    period = 1e9 / fps
    lost = 0.0
    for before, after in zip(times_ns, times_ns[1:]):
        step = after - before
        if step > _FRAME_PERIOD_TOLERANCE * period:
            lost += step - period
    return lost / 1e9
