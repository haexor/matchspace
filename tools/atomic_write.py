"""Writes a file so that an interrupted run never leaves a truncated one: temp file in the same folder, then os.replace."""
import json
import os
from pathlib import Path


def atomic_write(path, writer, mode="wb"):
    """Calls writer(file) on a temp file next to path, then moves it over path; on any error the old path stays and the temp file is removed."""
    path = Path(path)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        with open(tmp, mode, **({"encoding": "utf-8"} if "b" not in mode else {})) as f:
            writer(f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def write_bytes(path, data):
    atomic_write(path, lambda f: f.write(data))


def write_text(path, text):
    atomic_write(path, lambda f: f.write(text), mode="w")


def write_json(path, obj, trailing_newline=False, **dumps_args):
    """json.dumps(obj, **dumps_args) (plus a final newline when asked) written atomically."""
    write_text(path, json.dumps(obj, **dumps_args) + "\n" * trailing_newline)


def save_npz(path, compressed=True, **arrays):
    """np.savez_compressed (or np.savez) to path, atomically; like numpy it appends .npz when the name lacks it."""
    import numpy as np   # only here, so scripts without numpy can import this module
    path = str(path)
    atomic_write(path if path.endswith(".npz") else path + ".npz", lambda f: (np.savez_compressed if compressed else np.savez)(f, **arrays))


def save_npy(path, array):
    import numpy as np
    atomic_write(path, lambda f: np.save(f, array))
