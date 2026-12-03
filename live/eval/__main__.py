"""Commands of the evaluation (contracts/cli.md): `report` runs the evaluation of one board, `compare` prints one line per report."""
import argparse
import sys
from pathlib import Path

from live.eval import report, reference
from live.eval.pipeline import EvaluationError


def _parser():
    parser = argparse.ArgumentParser(prog="python -m live.eval")
    sub = parser.add_subparsers(dest="command", required=True)
    rep = sub.add_parser("report", help="evaluate a detector on recordings of several units and write the EvaluationReport")
    rep.add_argument("--recordings", nargs="+", required=True, help="one unit folder per unit, as `live.unit record` writes it")
    rep.add_argument("--calibrations", nargs="+", required=True)
    rep.add_argument("--intrinsics", nargs="+", required=True)
    rep.add_argument("--reference", required=True)
    rep.add_argument("--board", required=True)
    rep.add_argument("--model", required=True, help="persons and keypoints (a pose model) or persons and ball (a detection model)")
    rep.add_argument("--ball-model", help="a detection model for the ball, when --model is a pose model")
    rep.add_argument("--backend", default="onnx")
    rep.add_argument("--input-size", type=int, default=1280)
    rep.add_argument("--bench-seconds", type=float, default=5400.0)
    rep.add_argument("--stride", type=int, default=1)
    rep.add_argument("--out", required=True)
    cmp = sub.add_parser("compare", help="print one line per board")
    cmp.add_argument("reports", nargs="+")
    return parser


def _detector(args, factory):
    options = {"input_size": (args.input_size, args.input_size)} if args.backend == "onnx" else {}
    people = factory(args.backend, args.model, **options)
    if not args.ball_model:
        return people
    from live.unit import detector
    return detector.Combined(people, factory(args.backend, args.ball_model, **options))


def main(argv=None, detector_factory=None, sensors=None, clock=None):
    args = _parser().parse_args(argv)
    if args.command == "compare":
        for line in report.compare([report.load(p) for p in args.reports]):
            print(line)
        return 0
    if not len(args.recordings) == len(args.calibrations) == len(args.intrinsics):
        print("error: give the same number of --recordings, --calibrations and --intrinsics", file=sys.stderr)
        return 2
    from live.eval import pipeline
    if detector_factory is None:
        from live.unit import detector
        detector_factory = detector.create
    try:
        ref = reference.load(args.reference)
        found = pipeline.evaluate(args.recordings, args.calibrations, args.intrinsics, ref, _detector(args, detector_factory), args.board,
                                  Path(args.model).stem, args.bench_seconds, args.stride, sensors, clock)
    except (EvaluationError, reference.ReferenceError, OSError, ValueError, NotImplementedError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    report.save(found, args.out)
    for line in report.compare([found]):
        print(line)
    return 0 if found.verdict["ok"] else 3


if __name__ == "__main__":
    sys.exit(main())
