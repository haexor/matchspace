#!/usr/bin/env python3
"""Check run "without Veo": runs a tool and aborts as soon as it opens Veo data.

A Python audit hook (sys.addaudithook) checks every opening of files and folders. Forbidden are data/raw/veo/
and the folders given with --verbiete (e.g. the Veo base match). Individual files of the recording itself can
be released with --erlaube. Folders that merely have "veo" in their name (scene outputs) are not affected.
Limit: what libraries open in C (e.g. OpenCV a video) is not seen by the hook; therefore the tool's
arguments are checked as well.

Usage:
    .venv/bin/python tools/no_veo_check.py [--verbiete ORDNER …] [--erlaube DATEI …] WERKZEUG.py [ARGUMENTE …]
"""
import os
import runpy
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT = [REPO / "data" / "raw" / "veo"]


class VeoAccess(PermissionError):
    """A tool opened Veo data while running without Veo."""


def parse(argv: list[str]) -> tuple[list[Path], set[Path], list[str]]:
    forbidden, allowed = list(DEFAULT), set()
    while argv and argv[0] in ("--verbiete", "--erlaube"):
        flag, value, argv = argv[0], argv[1], argv[2:]
        (forbidden.append if flag == "--verbiete" else allowed.add)(Path(value).resolve())
    if not argv:
        raise SystemExit(__doc__)
    return forbidden, allowed, argv


def blocked(path, forbidden: list[Path], allowed: set[Path]) -> bool:
    try:
        p = Path(os.fsdecode(path)).resolve()
    except (TypeError, ValueError):
        return False
    if p in allowed:
        return False
    return any(p == f or f in p.parents for f in forbidden)


def main() -> None:
    forbidden, allowed, argv = parse(sys.argv[1:])
    for arg in argv[1:]:
        if blocked(arg, forbidden, allowed):
            raise VeoAccess(f"Veo data as argument: {arg}")

    def hook(event, args):
        if event in ("open", "os.listdir", "os.scandir") and args and isinstance(args[0], (str, bytes, os.PathLike)):
            if blocked(args[0], forbidden, allowed):
                raise VeoAccess(f"Access to Veo data while running without Veo: {os.fsdecode(args[0])}")
    sys.addaudithook(hook)
    sys.argv = argv
    sys.path.insert(0, str(Path(argv[0]).resolve().parent))
    runpy.run_path(argv[0], run_name="__main__")
    print("Check run without Veo: no Veo file opened", file=sys.stderr)


if __name__ == "__main__":
    main()
