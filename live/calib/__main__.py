"""Calibration commands (contracts/cli.md): intrinsics from checkerboard images, extrinsics from the pitch lines of a setup video or image."""
import argparse
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np

from live.calib import extrinsics, intrinsics, report

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp"}


def _pair(text, integral=False):
    """'105x68' -> (105.0, 68.0); '9x6' -> (9, 6) when integral=True."""
    try:
        first, second = (float(v) for v in text.lower().split("x"))
    except ValueError:
        raise argparse.ArgumentTypeError("expected two numbers like 105x68") from None
    if not math.isfinite(first) or not math.isfinite(second) or first <= 0 or second <= 0:
        raise argparse.ArgumentTypeError("both numbers must be finite and positive")
    if integral:
        if not first.is_integer() or not second.is_integer() or first < 2 or second < 2:
            raise argparse.ArgumentTypeError("both corner counts must be whole numbers of at least 2")
        return int(first), int(second)
    return first, second


def _parser():
    parser = argparse.ArgumentParser(prog="python -m live.calib")
    sub = parser.add_subparsers(dest="command", required=True)
    intr = sub.add_parser("intrinsics", help="lens intrinsics from checkerboard images")
    intr.add_argument("images", nargs="+")
    intr.add_argument("--out", required=True)
    intr.add_argument("--board", type=lambda text: _pair(text, integral=True), default=(9, 6), help="inner corners across x down")
    intr.add_argument("--square-mm", type=float, default=25.0)
    intr.add_argument("--camera-serial", default="")
    ext = sub.add_parser("extrinsics", help="camera pose from the pitch lines")
    ext.add_argument("--video", required=True, help="a setup video or a still image of the pitch")
    ext.add_argument("--intrinsics", required=True)
    ext.add_argument("--out", required=True)
    ext.add_argument("--pitch", type=_pair, default=(105.0, 68.0), help="LENGTHxWIDTH in metres, as measured")
    ext.add_argument("--side", choices=("minus", "plus"), help="the touchline the camera stands behind (y negative or positive); the lines alone cannot tell")
    ext.add_argument("--along", type=float, help="approximate position of the mast along the touchline in metres")
    ext.add_argument("--unit-id", default="U?")
    ext.add_argument("--match-id", default="")
    return parser


def read_background(path, samples=5):
    """A still image, or the median of a few frames spread over a video (players that move disappear)."""
    path = Path(path)
    if path.suffix.lower() in IMAGE_SUFFIXES:
        image = cv2.imread(str(path))
        if image is None:
            raise OSError(f"cannot read {path}")
        return image
    cap = cv2.VideoCapture(str(path))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    frames = []
    for number in np.linspace(0, max(total - 1, 0), samples).astype(int):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(number))
        ok, frame = cap.read()
        if ok:
            frames.append(frame)
    cap.release()
    if not frames:
        raise OSError(f"cannot read frames from {path}")
    return np.median(np.stack(frames), axis=0).astype(np.uint8)


def _intrinsics(args):
    images = []
    for path in args.images:
        image = cv2.imread(path)
        if image is None:
            print(f"warning: cannot read {path}", file=sys.stderr)
        else:
            images.append(image)
    board = args.board
    result = intrinsics.calibrate(images, board=board, square_mm=args.square_mm, camera_serial=args.camera_serial)
    path = intrinsics.save(result, args.out)
    print(json.dumps({"cameraSerial": result.camera_serial, "rmsPixels": result.rms_pixels, "out": str(path)}))
    return 0


def _extrinsics(args):
    intr = intrinsics.load(args.intrinsics)
    image = read_background(args.video)
    image_size = (image.shape[1], image.shape[0])
    if image_size != tuple(intr.image_size):
        raise ValueError(f"image size {image_size} does not match intrinsics size {tuple(intr.image_size)}")
    k, dist = intr.camera_matrix(), intr.dist_coeffs()
    length, width = args.pitch
    if args.side is None:
        print("warning: no --side given; the pitch looks the same from both touchlines, so the result may be the mirrored position", file=sys.stderr)
    pose = extrinsics.estimate(image, k, dist, length, width, side={"minus": -1, "plus": 1}.get(args.side), along=args.along)
    result = report.evaluate(image, k, dist, pose, length, width)
    report.save(report.Calibration(args.unit_id, args.match_id, pose, (length, width), result), args.out)
    print(json.dumps(result.to_dict(), indent=2))
    return 3 if result.verdict == "failed" else 0


def main(argv=None):
    args = _parser().parse_args(argv)
    try:
        return _intrinsics(args) if args.command == "intrinsics" else _extrinsics(args)
    except (extrinsics.ExtrinsicsError, intrinsics.IntrinsicsError) as exc:
        print(f"calibration failed: {exc}", file=sys.stderr)
        return 3
    except (OSError, KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
