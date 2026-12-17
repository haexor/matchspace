#!/usr/bin/env python3
"""Interleaved frame-time runs of the old and the new viewer build on the NVIDIA card (feature 030, task T018).

Since feature 031 the run is tools/frame_time_pair.py; this file only points it at feature 030's builds.

Usage (from the repository root, outside `nix develop`, machine and card free, both builds in data/work/blind-030/builds/):
    .venv/bin/python specs/030-three-r187-upgrade/frame_time.py [--rounds 3]

Scene veo-szene-nah-ki, player own-6, zoom 12, 1280x800, quality=high, no grain, no cloth, 5 windows. The result goes to data/work/blind-030/numbers-frame.json
and is printed nowhere (it stays unread until the owner has judged, spec FR-013).
"""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "data" / "work" / "blind-030"


def main() -> int:
    sys.path.insert(0, str(ROOT / "tools"))
    import frame_time_pair as ftp
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rounds", type=int, default=3)
    return ftp.main(["--old", str(WORK / "builds" / "old"), "--new", str(WORK / "builds" / "new"), "--scene", "veo-szene-nah-ki",
                     "--out", str(WORK / "numbers-frame.json"), "--rounds", str(ap.parse_args().rounds)])


if __name__ == "__main__":
    sys.exit(main())
