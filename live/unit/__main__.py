"""Commands of a unit (contracts/cli.md). `record` writes the Matroska files and the frame-time index only."""
import argparse
import signal
import sys
import threading
from pathlib import Path

from live.unit import capture, recorder


class StopFlag:
    def __init__(self):
        self._event = threading.Event()

    def set(self, *_):
        self._event.set()

    def is_set(self):
        return self._event.is_set()


def _parser():
    parser = argparse.ArgumentParser(prog="python -m live.unit")
    sub = parser.add_subparsers(dest="command", required=True)
    rec = sub.add_parser("record", help="record the camera into Matroska files and a frame-time index")
    rec.add_argument("--device", required=True)
    rec.add_argument("--out", required=True)
    rec.add_argument("--unit-id", required=True)
    rec.add_argument("--fps", type=int, default=30)
    rec.add_argument("--exposure-ms", type=float, default=capture.DEFAULT_EXPOSURE_MS)
    rec.add_argument("--gain", type=int, default=None)
    return parser


def _record(args, source_factory, muxer_factory, stop):
    source = source_factory(args)
    rec = recorder.Recorder(Path(args.out) / args.unit_id, args.fps, muxer_factory=muxer_factory)
    try:
        with source:
            for frame in source:
                rec.write(frame)
                if stop.is_set():
                    break
            else:
                if not stop.is_set():
                    return 1
    finally:
        rec.close()
    return 0


def _camera(args):
    return capture.open_camera(args.device, args.fps, args.exposure_ms, args.gain)


def main(argv=None, source_factory=_camera, muxer_factory=None, stop=None):
    args = _parser().parse_args(argv)
    if stop is None:
        stop = StopFlag()
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, stop.set)
    try:
        return _record(args, source_factory, muxer_factory, stop)
    except (capture.CameraControlError, OSError, RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
