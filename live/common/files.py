"""Atomic file writes and rotating append-only files for units (units do not import tools/)."""
import json
import os
import re
import secrets
from pathlib import Path


def atomic_write(path, writer, mode="wb"):
    """Calls writer(file) on a temp file next to path, then moves it over path; on any error the old file stays and the temp file is removed."""
    path = Path(path)
    tmp = path.with_name(f".{secrets.token_hex(8)}.tmp")
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
        with os.fdopen(fd, mode, **({} if "b" in mode else {"encoding": "utf-8"})) as f:
            writer(f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def write_bytes(path, data):
    atomic_write(path, lambda f: f.write(data))


def write_json(path, obj, **dumps_args):
    atomic_write(path, lambda f: f.write(json.dumps(obj, **dumps_args)), mode="w")


class RotatingFiles:
    """Appends records to `<stem>-NNNNNN<suffix>` files in a folder and starts the next file when a record would not fit under max_bytes.
    A record larger than max_bytes gets a file of its own. Each append is flushed so a crash loses at most the record being written."""

    def __init__(self, folder, stem, suffix, max_bytes):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.stem, self.suffix, self.max_bytes = stem, suffix, max_bytes
        self._pattern = re.compile(re.escape(stem) + r"-(\d{6})" + re.escape(suffix) + "$")
        existing = [self._number(p) for p in self.paths()]
        self._index = existing[-1] if existing else -1      # becomes the next file on the first append
        self._file = None
        self._size = 0
        self._fresh = True

    def _number(self, path):
        return int(self._pattern.match(path.name).group(1))

    def _path(self, index):
        return self.folder / f"{self.stem}-{index:06d}{self.suffix}"

    def paths(self):
        return sorted(p for p in self.folder.iterdir() if self._pattern.match(p.name))

    def append(self, data):
        """Writes data and returns (file index, offset in that file)."""
        if self._file is None or (self._size and self._size + len(data) > self.max_bytes):
            if self._file is not None:
                retired, self._file = self._file, None
                retired.close()
            next_index = self._index + 1
            next_file = open(self._path(next_index), "ab")
            self._file = next_file
            self._index = next_index
            self._size = 0
        offset = self._size
        try:
            self._file.write(data)
            self._file.flush()
            os.fsync(self._file.fileno())
        except BaseException:
            failed_file, self._file = self._file, None
            self._size = 0
            try:
                failed_file.close()
            except OSError:
                pass
            raise
        self._size += len(data)
        return self._index, offset

    def prune(self, keep):
        """Deletes all but the newest `keep` files (never the one being written)."""
        for path in self.paths()[:-keep] if keep > 0 else self.paths():
            if self._file is not None and self._number(path) == self._index:
                continue
            path.unlink()

    def close(self):
        if self._file is not None:
            self._file.close()
            self._file = None
